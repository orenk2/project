import asyncio
import socket
import threading
import traceback
import time
import struct
import math
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
from aioquic.quic.events import ConnectionTerminated
from db.db import create_db, add_player, get_player_id, existing_user, load_inventory

# ── Load Balancer ─────────────────────────────────────────────────────────────
lb_socket = None
SERVER_PORT = 9998
# ──────────────────────────────────────────────────────────────────────────────

connected_clients = set()
server_bullets = {}
bullet_id_counter = 0
server_sword_swings = {}
sword_id_counter = 0

COOLDOWN_TIMES = {
    "speed_boost": 10.0,
    "life_boost": 15.0,
    "shield": 12.0
}

# Monsters with weapon types
monsters = {
    -1: (1850, 2100, 5, 225, "close", 0),  # mid: (x, y, dir, speed, type, last_attack)
    -2: (1550, 2000, 5, 120, "far", 0),
}


class Players:
    def __init__(self):
        self._players = {}

    def add(self, connection):
        self._players[connection] = Player(None)

    def remove(self, connection):
        self._players.pop(connection, None)

    def get(self, connection):
        return self._players.get(connection)

    def all(self):
        return list(self._players.values())

    def id_exists(self, pid):
        return any(p.id == pid for p in self._players.values())


players = Players()


class Player:
    def __init__(self, player_id):
        self.id = player_id
        self.username = None
        self.x = 1700
        self.y = 2100
        self.hp = 100
        self.direction = 3
        self.equipped = 0
        self.inventory = [0] * 5
        self.skill_cooldowns = {"speed_boost": 0, "life_boost": 0, "shield": 0}
        self.speed_boost_end = 0
        self.last_move_time = time.time()
        self.login_time = 0  # Track when player logged in for anti-cheat grace period

    def add_item(self, item):
        for i in range(5):
            if self.inventory[i] == 0:
                self.inventory[i] = item
                return i
        return False

    def remove_item(self, slt_num):
        if 0 <= slt_num < 5:
            self.inventory[slt_num] = 0
            return True
        return False

    def replace_item(self, slt_num, new_slt):
        if 0 <= slt_num < 5 and 0 <= new_slt < 5:
            if self.inventory[slt_num] == 0 and self.inventory[new_slt] == 0:
                return False
            self.inventory[slt_num], self.inventory[new_slt] = self.inventory[new_slt], self.inventory[slt_num]
            return True
        return False


class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        connected_clients.add(self)
        players.add(self)
        self._broadcast_stream_id = self._quic.get_next_available_stream_id()
        print(f"[CONNECT] Client connected. Total: {len(connected_clients)}")

    def kick_player(self, pid):
        kick_msg = b"kicked_for_cheating"
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, kick_msg, end_stream=True)
        self.transmit()
        print(f"[KICK] Sent kick message to player {pid}. Closing connection...")
        self.close()
        connected_clients.discard(self)
        players.remove(self)

    def quic_event_received(self, event):
        try:
            if isinstance(event, ConnectionTerminated):
                p = players.get(self)
                if p:
                    to_remove_b = [bid for bid, bdata in server_bullets.items() if bdata[0] == p.id]
                    for bid in to_remove_b:
                        del server_bullets[bid]
                    to_remove_s = [sid for sid, sdata in server_sword_swings.items() if sdata[0] == p.id]
                    for sid in to_remove_s:
                        del server_sword_swings[sid]
                connected_clients.discard(self)
                players.remove(self)
                print(f"[DISCONNECT] Client disconnected. Total: {len(connected_clients)}")
                return

            if isinstance(event, StreamDataReceived):
                data = event.data

                if data.startswith(b"chat"):
                    header, length = struct.unpack("!4sH", data[:6])
                    message = data[6:6 + length].decode("utf-8")
                    p = players.get(self)
                    sender = (p.username if p and p.username else
                              (f"Player{p.id}" if p and p.id is not None else "Unknown"))
                    full_msg = f"{sender}: {message}"
                    print(full_msg)
                    self.broadcast_chat(full_msg)
                    return

                if data.startswith(b"login "):
                    payload = data[6:]
                    parts = payload.split(b" ")
                    if len(parts) < 2:
                        return
                    username = parts[0].decode()
                    password = parts[1].decode()
                    got_in = True
                    new_id = get_player_id(username, password)
                    if new_id is None:
                        got_in = False
                        new_id = 0
                    else:
                        new_id = new_id[0]
                    if got_in and players.id_exists(new_id):
                        got_in = False
                    if got_in:
                        p = players.get(self)
                        p.id = new_id
                        p.last_move_time = time.time()
                        p.login_time = time.time()  # Set login time for anti-cheat grace period
                        p.x, p.y = 1700, 2100
                        p.username = username
                        p.inventory = load_inventory(new_id)
                        print(f"[LOGIN] Player {new_id} ({username}) logged in")
                    msg = f"login {got_in} {new_id}".encode()
                    self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                    self.transmit()

                elif data.startswith(b"signup "):
                    payload = data[7:]
                    parts = payload.split(b" ", 2)
                    if len(parts) < 3:
                        return
                    username = parts[0].decode()
                    password = parts[1].decode()
                    confirm_password = parts[2].decode()
                    confirmed = True
                    if existing_user(username) or password != confirm_password or password == '' or username == '':
                        confirmed = False
                    msg = f"signup {confirmed}".encode()
                    self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                    self.transmit()
                    if confirmed:
                        player_new_id = add_player(username, password)
                        print(f"[SIGNUP] New player: {player_new_id}")

                elif data.startswith(b"skill "):
                    skill_name = data[6:].decode()
                    p = players.get(self)
                    if not p:
                        return
                    current_time = time.time()
                    last_use = p.skill_cooldowns.get(skill_name, 0)
                    cooldown_needed = COOLDOWN_TIMES.get(skill_name, 0)
                    if current_time - last_use < cooldown_needed:
                        return
                    p.skill_cooldowns[skill_name] = current_time
                    if skill_name == "speed_boost":
                        p.speed_boost_end = current_time + 4.5
                    elif skill_name == "life_boost":
                        p.hp = min(100, p.hp + 20)
                    elif skill_name == "shield":
                        pass  # Client handles visual

                elif data.startswith(b"move "):
                    payload = data[5:]
                    if len(payload) != 10:  # Changed from 6 to 10 bytes (IIBB)
                        return
                    x, y, direction, equipped = struct.unpack("!IIBB", payload)  # Changed from hhBB
                    p = players.get(self)
                    if not p or p.id is None:
                        # Reject moves from players who haven't logged in yet
                        print(f"[MOVE] Rejected move from unauthenticated connection")
                        return

                    current_time = time.time()

                    # Skip anti-cheat for 1 second after login (zone migration grace period)
                    time_since_login = current_time - p.login_time
                    if time_since_login < 1.0:
                        print(
                            f"[ANTICHEAT] Skipping check for player {p.id} (grace period: {time_since_login:.3f}s since login)")
                        p.x, p.y, p.direction, p.equipped = x, y, direction, equipped
                        p.last_move_time = current_time
                        return

                    dt = current_time - p.last_move_time
                    p.last_move_time = current_time

                    # Dynamic speed limit based on dt
                    max_pixels_per_second = 1300 if current_time < p.speed_boost_end else 850
                    dynamic_limit = (max_pixels_per_second * dt) + 20

                    old_x, old_y = p.x, p.y
                    deltax = x - old_x
                    deltay = y - old_y
                    distance = math.sqrt(deltax ** 2 + deltay ** 2)

                    if distance > dynamic_limit:
                        print(
                            f"[ANTICHEAT] Kicking Player {p.id}: {distance:.2f}px in {dt:.4f}s (Limit: {dynamic_limit:.2f})")
                        self.kick_player(p.id)
                        return

                    p.x, p.y, p.direction, p.equipped = x, y, direction, equipped

                elif data.startswith(b"bullet "):
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    payload = data[7:]
                    if len(payload) != 5:
                        return
                    x, y, direction = struct.unpack("!HHB", payload)
                    global bullet_id_counter
                    bullet_id_counter += 1
                    server_bullets[bullet_id_counter] = (p.id, x, y, direction, 30)

                elif data.startswith(b"sword "):
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    payload = data[6:]
                    if len(payload) != 1:
                        return
                    direction = struct.unpack("!B", payload)[0]
                    global sword_id_counter
                    sword_id_counter += 1
                    server_sword_swings[sword_id_counter] = (p.id, direction, 3)

                elif data.startswith(b"inv "):
                    self.handle_inventory_message(data[4:])
        except Exception as e:
            print(f"[ERROR] {e}")
            traceback.print_exc()

    def handle_inventory_message(self, data) -> None:
        if len(data) != 4:
            return
        action, slot1, slot2_or_item = struct.unpack("!BBH", data)
        player = players.get(self)
        if not player:
            return
        if action == 1:
            player.add_item(slot2_or_item)
        elif action == 2:
            player.remove_item(slot1)
        elif action == 3:
            player.replace_item(slot1, slot2_or_item)

    def broadcast_chat(self, chat):
        data = f"chat {chat}".encode()
        for client in connected_clients:
            client._quic.send_stream_data(client._broadcast_stream_id, data, end_stream=False)
        for client in connected_clients:
            client.transmit()

    @staticmethod
    def tick_bullets():
        to_remove = []
        for bid, (id, x, y, direction, ticks) in server_bullets.items():
            speed = 25
            if id >= 0:
                if direction == 1:
                    y += speed
                elif direction == 2:
                    x -= speed
                elif direction == 3:
                    y -= speed
                elif direction == 4:
                    x += speed
            else:  # Monster bullet
                angle = math.radians(direction)
                x += speed * math.cos(angle)
                y += speed * math.sin(angle)
            new_ticks = ticks - 1
            if new_ticks <= 0:
                to_remove.append(bid)
            else:
                server_bullets[bid] = (id, x, y, direction, new_ticks)
        for bid in to_remove:
            del server_bullets[bid]

    @staticmethod
    def tick_sword_swings():
        to_remove = []
        for sid, (id, direction, ticks) in server_sword_swings.items():
            new_ticks = ticks - 1
            if new_ticks <= 0:
                to_remove.append(sid)
            else:
                server_sword_swings[sid] = (id, direction, new_ticks)
        for sid in to_remove:
            del server_sword_swings[sid]

    @staticmethod
    def handle_monster_attack(mid, mtype, mx, my, dx, dy):
        angle = math.atan2(dy, dx)
        angle_deg = math.degrees(angle)
        if -45 <= angle_deg <= 45:
            mondir = 4
        elif 45 < angle_deg <= 135:
            mondir = 1
        elif -135 <= angle_deg < -45:
            mondir = 3
        else:
            mondir = 2
        if mtype == "far":
            global bullet_id_counter
            bullet_id_counter += 1
            server_bullets[bullet_id_counter] = (mid, mx, my, angle_deg, 30)
        else:
            global sword_id_counter
            sword_id_counter += 1
            server_sword_swings[sword_id_counter] = (mid, mondir, 3)
        return mondir

    @staticmethod
    def update_monsters_pos(dt):
        active_players = [p for p in players.all() if p.id is not None]
        if not active_players:
            return
        for mid, (mx, my, mondir, speed, mtype, last_attack) in list(monsters.items()):
            closest_distance = None
            closest_dx = 0
            closest_dy = 0
            for p in active_players:
                dx = p.x - mx
                dy = p.y - my
                distance = math.hypot(dx, dy)
                if closest_distance is None or distance < closest_distance:
                    closest_distance = distance
                    closest_dx = dx
                    closest_dy = dy
            dx = closest_dx
            dy = closest_dy
            now = time.time()
            if (mtype == "close" and closest_distance <= 40) or (mtype == "far" and closest_distance <= 300):
                if now - last_attack >= 0.5:
                    mondir = GameServer.handle_monster_attack(mid, mtype, mx, my, dx, dy)
                    last_attack = now
            elif dx == 0 and dy == 0:
                mondir = 3
            elif abs(dx) >= abs(dy):
                if dx > 0:
                    mondir = 4
                    mx += speed * dt
                else:
                    mondir = 2
                    mx -= speed * dt
            else:
                if dy > 0:
                    mondir = 1
                    my += speed * dt
                else:
                    mondir = 3
                    my -= speed * dt
            monsters[mid] = (round(mx, 2), round(my, 2), mondir, speed, mtype, last_attack)

    @staticmethod
    def build_state_packet() -> bytes:
        # Players with HP - using unsigned ints for coordinates
        player_list = [p for p in players.all() if p.id is not None]
        player_data = struct.pack("!H", len(player_list))
        for p in player_list:
            player_data += struct.pack("!IIIBBh", p.id, p.x, p.y, p.direction, p.equipped, p.hp)  # Changed hhBB to IIBB

        # Bullets - using unsigned ints for coordinates
        bullet_list = list(server_bullets.items())
        bullet_data = struct.pack("!H", len(bullet_list))
        for bid, (id, x, y, direction, _) in bullet_list:
            bullet_data += struct.pack("!IiIIf", bid, id, round(x), round(y), direction)  # Changed from Iihhf

        # Sword swings
        sword_list = list(server_sword_swings.items())
        sword_data = struct.pack("!H", len(sword_list))
        for sid, (id, direction, _) in sword_list:
            sword_data += struct.pack("!IiB", sid, id, direction)

        # Monsters with type
        monster_list = list(monsters.items())
        monster_data = struct.pack("!H", len(monster_list))
        for mid, (x, y, direction, _, mtype, _) in monster_list:
            mtype_int = 2 if mtype == "far" else 1
            monster_data += struct.pack("!iffBB", mid, x, y, direction, mtype_int)

        return b"\x01" + player_data + bullet_data + sword_data + monster_data


async def main():
    async def tick_loop():
        while True:
            try:
                dt = 0.05
                await asyncio.sleep(dt)

                if connected_clients:
                    GameServer.tick_bullets()
                    GameServer.tick_sword_swings()
                    GameServer.update_monsters_pos(dt)
                    packet = GameServer.build_state_packet()
                    for client in connected_clients:
                        client._quic.send_stream_data(client._broadcast_stream_id, packet, end_stream=False)
                    for client in connected_clients:
                        client.transmit()

                if lb_socket:
                    try:
                        lb_socket.send((f"TICK:{SERVER_PORT}:{int(dt * 1000)}\n").encode())
                        for p in players.all():
                            if p.id is not None:
                                lb_socket.send((f"POS:{SERVER_PORT}:{p.id}:{int(p.x)}:{int(p.y)}\n").encode())
                    except Exception:
                        pass

            except Exception:
                traceback.print_exc()

    print("=" * 60)
    print("MERGED SERVER - CLIENT-SIDE MAP + ANTI-CHEAT + UI")
    print("=" * 60)
    print("[INIT] Server handles: game state, anti-cheat, HP, monsters")
    print("[INIT] Client handles: TMX map loading, chunk management")
    print("[INIT] Load balancer: zone migration, mirroring")

    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")
    config.idle_timeout = 3600.0

    await serve("0.0.0.0", 9998, configuration=config, create_protocol=GameServer)
    asyncio.create_task(tick_loop())
    await asyncio.get_event_loop().create_future()


def connect_to_load_balancer(my_port):
    global lb_socket
    while True:
        try:
            lb_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            lb_socket.connect(("127.0.0.1", 9001))
            print("[LB] Connected to Load Balancer")
            lb_socket.send((f"REGISTER:{my_port}\n").encode())

            buffer = ""
            while True:
                data = lb_socket.recv(1024)
                if not data:
                    break
                buffer += data.decode()
                while "\n" in buffer:
                    msg, buffer = buffer.split("\n", 1)
                    msg = msg.strip()

                    if msg.startswith("AUTHORITY"):
                        parts = msg.split(":")
                        pid, new_port = int(parts[1]), int(parts[2])
                        print(f"[LB] Received AUTHORITY: redirect player {pid} to port {new_port}")
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(stream_id, f"connect_to {new_port}".encode(),
                                                             end_stream=True)
                                proto.transmit()
                                print(f"[LB] Sent connect_to {new_port} to player {pid}")

                    elif msg.startswith("MIRROR"):
                        parts = msg.split(":")
                        pid, mirror_port = int(parts[1]), int(parts[2])
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(stream_id, f"mirror_to {mirror_port}".encode(),
                                                             end_stream=True)
                                proto.transmit()

                    elif msg.startswith("DROP"):
                        parts = msg.split(":")
                        pid = int(parts[1])
                        print(f"[LB] Received DROP for player {pid}")
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
                                print(f"[DROP] Closing connection for player {pid}")
                                proto._quic.close()
                                break

        except Exception as e:
            print("[LB] Lost connection, retrying...", e)
            time.sleep(3)


if __name__ == "__main__":
    threading.Thread(target=connect_to_load_balancer, args=(SERVER_PORT,), daemon=True).start()
    create_db()
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass