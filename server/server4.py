import asyncio
import socket
import os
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

# ── Load Balancer ─────────────────────────────────────────────────────────────
lb_socket = None       # async control channel (AUTHORITY / MIRROR / DROP / POS / TICK)
lb_db_socket = None    # synchronous DB channel  (DB: requests / DBREPLY: responses)
lb_db_lock = threading.Lock()   # one DB call at a time on this connection
SERVER_PORT = 9996
# ──────────────────────────────────────────────────────────────────────────────

# ── FPS / timing constants ────────────────────────────────────────────────────
fps_max = 80
BULLET_SPEED_PPS      = 500                          # pixels per second
BULLET_LIFETIME_TICKS = int(1.5 * fps_max)           # 1.5 s  → 120 ticks @ 80 fps
SWORD_LIFETIME_TICKS  = max(1, int(0.15 * fps_max))  # 0.15 s → 12  ticks @ 80 fps
# ──────────────────────────────────────────────────────────────────────────────

connected_clients = set()
server_bullets = {}
bullet_id_counter = 0
server_sword_swings = {}
sword_id_counter = 0

dropped_items = {}       # item_id -> (x, y, item_type_int)
dropped_item_counter = 0

COOLDOWN_TIMES = {
    "speed_boost": 10.0,
    "life_boost": 15.0,
    "shield": 12.0
}

monsters = {
    -1: (1850, 2100, 5, 225, "close", 0), #id : (x,y,dir,speed,type,last_attack)
    -2: (1550, 2000, 5, 130, "far", 0),
}


# ── Remote DB helpers ─────────────────────────────────────────────────────────

def db_query(cmd: str) -> str:
    """
    Send a DB command to the load balancer and return the raw reply string.
    Uses a dedicated socket so it never races with the control-message loop.

    cmd examples:
        "get_player_id:alice:secret"
        "existing_user:alice"
        "add_player:alice:secret"
        "load_inventory:42"
        "save_inventory:42:0:1:0:0:3"
    """
    global lb_db_socket
    with lb_db_lock:
        try:
            lb_db_socket.send(f"DB:{cmd}\n".encode())
            # Read until we get a full DBREPLY line
            buf = ""
            while "\n" not in buf:
                chunk = lb_db_socket.recv(1024).decode()
                if not chunk:
                    raise ConnectionError("DB socket closed")
                buf += chunk
            line = buf.split("\n", 1)[0].strip()
            # line is "DBREPLY:<value>"
            return line.split(":", 1)[1] if ":" in line else "None"
        except Exception as e:
            print(f"[DB QUERY ERROR] {e}")
            return "None"


def remote_get_player_id(username: str, password: str):
    """Returns player_id (int) or None."""
    r = db_query(f"get_player_id:{username}:{password}")
    return int(r) if r != "None" else None


def remote_existing_user(username: str):
    """Returns True if the username already exists."""
    r = db_query(f"existing_user:{username}")
    return r != "None"


def remote_add_player(username: str, password: str) -> int:
    """Creates a new player and returns the new player_id."""
    r = db_query(f"add_player:{username}:{password}")
    return int(r)


def remote_load_inventory(player_id: int) -> list:
    """Returns a list of 5 ints."""
    r = db_query(f"load_inventory:{player_id}")
    if r == "None":
        return [0, 0, 0, 0, 0]
    return [int(x) for x in r.split("|")]


def remote_save_inventory(player_id: int, items: list):
    """Saves the player's 5-slot inventory."""
    slots = ":".join(str(i) for i in items)
    db_query(f"save_inventory:{player_id}:{slots}")


def remote_save_player_state(player_id, hp, x, y, items):
    slots = ":".join(str(i) for i in items)
    db_query(f"save_player_state:{player_id}:{hp}:{x}:{y}:{slots}")


def remote_load_player_state(player_id):
    cords = db_query(f"get_player_position:{player_id}")
    if cords == "None":
        x, y = 1700, 2100
    else:
        x, y = int(cords.split("|")[0]), int(cords.split("|")[1])
    hp = db_query(f"get_player_hp:{player_id}")
    r = db_query(f"load_inventory:{player_id}")
    return (hp, x, y), [int(z) for z in r.split("|")]


def remote_load_hp(player_id):
    hp = db_query(f"get_player_position:{player_id}")
    return int(hp)


# ──────────────────────────────────────────────────────────────────────────────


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
        self.login_time = 0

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
            self.inventory[slt_num], self.inventory[new_slt] = self.inventory[new_slt], self.inventory[new_slt]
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
                    # Save inventory on disconnect
                    if p.id is not None:
                        p.hp = 50
                        remote_save_player_state(p.id, p.hp, p.x, p.y, p.inventory)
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
                    new_id = remote_get_player_id(username, password)
                    if new_id is None:
                        got_in = False
                        new_id = 0
                    if got_in and players.id_exists(new_id):
                        got_in = False
                    msg = f"login {got_in} {new_id}".encode()
                    if got_in:
                        p = players.get(self)
                        p.id = new_id
                        p.last_move_time = time.time()
                        p.login_time = time.time()
                        (hp, x, y), inventory = remote_load_player_state(new_id)
                        p.hp = int(hp)
                        p.x = x
                        p.y = y
                        p.inventory = inventory
                        p.username = username
                        print(f"[LOGIN] Player {new_id} ({username}) logged in")
                        inv_str = "|".join(str(i) for i in p.inventory)
                        msg = f"login {got_in} {new_id} {p.hp} {p.x} {p.y} {inv_str}".encode()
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
                    if remote_existing_user(username) or password != confirm_password or password == '' or username == '':
                        confirmed = False
                    msg = f"signup {confirmed}".encode()
                    self._quic.send_stream_data(event.stream_id, msg, end_stream=False)
                    self.transmit()
                    if confirmed:
                        player_new_id = remote_add_player(username, password)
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
                        pass

                elif data.startswith(b"move "):
                    payload = data[5:]
                    if len(payload) != 10:
                        return
                    x, y, direction, equipped = struct.unpack("!IIBB", payload)
                    p = players.get(self)
                    if not p or p.id is None:
                        return

                    current_time = time.time()

                    time_since_login = current_time - p.login_time
                    if time_since_login < 1.0:
                        p.x, p.y, p.direction, p.equipped = x, y, direction, equipped
                        p.last_move_time = current_time
                        return

                    dt = current_time - p.last_move_time
                    p.last_move_time = current_time

                    max_pixels_per_second = 1400 if current_time < p.speed_boost_end else 850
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
                    server_bullets[bullet_id_counter] = (p.id, x, y, direction, BULLET_LIFETIME_TICKS)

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
                    server_sword_swings[sword_id_counter] = (p.id, direction, SWORD_LIFETIME_TICKS)

                elif data.startswith(b"inv "):
                    self.handle_inventory_message(data[4:])

                elif data.startswith(b"drop "):
                    payload = data[5:]
                    if len(payload) != 1:
                        return
                    slot = struct.unpack("!B", payload)[0]
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    if 0 <= slot < 5 and p.inventory[slot] != 0:
                        itype = p.inventory[slot]
                        p.inventory[slot] = 0
                        global dropped_item_counter
                        dropped_item_counter += 1
                        dropped_items[dropped_item_counter] = (p.x, p.y, itype)
                        threading.Thread(
                            target=remote_save_inventory,
                            args=(p.id, p.inventory),
                            daemon=True
                        ).start()

                elif data.startswith(b"pickup "):
                    payload = data[7:]
                    if len(payload) != 4:
                        return
                    item_id = struct.unpack("!I", payload)[0]
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    if item_id in dropped_items:
                        ix, iy, itype = dropped_items[item_id]
                        dist = math.hypot(p.x - ix, p.y - iy)
                        if dist <= 100:
                            slot = p.add_item(itype)
                            if slot is not False:
                                del dropped_items[item_id]
                                reply = f"item_picked {slot} {itype}".encode()
                                sid = self._quic.get_next_available_stream_id()
                                self._quic.send_stream_data(sid, reply, end_stream=True)
                                self.transmit()
                                threading.Thread(
                                    target=remote_save_inventory,
                                    args=(p.id, p.inventory),
                                    daemon=True
                                ).start()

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
        # Persist inventory change to LB/DB
        if player.id is not None:
            threading.Thread(
                target=remote_save_inventory,
                args=(player.id, player.inventory),
                daemon=True
            ).start()

    def broadcast_chat(self, chat):
        data = f"chat {chat}".encode()
        for client in connected_clients:
            client._quic.send_stream_data(client._broadcast_stream_id, data, end_stream=False)
        for client in connected_clients:
            client.transmit()

    @staticmethod
    def send_fps(fps):
        print("[INFO] Sending FPS")
        data = f"fps {fps}".encode()
        for client in connected_clients:
            client._quic.send_stream_data(client._broadcast_stream_id, data, end_stream=False)
        for client in connected_clients:
            client.transmit()

    @staticmethod
    def tick_bullets():
        to_remove = []
        speed = BULLET_SPEED_PPS / fps_max          # pixels per tick, time-correct
        for bid, (id, x, y, direction, ticks) in server_bullets.items():
            if id >= 0:
                if direction == 1:
                    y += speed
                elif direction == 2:
                    x -= speed
                elif direction == 3:
                    y -= speed
                elif direction == 4:
                    x += speed
            else:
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
    def handle_monster_attack(mid, mtype, mx, my, angle, mondir):
        if mtype == "far":
            global bullet_id_counter
            bullet_id_counter += 1
            server_bullets[bullet_id_counter] = (mid, mx, my, angle, BULLET_LIFETIME_TICKS)
        else:
            global sword_id_counter
            sword_id_counter += 1
            server_sword_swings[sword_id_counter] = (mid, mondir, SWORD_LIFETIME_TICKS)
        return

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
            now = time.time()
            if (mtype == "close" and closest_distance <= 40) or (mtype == "far" and closest_distance <= 300):
                if now - last_attack >= 0.5:
                    GameServer.handle_monster_attack(mid, mtype, mx, my, angle_deg, mondir)
                    last_attack = now
            else:
                mx += speed * math.cos(angle) * dt
                my += speed * math.sin(angle) * dt
            monsters[mid] = (round(mx, 2), round(my, 2), mondir, speed, mtype, last_attack)

    @staticmethod
    def build_state_packet() -> bytes:
        player_list = [p for p in players.all() if p.id is not None]
        player_data = struct.pack("!H", len(player_list))
        for p in player_list:
            player_data += struct.pack("!IIIBB", p.id, p.x, p.y, p.direction, p.equipped)

        bullet_list = list(server_bullets.items())
        bullet_data = struct.pack("!H", len(bullet_list))
        for bid, (id, x, y, direction, _) in bullet_list:
            bullet_data += struct.pack("!iiiif", bid, id, round(x), round(y), float(direction))

        sword_list = list(server_sword_swings.items())
        sword_data = struct.pack("!H", len(sword_list))
        for sid, (id, direction, _) in sword_list:
            sword_data += struct.pack("!iii", sid, id, direction)

        monster_list = list(monsters.items())
        monster_data = struct.pack("!H", len(monster_list))
        for mid, (x, y, direction, _, mtype, _) in monster_list:
            mtype_int = 2 if mtype == "far" else 1
            monster_data += struct.pack("!iffBB", mid, x, y, direction, mtype_int)

        items_list = list(dropped_items.items())
        items_data = struct.pack("!H", len(items_list))
        for iid, (x, y, itype) in items_list:
            items_data += struct.pack("!IiiH", iid, int(x), int(y), itype)

        return b"\x01" + player_data + bullet_data + sword_data + monster_data + items_data


async def main():
    async def tick_loop():
        fps_samples = []
        last_time = asyncio.get_event_loop().time()
        tick_count = 0
        dt = 1 / fps_max
        while True:
            try:
                await asyncio.sleep(dt)

                # --- FPS tracking ---
                now = asyncio.get_event_loop().time()
                actual_dt = now - last_time
                last_time = now
                fps_samples.append(1.0 / actual_dt if actual_dt > 0 else 0)
                if len(fps_samples) > fps_max:
                    fps_samples.pop(0)
                avg_fps = sum(fps_samples) / len(fps_samples)
                # --------------------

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

                tick_count += 1
                if tick_count % (fps_max * 3) == 0:  # every ~3 seconds
                    print(f"[SERVER] FPS: {avg_fps:.1f} (target: {fps_max})")
                    GameServer.send_fps(int(avg_fps))

            except Exception:
                traceback.print_exc()

    print(f"[SERVER] Started on port {SERVER_PORT}")

    config = QuicConfiguration(is_client=False)
    config.load_cert_chain(certfile="cert.pem", keyfile="key.pem")
    config.idle_timeout = 3600.0

    await serve("0.0.0.0", SERVER_PORT, configuration=config, create_protocol=GameServer)
    asyncio.create_task(tick_loop())
    await asyncio.get_event_loop().create_future()


def connect_to_load_balancer(my_port):
    """
    Opens TWO connections to the LB:
      lb_socket     — async control channel (REGISTER / POS / TICK / AUTHORITY / MIRROR / DROP)
      lb_db_socket  — synchronous DB channel  (DB: requests / DBREPLY: responses)
    """
    global lb_socket, lb_db_socket
    LB_HOST = os.environ.get("LB_HOST", "127.0.0.1")
    while True:
        try:
            # ── Control channel ───────────────────────────────────────────────
            ctrl = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            print("[SERVER] Connecting to load balancer...")

            ctrl.connect((LB_HOST, 9001))
            lb_socket = ctrl
            print("[LB] Control channel connected")
            ctrl.send((f"REGISTER:{my_port}\n").encode())

            # ── DB channel ────────────────────────────────────────────────────
            db_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            db_sock.connect((LB_HOST, 9001))
            lb_db_socket = db_sock
            db_sock.send((f"REGISTER_DB:{my_port}\n").encode())
            print("[LB] DB channel connected")
            # ─────────────────────────────────────────────────────────────────

            buffer = ""
            while True:
                data = ctrl.recv(1024)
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
            lb_socket = None
            lb_db_socket = None
            time.sleep(3)


if __name__ == "__main__":
    threading.Thread(target=connect_to_load_balancer, args=(SERVER_PORT,), daemon=True).start()
    # Wait until the DB channel is ready before accepting game traffic
    while lb_db_socket is None:
        time.sleep(0.1)
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass