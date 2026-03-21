import asyncio
import socket
import os
import threading
import traceback
import time
import struct
import math
import random
from aioquic.asyncio import serve
from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
from aioquic.quic.events import ConnectionTerminated

# ── Load Balancer ─────────────────────────────────────────────────────────────
# ── Zone configuration (Top-Right) ──────────────────────────────────────────
ZONE_X1, ZONE_X2 = 153600, 307200
ZONE_Y1, ZONE_Y2 = 86400, 172800
# ──────────────────────────────────────────────────────────────────────────────
lb_socket = None
lb_db_socket = None
lb_db_lock = threading.Lock()
SERVER_PORT = 10002
# ──────────────────────────────────────────────────────────────────────────────

# ── FPS / timing constants ────────────────────────────────────────────────────
fps_max = 80
BULLET_SPEED_PPS      = 500
BULLET_LIFETIME_TICKS = int(1.5 * fps_max)
SWORD_LIFETIME_TICKS  = max(1, int(0.15 * fps_max))
# ──────────────────────────────────────────────────────────────────────────────

connected_clients = set()
server_bullets = {}
bullet_id_counter = 0
server_sword_swings = {}
sword_id_counter = 0
sword_hits_processed = set()

dropped_items = {}
dropped_item_counter = 0
skill_cooldown_store = {}  # pid -> skill_cooldowns, persists across reconnect
LOOT_TABLE = [1, 2, 3, 4]
ITEM_DESPAWN_TIME = 30  # item type ids that can drop from monsters

COOLDOWN_TIMES = {
    "speed_boost": 10.0,
    "life_boost": 15.0,
    "shield": 12.0
}

MONSTER_BASE_HP = {"close": 15, "far": 10}

monsters = {
    -1: (230400, 129600, 5, 27, "close", 0, 15),
}
for i in range(-2, -26, -1):
    _mx = random.randint(223600, 237200)
    _my = random.randint(122600, 136600)
    if i % 2 != 0:
        monsters[i] = (_mx, _my, 5, random.randint(200, 220), "close", 0, 15)
    else:
        monsters[i] = (_mx, _my, 5, random.randint(180, 200), "far", 0, 10)

monster_respawn_queue = []
MONSTER_RESPAWN_DELAY = 5.0

MONSTER_SPAWN_POSITIONS = {
    -1: (230400, 129600, 27, "close"),
}
for i in range(-2, -26, -1):
    _sx = random.randint(223600, 237200)
    _sy = random.randint(122600, 136600)
    if i % 2 != 0:
        MONSTER_SPAWN_POSITIONS[i] = (_sx, _sy, random.randint(200, 220), "close")
    else:
        MONSTER_SPAWN_POSITIONS[i] = (_sx, _sy, random.randint(180, 200), "far")


# ── Security constants ────────────────────────────────────────────────────────
BULLET_RATE_LIMIT = 0.1        # minimum seconds between bullets per player
SWORD_RATE_LIMIT = 0.4         # minimum seconds between sword swings per player
PICKUP_RATE_LIMIT = 0.3        # minimum seconds between pickups per player
CHAT_RATE_LIMIT = 1.0          # minimum seconds between chat messages per player
VALID_ITEM_TYPES = {1, 2, 3, 4}  # only these item types are valid
# ──────────────────────────────────────────────────────────────────────────────
BULLET_DAMAGE = 5
SWORD_DAMAGE = 6
SWORD_HIT_W = 120
SWORD_HIT_H = 90
MONSTER_RESPAWN_DELAY = 5.0


def db_query(cmd: str) -> str:
    global lb_db_socket
    with lb_db_lock:
        try:
            lb_db_socket.send(f"DB:{cmd}\n".encode())
            buf = ""
            while "\n" not in buf:
                chunk = lb_db_socket.recv(1024).decode()
                if not chunk:
                    raise ConnectionError("DB socket closed")
                buf += chunk
            line = buf.split("\n", 1)[0].strip()
            return line.split(":", 1)[1] if ":" in line else "None"
        except Exception as e:
            print(f"[DB QUERY ERROR] {e}")
            return "None"


def remote_get_player_id(username: str, password: str):
    r = db_query(f"get_player_id:{username}:{password}")
    return int(r) if r != "None" else None


def remote_existing_user(username: str):
    r = db_query(f"existing_user:{username}")
    return r != "None"


def remote_add_player(username: str, password: str) -> int:
    r = db_query(f"add_player:{username}:{password}")
    return int(r)


def remote_load_inventory(player_id: int) -> list:
    r = db_query(f"load_inventory:{player_id}")
    if r == "None":
        return [0, 0, 0, 0, 0]
    return [int(x) for x in r.split("|")]


def remote_save_inventory(player_id: int, items: list):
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


def get_sword_hit_box(sx, sy, direction):
    hw = SWORD_HIT_W // 2
    hh = SWORD_HIT_H // 2
    if direction == 1:   # up
        return sx - hh, sx + hh, sy, sy + SWORD_HIT_W
    elif direction == 3: # down
        return sx - hh, sx + hh, sy - SWORD_HIT_W, sy
    elif direction == 2: # left
        return sx - SWORD_HIT_W, sx, sy - hh, sy + hh
    elif direction == 4: # right
        return sx, sx + SWORD_HIT_W, sy - hh, sy + hh
    return sx - hw, sx + hw, sy - hh, sy + hh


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
        return any(p.id == pid or getattr(p, "_saved_id", None) == pid for p in self._players.values())

    def get_by_id(self, pid):
        for conn, p in self._players.items():
            if p.id == pid:
                return conn, p
        return None, None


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
        self.inventory = [2, 0, 0, 0, 0]
        self.skill_cooldowns = {"speed_boost": 0, "life_boost": 0, "shield": 0}
        self.speed_boost_end = 0
        self.last_move_time = time.time()
        self.login_time = 0
        self.shield_active = False
        self._saved_id = None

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

    def send_hp_update(self, new_hp):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"hp {new_hp}".encode()
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_death(self):
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, b"died", end_stream=True)
        self.transmit()

    def quic_event_received(self, event):
        try:
            if isinstance(event, ConnectionTerminated):
                p = players.get(self)
                if p:
                    if p.id is not None:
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
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    now = time.time()
                    if now - p.skill_cooldowns.get("_last_chat", 0) < CHAT_RATE_LIMIT:
                        return
                    p.skill_cooldowns["_last_chat"] = now
                    header, length = struct.unpack("!4sH", data[:6])
                    length = min(length, 200)
                    message = data[6:6 + length].decode("utf-8", errors="ignore")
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
                        #p.inventory = inventory
                        p.username = username
                        if new_id in skill_cooldown_store:
                            p.skill_cooldowns = skill_cooldown_store[new_id]
                        skill_cooldown_store[new_id] = p.skill_cooldowns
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
                        p.shield_active = True
                        threading.Timer(7.0, lambda: setattr(p, 'shield_active', False)).start()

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

                    max_pixels_per_second = 3000 if current_time < p.speed_boost_end else 2200
                    dynamic_limit = (max_pixels_per_second * dt) + 20

                    old_x, old_y = p.x, p.y
                    deltax = x - old_x
                    deltay = y - old_y
                    distance = math.sqrt(deltax ** 2 + deltay ** 2)

                    if distance > dynamic_limit:
                        print(f"[ANTICHEAT] Kicking Player {p.id}: {distance:.2f}px in {dt:.4f}s (Limit: {dynamic_limit:.2f})")
                        self.kick_player(p.id)
                        return

                    p.x, p.y, p.direction, p.equipped = x, y, direction, equipped

                elif data.startswith(b"bullet "):
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    now = time.time()
                    if now - p.skill_cooldowns.get("_last_bullet", 0) < BULLET_RATE_LIMIT:
                        return
                    p.skill_cooldowns["_last_bullet"] = now
                    payload = data[7:]
                    if len(payload) != 13:
                        return
                    x, y, direction, btype = struct.unpack("!IIBf", payload)
                    global bullet_id_counter
                    bullet_id_counter += 1
                    lifetime = BULLET_LIFETIME_TICKS // 2 if int(btype) == 1 else BULLET_LIFETIME_TICKS
                    server_bullets[bullet_id_counter] = (p.id, x, y, direction, lifetime, int(btype))

                elif data.startswith(b"sword "):
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    now = time.time()
                    if now - p.skill_cooldowns.get("_last_sword", 0) < SWORD_RATE_LIMIT:
                        return
                    p.skill_cooldowns["_last_sword"] = now
                    payload = data[6:]
                    if len(payload) != 1:
                        return
                    direction = struct.unpack("!B", payload)[0]
                    global sword_id_counter
                    sword_id_counter += 1
                    server_sword_swings[sword_id_counter] = (p.id, direction, SWORD_LIFETIME_TICKS)

                elif data.startswith(b"respawn"):
                    p = players.get(self)
                    if not p or p._saved_id is None:
                        return
                    p.id = p._saved_id
                    p._saved_id = None
                    p.hp = 100
                    p.x = 1700
                    p.y = 2100
                    inv_str = "|".join(str(i) for i in p.inventory)
                    msg = f"login True {p.id} {p.hp} {p.x} {p.y} {inv_str}".encode()
                    stream_id = self._quic.get_next_available_stream_id()
                    self._quic.send_stream_data(stream_id, msg, end_stream=False)
                    self.transmit()
                    print(f"[RESPAWN] Player {p.id} respawned")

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
                        threading.Thread(target=remote_save_inventory, args=(p.id, p.inventory), daemon=True).start()

                elif data.startswith(b"pickup "):
                    payload = data[7:]
                    if len(payload) != 4:
                        return
                    item_id = struct.unpack("!I", payload)[0]
                    p = players.get(self)
                    if not p or p.id is None:
                        return
                    now = time.time()
                    if now - p.skill_cooldowns.get("_last_pickup", 0) < PICKUP_RATE_LIMIT:
                        return
                    p.skill_cooldowns["_last_pickup"] = now
                    if item_id in dropped_items:
                        ix, iy, itype, _ = dropped_items[item_id]
                        if itype not in VALID_ITEM_TYPES:
                            return
                        dist = math.hypot(p.x - ix, p.y - iy)
                        if dist <= 100:
                            slot = p.add_item(itype)
                            if slot is not False:
                                del dropped_items[item_id]
                                reply = f"item_picked {slot} {itype}".encode()
                                sid = self._quic.get_next_available_stream_id()
                                self._quic.send_stream_data(sid, reply, end_stream=True)
                                self.transmit()
                                threading.Thread(target=remote_save_inventory, args=(p.id, p.inventory), daemon=True).start()

        except Exception as e:
            print(f"[ERROR] {e}")
            traceback.print_exc()

    def handle_inventory_message(self, data) -> None:
        if len(data) != 4:
            return
        action, slot1, slot2_or_item = struct.unpack("!BBH", data)
        player = players.get(self)
        if not player or player.id is None:
            return
        # action=1 (add item) is NOT allowed from client - items only come from server-side pickup
        if action == 2:
            player.remove_item(slot1)
        elif action == 3:
            player.replace_item(slot1, slot2_or_item)
        if player.id is not None:
            threading.Thread(target=remote_save_inventory, args=(player.id, player.inventory), daemon=True).start()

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
    def damage_player(conn, p, amount):
        if getattr(p, 'shield_active', False):
            return
        p.hp = max(0, p.hp - amount)
        conn.send_hp_update(p.hp)
        if p.hp <= 0:
            conn.send_death()
            print(f"[DEATH] Player {p.id} died")
            p._saved_id = p.id
            p.id = None  # remove from game until respawn

    @staticmethod
    def damage_monster(mid, amount):
        if mid not in monsters:
            return
        mx, my, mondir, speed, mtype, last_attack, hp = monsters[mid]
        hp = max(0, hp - amount)
        if hp <= 0:
            del monsters[mid]
            for _ in range(2):
                global dropped_item_counter
                dropped_item_counter += 1
                offset_x = random.randint(-40, 40)
                offset_y = random.randint(-40, 40)
                dropped_items[dropped_item_counter] = (mx + offset_x, my + offset_y, random.choice(LOOT_TABLE), time.time())
                offset_x = random.randint(-40, 40)
                offset_y = random.randint(-40, 40)
                dropped_items[dropped_item_counter] = (mx + offset_x, my + offset_y, random.choice(LOOT_TABLE))
            spawn = MONSTER_SPAWN_POSITIONS.get(mid)
            if spawn:
                spawn_x, spawn_y, sp, mt = spawn
                monster_respawn_queue.append((time.time() + MONSTER_RESPAWN_DELAY, mid, (spawn_x, spawn_y, sp, mt)))
            print(f"[KILL] Monster {mid} killed, respawning in {MONSTER_RESPAWN_DELAY}s")
        else:
            monsters[mid] = (mx, my, mondir, speed, mtype, last_attack, hp)

    @staticmethod
    def tick_bullets():
        to_remove = []
        speed = BULLET_SPEED_PPS / fps_max
        all_players = [(conn, p) for conn, p in [(c, players.get(c)) for c in list(connected_clients)] if p and p.id is not None]

        for bid, (shooter_id, x, y, direction, ticks, btype) in list(server_bullets.items()):
            if shooter_id >= 0:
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

            hit = False

            damage = BULLET_DAMAGE // 2 if btype == 1 else BULLET_DAMAGE
            if shooter_id >= 0:
                for mid, (mx, my2, mondir, spd, mtype, last_attack, mhp) in list(monsters.items()):
                    if math.hypot(x - mx, y - my2) < 40:
                        GameServer.damage_monster(mid, damage)
                        hit = True
                        break
            else:
                for conn, p in all_players:
                    if math.hypot(x - p.x, y - p.y) < 40:
                        GameServer.damage_player(conn, p, damage)
                        hit = True
                        break

            new_ticks = ticks - 1
            if new_ticks <= 0 or hit:
                to_remove.append(bid)
            else:
                server_bullets[bid] = (shooter_id, x, y, direction, new_ticks, btype)

        for bid in to_remove:
            del server_bullets[bid]

    @staticmethod
    def tick_sword_swings():
        to_remove = []
        all_players = [(conn, p) for conn, p in [(c, players.get(c)) for c in list(connected_clients)] if p and p.id is not None]

        for sid, (swinger_id, direction, ticks) in list(server_sword_swings.items()):
            if sid not in sword_hits_processed:
                sword_hits_processed.add(sid)

                if swinger_id >= 0:
                    _, swinger = players.get_by_id(swinger_id)
                    if swinger:
                        left, right, bottom, top = get_sword_hit_box(swinger.x, swinger.y, direction)
                        for mid, (mx, my, mondir, spd, mtype, last_attack, mhp) in list(monsters.items()):
                            if left <= mx <= right and bottom <= my <= top:
                                GameServer.damage_monster(mid, SWORD_DAMAGE)
                else:
                    mid = swinger_id
                    if mid in monsters:
                        mx, my, mondir, spd, mtype, last_attack, mhp = monsters[mid]
                        left, right, bottom, top = get_sword_hit_box(mx, my, direction)
                        for conn, p in all_players:
                            if left <= p.x <= right and bottom <= p.y <= top:
                                GameServer.damage_player(conn, p, SWORD_DAMAGE)

            new_ticks = ticks - 1
            if new_ticks <= 0:
                to_remove.append(sid)
                sword_hits_processed.discard(sid)
            else:
                server_sword_swings[sid] = (swinger_id, direction, new_ticks)

        for sid in to_remove:
            del server_sword_swings[sid]

    @staticmethod
    def tick_monster_respawns():
        now = time.time()
        to_respawn = [entry for entry in monster_respawn_queue if now >= entry[0]]
        for entry in to_respawn:
            _, mid, (spawn_x, spawn_y, speed, mtype) = entry
            hp = MONSTER_BASE_HP[mtype]
            monsters[mid] = (spawn_x, spawn_y, 3, speed, mtype, 0, hp)
            monster_respawn_queue.remove(entry)
            print(f"[RESPAWN] Monster {mid} respawned")

    @staticmethod
    def tick_dropped_items():
        now = time.time()
        expired = [iid for iid, (_, _, _, drop_time) in dropped_items.items()
                   if now - drop_time > ITEM_DESPAWN_TIME]
        for iid in expired:
            del dropped_items[iid]

    @staticmethod
    def handle_monster_attack(mid, mtype, mx, my, angle, mondir):
        if mtype == "far":
            global bullet_id_counter
            bullet_id_counter += 1
            server_bullets[bullet_id_counter] = (mid, mx, my, angle, BULLET_LIFETIME_TICKS, 0)
        else:
            global sword_id_counter
            sword_id_counter += 1
            server_sword_swings[sword_id_counter] = (mid, mondir, SWORD_LIFETIME_TICKS)

    @staticmethod
    def update_monsters_pos(dt):
        active_players = [p for p in players.all() if p.id is not None]
        if not active_players:
            return
        for mid, (mx, my, mondir, speed, mtype, last_attack, hp) in list(monsters.items()):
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
            if (mtype == "close" and closest_distance <= 30) or (mtype == "far" and closest_distance <= 300):
                if now - last_attack >= 0.5:
                    GameServer.handle_monster_attack(mid, mtype, mx, my, angle_deg, mondir)
                    last_attack = now
            else:
                mx += speed * math.cos(angle) * dt
                my += speed * math.sin(angle) * dt
            monsters[mid] = (round(mx, 2), round(my, 2), mondir, speed, mtype, last_attack, hp)

    @staticmethod
    def build_state_packet() -> bytes:
        player_list = [p for p in players.all() if p.id is not None]
        player_data = struct.pack("!H", len(player_list))
        for p in player_list:
            player_data += struct.pack("!IIIBB", p.id, p.x, p.y, p.direction, p.equipped)

        bullet_list = list(server_bullets.items())
        bullet_data = struct.pack("!H", len(bullet_list))
        for bid, (id, x, y, direction, _, btype) in bullet_list:
            bullet_data += struct.pack("!iiiiff", bid, id, round(x), round(y), float(direction), float(btype))

        sword_list = list(server_sword_swings.items())
        sword_data = struct.pack("!H", len(sword_list))
        for sid, (id, direction, _) in sword_list:
            sword_data += struct.pack("!iii", sid, id, direction)

        monster_list = list(monsters.items())
        monster_data = struct.pack("!H", len(monster_list))
        for mid, (x, y, direction, _, mtype, _, _) in monster_list:
            mtype_int = 2 if mtype == "far" else 1
            monster_data += struct.pack("!iffBB", mid, float(x), float(y), int(direction), mtype_int)

        items_list = list(dropped_items.items())
        items_data = struct.pack("!H", len(items_list))
        for iid, (x, y, itype, _) in items_list:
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

                now = asyncio.get_event_loop().time()
                actual_dt = now - last_time
                last_time = now
                fps_samples.append(1.0 / actual_dt if actual_dt > 0 else 0)
                if len(fps_samples) > fps_max:
                    fps_samples.pop(0)
                avg_fps = sum(fps_samples) / len(fps_samples)

                if connected_clients:
                    GameServer.tick_bullets()
                    GameServer.tick_sword_swings()
                    GameServer.tick_monster_respawns()
                    GameServer.tick_dropped_items()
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
                if tick_count % (fps_max * 3) == 0:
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
    global lb_socket, lb_db_socket
    LB_HOST = os.environ.get("LB_HOST", "127.0.0.1")
    while True:
        try:
            ctrl = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            print("[SERVER] Connecting to load balancer...")
            ctrl.connect((LB_HOST, 9001))
            lb_socket = ctrl
            print("[LB] Control channel connected")
            ctrl.send((f"REGISTER:{my_port}\n").encode())

            db_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            db_sock.connect((LB_HOST, 9001))
            lb_db_socket = db_sock
            db_sock.send((f"REGISTER_DB:{my_port}\n").encode())
            print("[LB] DB channel connected")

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
                                proto._quic.send_stream_data(stream_id, f"connect_to {new_port}".encode(), end_stream=True)
                                proto.transmit()
                                print(f"[LB] Sent connect_to {new_port} to player {pid}")

                    elif msg.startswith("MIRROR"):
                        parts = msg.split(":")
                        pid, mirror_port = int(parts[1]), int(parts[2])
                        for proto in list(connected_clients):
                            p = players.get(proto)
                            if p and p.id == pid:
                                stream_id = proto._quic.get_next_available_stream_id()
                                proto._quic.send_stream_data(stream_id, f"mirror_to {mirror_port}".encode(), end_stream=True)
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
    while lb_db_socket is None:
        time.sleep(0.1)
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass