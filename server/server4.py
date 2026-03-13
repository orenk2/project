import asyncio
import socket
import threading
import traceback
import time
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
from aioquic.quic.events import ConnectionTerminated
from db.db import create_db
from db.db import Add_player
from db.db import get_player_id
from db.db import existing_user
import struct
import math

# ── Load Balancer globals (yours) ─────────────────────────────────────────────
lb_socket = None
SERVER_PORT = 9996
# ─────────────────────────────────────────────────────────────────────────────

connected_clients = set()

# { bullet_id: (owner_pid, x, y, direction, lifespan_ticks) }
server_bullets = {}
bullet_id_counter = 0

# { sword_id: (owner_pid, direction, lifespan_ticks) }
server_sword_swings = {}
sword_id_counter = 0

COOLDOWN_TIMES = {
    "speed_boost": 10.0,
    "life_boost": 15.0,
    "shield": 12.0
}

monsters = {
    1: (1850, 2100, 5, 225),  # mid: (x, y, dir, speed)
    2: (1550, 2000, 5, 175),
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
        self.x = 1700
        self.y = 2100
        self.direction = 3
        self.equipped = 0  # 0=none, 1=gun, 2=sword
        self.inventory = [0] * 5
        self.skill_cooldowns = {"speed_boost": 0, "life_boost": 0, "shield": 0}
        self.speed_boost_end = 0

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

    def print_inventory(self):
        print("inventory is:", self.inventory, flush=True)


class GameServer(QuicConnectionProtocol):
    def connection_made(self, transport):
        super().connection_made(transport)
        connected_clients.add(self)
        players.add(self)
        print(f"Client connected. Total: {len(connected_clients)}")

    def quic_event_received(self, event):
        try:
            if isinstance(event, ConnectionTerminated):
                p = players.get(self)
                if p:
                    # Clean up bullets and swords owned by this player (friend's)
                    to_remove_b = [bid for bid, bdata in server_bullets.items() if bdata[0] == p.id]
                    for bid in to_remove_b:
                        del server_bullets[bid]
                    to_remove_s = [sid for sid, sdata in server_sword_swings.items() if sdata[0] == p.id]
                    for sid in to_remove_s:
                        del server_sword_swings[sid]
                connected_clients.discard(self)
                players.remove(self)
                print(f"Client disconnected. Total: {len(connected_clients)}")
                return

            if isinstance(event, StreamDataReceived):
                data = event.data
                print(f"[DATA] Received {len(data)} bytes: {data[:50]}")  # DEBUG

                # --- CHAT ---
                if data.startswith(b"chat"):
                    header, length = struct.unpack("!4sH", data[:6])
                    message = data[6:6 + length].decode("utf-8")
                    print(message)
                    self.broadcast_chat(message)
                    return

                # --- LOGIN ---
                if data.startswith(b"login "):
                    print(f"[LOGIN] Received login packet")  # DEBUG
                    payload = data[6:]
                    parts = payload.split(b" ")
                    print(f"[LOGIN] Parts count: {len(parts)}, parts: {parts}")  # DEBUG
                    if len(parts) < 2:
                        print(f"[LOGIN] ERROR: Not enough parts (need at least 2)")  # DEBUG
                        return
                    username = parts[0].decode()
                    password = parts[1].decode()
                    print(f"[LOGIN] Username: {username}, Password: {password}")  # DEBUG
                    # Optional: x y passed when reconnecting from zone switch
                    spawn_x, spawn_y = 1700, 2100
                    if len(parts) >= 4:
                        try:
                            spawn_x = int(parts[2])
                            spawn_y = int(parts[3])
                        except ValueError:
                            pass
                    got_in = True
                    new_id = get_player_id(username, password)
                    print(f"[LOGIN] Database lookup result: {new_id}")  # DEBUG
                    if new_id is None:
                        got_in = False
                        new_id = 0
                    else:
                        new_id = new_id[0]
                    if got_in and players.id_exists(new_id):
                        print(f"[LOGIN] Player {new_id} already exists on this server!")  # DEBUG
                        got_in = False
                    if got_in:
                        p = players.get(self)
                        p.id = new_id
                        p.x = spawn_x
                        p.y = spawn_y
                        print(f"[LOGIN] SUCCESS: Player {new_id} logged in at ({spawn_x}, {spawn_y})")  # DEBUG
                    else:
                        print(f"[LOGIN] FAILED: got_in={got_in}, new_id={new_id}")  # DEBUG
                    msg = f"login {got_in} {new_id}".encode()
                    print(f"[LOGIN] Sending response: {msg}")  # DEBUG
                    self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                    self.transmit()

                # --- SIGNUP ---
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
                        player_new_id = Add_player(username, password)
                        print("New player:", player_new_id)

                # --- SKILL ---
                elif data.startswith(b"skill "):
                    skill_name = data[6:].decode()
                    p = players.get(self)
                    if not p:
                        return
                    current_time = time.time()
                    last_use = p.skill_cooldowns.get(skill_name, 0)
                    cooldown_needed = COOLDOWN_TIMES.get(skill_name, 0)
                    if current_time - last_use < cooldown_needed:
                        remaining = int(cooldown_needed - (current_time - last_use))
                        print(f"Player {p.id}: Skill {skill_name} on cooldown ({remaining}s left)")
                        return
                    p.skill_cooldowns[skill_name] = current_time
                    if skill_name == "speed_boost":
                        p.speed_boost_end = current_time + 4.5
                        print(f"Player {p.id} used Speed Boost")
                    elif skill_name == "life_boost":
                        print(f"Player {p.id} used Life Boost")
                    elif skill_name == "shield":
                        print(f"Player {p.id} activated Shield")

                # --- MOVE ---
                # Packet: 6 bytes — x(h), y(h), direction(B), equipped(B)
                elif data.startswith(b"move "):
                    payload = data[5:]
                    if len(payload) != 10:
                        return
                    x, y, direction, equipped = struct.unpack("!IIBB", payload)
                    p = players.get(self)
                    if not p:
                        return
                    old_x, old_y = p.x, p.y
                    distance = math.sqrt((x - old_x) ** 2 + (y - old_y) ** 2)
                    limit = 160 if time.time() < p.speed_boost_end else 75
                    if distance > limit:
                        print(f"Anti-Cheat: Player {p.id} rejected! Dist: {distance:.2f}px")
                        return
                    p.x, p.y, p.direction, p.equipped = x, y, direction, equipped

                # --- BULLET FIRED ---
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

                # --- SWORD SWING ---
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

                # --- INVENTORY ---
                elif data.startswith(b"inv "):
                    self.handle_inventory_message(data[4:])
                else:
                    print(f"[DATA] Unknown packet type: {data[:20]}")  # DEBUG
        except Exception as e:
            print(f"[ERROR] Exception in quic_event_received: {e}")
            import traceback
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
            stream_id = client._quic.get_next_available_stream_id()
            client._quic.send_stream_data(stream_id, data, end_stream=False)
        for client in connected_clients:
            client.transmit()

    @staticmethod
    def tick_bullets():
        to_remove = []
        for bid, (pid, x, y, direction, ticks) in server_bullets.items():
            speed = 10
            if direction == 1:    # up
                y += speed
            elif direction == 2:  # left
                x -= speed
            elif direction == 3:  # down
                y -= speed
            elif direction == 4:  # right
                x += speed
            new_ticks = ticks - 1
            if new_ticks <= 0:
                to_remove.append(bid)
            else:
                server_bullets[bid] = (pid, x, y, direction, new_ticks)
        for bid in to_remove:
            del server_bullets[bid]

    @staticmethod
    def tick_sword_swings():
        to_remove = []
        for sid, (pid, direction, ticks) in server_sword_swings.items():
            new_ticks = ticks - 1
            if new_ticks <= 0:
                to_remove.append(sid)
            else:
                server_sword_swings[sid] = (pid, direction, new_ticks)
        for sid in to_remove:
            del server_sword_swings[sid]

    @staticmethod
    def update_monsters_pos(dt):
        active_players = [p for p in players.all() if p.id is not None]
        if not active_players:
            return
        for mid, (xm, ym, dirm, speed) in list(monsters.items()):
            closest_distance = None
            closest_dx = 0
            closest_dy = 0
            for p in active_players:
                dx = p.x - xm
                dy = p.y - ym
                distance = math.hypot(dx, dy)
                if closest_distance is None or distance < closest_distance:
                    closest_distance = distance
                    closest_dx = dx
                    closest_dy = dy
            dx = closest_dx
            dy = closest_dy
            if dx == 0 and dy == 0:
                dirm = 3
            elif abs(dx) >= abs(dy):
                if dx > 0:
                    dirm = 4
                    xm += speed * dt
                else:
                    dirm = 2
                    xm -= speed * dt
            else:
                if dy > 0:
                    dirm = 1
                    ym += speed * dt
                else:
                    dirm = 3
                    ym -= speed * dt
            monsters[mid] = (round(xm, 2), round(ym, 2), dirm, speed)

    @staticmethod
    def build_state_packet() -> bytes:
        """
        Single binary broadcast packet containing all game state.

        Layout:
          [0x01]                      1B  — packet type marker
          [player_count]              2B  H
          per player:
            [pid]                     4B  I
            [x, y]                    4B  hh
            [direction, equipped]     2B  BB
          [bullet_count]              2B  H
          per bullet:
            [bid, pid]                8B  II
            [x, y]                    4B  hh
            [direction]               1B  B
          [sword_count]               2B  H
          per sword:
            [sid, pid]                8B  II
            [direction]               1B  B
          [monster_count]             2B  H
          per monster:
            [mid]                     4B  I
            [x, y]                    8B  ff
            [direction]               1B  B
        """
        # --- Players ---
        player_list = [p for p in players.all() if p.id is not None]
        player_data = struct.pack("!H", len(player_list))
        for p in player_list:
            player_data += struct.pack("!IIIBB", p.id, p.x, p.y, p.direction, p.equipped)

        # --- Bullets ---
        bullet_list = list(server_bullets.items())
        bullet_data = struct.pack("!H", len(bullet_list))
        for bid, (pid, x, y, direction, _) in bullet_list:
            bullet_data += struct.pack("!IIIIB", bid, pid, x, y, direction)

        # --- Sword swings ---
        sword_list = list(server_sword_swings.items())
        sword_data = struct.pack("!H", len(sword_list))
        for sid, (pid, direction, _) in sword_list:
            sword_data += struct.pack("!IIB", sid, pid, direction)

        # --- Monsters ---
        monster_list = list(monsters.items())
        monster_data = struct.pack("!H", len(monster_list))
        for mid, (x, y, direction, _) in monster_list:
            monster_data += struct.pack("!IffB", mid, x, y, direction)

        return b"\x01" + player_data + bullet_data + sword_data + monster_data


async def main():
    async def tick_loop():
        last_tick = time.time()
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
                        stream_id = client._quic.get_next_available_stream_id()
                        client._quic.send_stream_data(stream_id, packet, end_stream=False)
                    for client in connected_clients:
                        client.transmit()

                # ── Report tick + positions to Load Balancer (yours) ──────────
                real_tick = time.time() - last_tick
                last_tick = time.time()
                tick_ms = int(real_tick * 1000)

                if lb_socket:
                    try:
                        lb_socket.send((f"TICK:{SERVER_PORT}:{tick_ms}\n").encode())
                        for p in players.all():
                            if p.id is not None:
                                lb_socket.send((f"POS:{SERVER_PORT}:{p.id}:{int(p.x)}:{int(p.y)}\n").encode())
                    except Exception:
                        pass
                # ─────────────────────────────────────────────────────────────

            except Exception:
                traceback.print_exc()

    print("Starting server")

    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")
    config.idle_timeout = 3600.0  # yours — prevents disconnect during tilemap load

    await serve(
        "0.0.0.0",
        9996,
        configuration=config,
        create_protocol=GameServer
    )

    asyncio.create_task(tick_loop())

    await asyncio.get_event_loop().create_future()


# ── Load Balancer connection thread (yours) ───────────────────────────────────
def connect_to_load_balancer(my_port):
    global lb_socket
    while True:
        try:
            lb_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            lb_socket.connect(("127.0.0.1", 9001))
            print("Connected to Load Balancer")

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
                        pid = int(parts[1])
                        new_port = int(parts[2])
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(
                                    stream_id,
                                    f"connect_to {new_port}".encode(),
                                    end_stream=True
                                )
                                proto.transmit()

                    elif msg.startswith("MIRROR"):
                        parts = msg.split(":")
                        pid = int(parts[1])
                        mirror_port = int(parts[2])
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(
                                    stream_id,
                                    f"mirror_to {mirror_port}".encode(),
                                    end_stream=True
                                )
                                proto.transmit()

                    elif msg.startswith("DROP"):
                        parts = msg.split(":")
                        pid = int(parts[1])
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(
                                    stream_id,
                                    b"drop_mirror",
                                    end_stream=True
                                )
                                proto.transmit()

        except Exception as e:
            print("Lost connection to LB, retrying...", e)
            time.sleep(3)
# ─────────────────────────────────────────────────────────────────────────────


if __name__ == "__main__":
    threading.Thread(
        target=connect_to_load_balancer,
        args=(SERVER_PORT,),
        daemon=True
    ).start()
    create_db()
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass