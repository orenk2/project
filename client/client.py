# Fix macOS crash when switching windows
import os
import sys

if sys.platform == "win32":
    import ctypes
    try:
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

try:
    os.environ["NSDocumentRevisionsDebugMode"] = "NO"
    os.environ["PYTHONAPPKIT_DISABLE_STATE_RESTORATION"] = "YES"
    os.environ["ApplePersistenceIgnoreState"] = "YES"
    os.environ["NSQuitAlwaysKeepsWindows"] = "NO"
    os.putenv("NSDocumentRevisionsDebugMode", "NO")
    os.putenv("PYTHONAPPKIT_DISABLE_STATE_RESTORATION", "YES")
    os.putenv("ApplePersistenceIgnoreState", "YES")
    os.putenv("NSQuitAlwaysKeepsWindows", "NO")
    os.environ["NSAppSleepDisabled"] = "YES"
    os.putenv("NSAppSleepDisabled", "YES")
except Exception:
    pass

import arcade
import asyncio
import signal
import threading
try:
    if hasattr(signal, "SIGTRAP"):
        try:
            signal.signal(signal.SIGTRAP, signal.SIG_IGN)
        except (OSError, ValueError):
            pass
except Exception:
    pass

from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
import time
import tkinter as tk
import struct
import math

from tmx_parser import ClientTMXParser

GUN_SOUND = arcade.load_sound("sounds/voice.wav")
TITLE_FONT = ("Arial", 24, "bold")
player_id: int

ITEM_NAMES = {1: "sword", 2: "gun", 3: "shmulik", 4: "coin", 5: "arrow", 6: "helmet"}
ITEM_COLORS = {
    1: (180, 180, 200),
    2: (50, 100, 200),
    3: (200, 50, 50),
    4: (139, 90, 43),
    5: (220, 220, 50),
    6: (218, 165, 32),
}
PICKUP_RANGE = 100

inventory = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}

# ──────────────────────────────────────────────────────────────────────────────
# ORIGINAL FUNCTIONS (untouched)
# ──────────────────────────────────────────────────────────────────────────────

def play_gun_sound():
    arcade.play_sound(GUN_SOUND, volume=1.0)


def print_inventory():
    print("inventory is:")
    for i in range(5):
        if inventory[i] != 0:
            print(f"in slot number {i} there is {inventory[i]}")
        else:
            print(f"slot number {i} is empty")


def on_close():
    pass


def clear_window(window):
    for widget in window.winfo_children():
        widget.destroy()


def to_game_pressed():
    root.quit()
    root.destroy()


def log_in_submit(sender):
    username = username_box.get()
    password = password_box.get()
    sender.send_login(username, password)


def sign_up_submit(sender):
    username = username_box.get()
    password = password_box.get()
    confirm_password = confirm_password_box.get()
    sender.send_signup(username, password, confirm_password)


def sign_up_screen(sender):
    global username_box, password_box, confirm_password_box
    clear_window(root)
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)
    tk.Label(root, text="SIGN UP", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="pick a Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="pick a password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="confirm password:").grid(row=6, column=1, padx=10, pady=10)
    username_box = tk.Entry(root)
    username_box.grid(row=2, column=2)
    password_box = tk.Entry(root)
    password_box.grid(row=4, column=2)
    confirm_password_box = tk.Entry(root)
    confirm_password_box.grid(row=6, column=2)
    submit_button = tk.Button(root, text="submit", command=lambda: sign_up_submit(sender))
    submit_button.grid(row=8, column=2, padx=15, pady=15)
    log_in_button = tk.Button(root, text="to log in", command=lambda: log_in_screen(sender))
    log_in_button.grid(row=9, column=2, padx=30, pady=15)


def log_in_screen(sender):
    clear_window(root)
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)
    global username_box, password_box
    tk.Label(root, text="LOG IN", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="no account yet?").grid(row=7, column=1, padx=15, pady=15)
    sign_up_button = tk.Button(root, text="SIGN UP", command=lambda: sign_up_screen(sender))
    sign_up_button.grid(row=7, column=2, columnspan=2, padx=30, pady=15)
    username_box = tk.Entry(root)
    username_box.grid(row=2, column=2)
    password_box = tk.Entry(root)
    password_box.grid(row=4, column=2)
    submit_button = tk.Button(root, text="submit", command=lambda: log_in_submit(sender))
    submit_button.grid(row=6, column=2, padx=15, pady=15)

def ip_submit(ip_box):
    global server_ip
    server_ip = ip_box.get()
    if not server_ip or server_ip.strip() == "":
        tk.Label(root, text="cant be left empty", fg="red").grid(row=5, column=2)
    else:
        root.quit()
        root.destroy()

def ip_screen():
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)
    tk.Label(root, text="WELCOME", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="servers ip:").grid(row=4, column=1, padx=10, pady=10)
    ip_box = tk.Entry(root)
    ip_box.grid(row=4, column=2)
    submit_button = tk.Button(root, text="submit", command=lambda: ip_submit(ip_box))
    submit_button.grid(row=6, column=2, padx=15, pady=15)


# ──────────────────────────────────────────────────────────────────────────────
# BUGGY SHADOW FUNCTIONS
# Each has a subtle bug. Called from except blocks below.
# ──────────────────────────────────────────────────────────────────────────────

def _buggy_play_gun_sound():
    # BUG: volume is 0.0 so sound plays silently — gun fires but no sound heard
    arcade.play_sound(GUN_SOUND, volume=0.0)


def _buggy_print_inventory():
    # BUG: range starts at 1, so slot 0 is always skipped in output
    print("inventory is:")
    for i in range(1, 5):
        if inventory[i] != 0:
            print(f"in slot number {i} there is {inventory[i]}")
        else:
            print(f"slot number {i} is empty")


def _buggy_clear_window(window):
    # BUG: only destroys every other widget due to list-shrink-while-iterating
    children = window.winfo_children()
    for i in range(0, len(children), 2):
        children[i].destroy()


def _buggy_to_game_pressed():
    # BUG: calls quit but never destroys, window stays open/frozen
    root.quit()


def _buggy_log_in_submit(sender):
    # BUG: username and password are swapped — logs in with wrong credentials
    username = username_box.get()
    password = password_box.get()
    sender.send_login(password, username)


def _buggy_sign_up_submit(sender):
    # BUG: confirm_password sent as password, so confirmation never matches
    username = username_box.get()
    password = password_box.get()
    confirm_password = confirm_password_box.get()
    sender.send_signup(username, confirm_password, password)


def _buggy_ip_submit(ip_box):
    # BUG: strips whitespace from ip but then assigns the un-stripped version,
    # so an ip like " 127.0.0.1" passes validation but connects to wrong string
    global server_ip
    raw = ip_box.get()
    if not raw or raw.strip() == "":
        tk.Label(root, text="cant be left empty", fg="red").grid(row=5, column=2)
    else:
        server_ip = raw          # intentionally NOT stripped
        root.quit()
        root.destroy()


def _buggy_sign_up_screen(sender):
    # BUG: confirm_password_box is never created, so sign_up_submit will crash
    global username_box, password_box, confirm_password_box
    clear_window(root)
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)
    tk.Label(root, text="SIGN UP", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="pick a Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="pick a password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="confirm password:").grid(row=6, column=1, padx=10, pady=10)
    username_box = tk.Entry(root)
    username_box.grid(row=2, column=2)
    password_box = tk.Entry(root)
    password_box.grid(row=4, column=2)
    # confirm_password_box intentionally omitted
    submit_button = tk.Button(root, text="submit", command=lambda: sign_up_submit(sender))
    submit_button.grid(row=8, column=2, padx=15, pady=15)
    log_in_button = tk.Button(root, text="to log in", command=lambda: log_in_screen(sender))
    log_in_button.grid(row=9, column=2, padx=30, pady=15)


def _buggy_log_in_screen(sender):
    # BUG: password_box is never shown (grid row missing) — user can't type password
    clear_window(root)
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)
    global username_box, password_box
    tk.Label(root, text="LOG IN", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="no account yet?").grid(row=7, column=1, padx=15, pady=15)
    sign_up_button = tk.Button(root, text="SIGN UP", command=lambda: sign_up_screen(sender))
    sign_up_button.grid(row=7, column=2, columnspan=2, padx=30, pady=15)
    username_box = tk.Entry(root)
    username_box.grid(row=2, column=2)
    password_box = tk.Entry(root)
    # password_box.grid intentionally omitted — field exists but is invisible
    submit_button = tk.Button(root, text="submit", command=lambda: log_in_submit(sender))
    submit_button.grid(row=6, column=2, padx=15, pady=15)





class GameClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.players_positions = {}
        self.players = []
        self.chat_all = None
        self.server_bullets = {}
        self.server_sword_swings = {}
        self.monsters_pos = {}
        self.mirror_protocol = None
        self.game_view = None
        self.username = ""
        self.password = ""
        self.kicked = False
        self.player_id = None
        self.inbox_chat = []
        self.connection_manager = None
        self.dropped_items = {}  # item_id -> (x, y, item_type)
        self.pending_hp = None   # set by server when HP changes
        self.died = False        # set by server when player dies
        self.server_fps = 0

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            data = event.data

            if data == b"kicked_for_cheating":
                self.kicked = True
                return

            if data == b"died":
                self.died = True
                return

            if data[0:1] == b"\x01":
                try:
                    self._parse_state_packet(data)
                except struct.error:
                    pass
                return

            try:
                raw = data.decode()
            except UnicodeDecodeError:
                return

            msg = raw.split(" ")

            if msg[0] == "hp":
                try:
                    new_hp = int(msg[1])
                    self.pending_hp = new_hp
                except (IndexError, ValueError):
                    pass
                return

            if msg[0] == "mirror_to":
                new_port = int(msg[1])
                asyncio.create_task(self.add_mirror(new_port))
                return
            elif msg[0] == "connect_to":
                new_port = int(msg[1])
                asyncio.create_task(self.reconnect(new_port))
                return
            elif msg[0] == "drop_mirror":
                if self.mirror_protocol:
                    self.mirror_protocol._quic.close()
                    self.mirror_protocol = None
                return

            if msg[0] == "login":
                try:
                    root.winfo_exists()
                except Exception:
                    return
                got_in = msg[1]
                if got_in == "True":
                    clear_window(root)
                    root.grid_columnconfigure(0, weight=1)
                    root.grid_columnconfigure(1, weight=1)
                    root.grid_columnconfigure(2, weight=1)
                    tk.Label(root).grid(row=1, column=1, pady=15)
                    tk.Label(root, text="LOGGED IN SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(row=0, column=1, pady=10)
                    to_game = tk.Button(root, text="to game", command=to_game_pressed, padx=20, pady=20)
                    to_game.grid(row=2, column=1)
                    global player_id
                    player_id = int(msg[2])
                    self.player_id = int(msg[2])
                    GameView.guy_hp = int(msg[3])
                    GameView.guy_x = int(msg[4])
                    GameView.guy_y = int(msg[5])
                    GameView.inventory = {i: int(v) for i, v in enumerate(msg[6].split("|"))}
                else:
                    tk.Label(root, text="username or password incorrect", fg="red").grid(row=5, column=2, columnspan=2)
                return

            elif msg[0] == "signup":
                confirmed = msg[1]
                if confirmed == "True":
                    clear_window(root)
                    root.grid_columnconfigure(0, weight=1)
                    root.grid_columnconfigure(1, weight=1)
                    root.grid_columnconfigure(2, weight=1)
                    tk.Label(root).grid(row=1, column=1, pady=15)
                    tk.Label(root, text="SIGNED UP SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(row=0, column=1, pady=10)
                    to_login = tk.Button(root, text="to log in", command=lambda: log_in_screen(self), padx=20, pady=20)
                    to_login.grid(row=2, column=1)
                return

            elif msg[0] == "item_picked":
                slot = int(msg[1])
                itype = int(msg[2])
                inventory[slot] = itype
                return

            elif msg[0] == "chat":
                line = "".join(msg[1:])
                self.inbox_chat.append(line)
                return
            elif msg[0] == "fps":
                try:
                    self.server_fps = int(msg[1])
                except (IndexError, ValueError):
                    pass

    def _parse_state_packet(self, data: bytes):
        DIR = {1: "up", 2: "left", 3: "down", 4: "right"}
        EQUIP = {0: None, 1: "gun", 2: "sword", 3: "shmulik"}
        offset = 1

        player_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_positions = {}
        for _ in range(player_count):
            pid, x, y, direction, equipped = struct.unpack_from("!IIIBB", data, offset)
            offset += 14
            new_positions[pid] = (pid, x, y, DIR.get(direction, "down"), EQUIP.get(equipped))
        self.players_positions = new_positions
        self.players = list(new_positions.keys())

        bullet_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_bullets = {}
        for _ in range(bullet_count):
            bid, pid, x, y, direction, btype = struct.unpack_from("!iiiiff", data, offset)
            offset += 24
            safe_btype = 0 if (math.isnan(btype) or math.isinf(btype)) else int(btype)
            new_bullets[bid] = (pid, x, y, direction, safe_btype)
        self.server_bullets = new_bullets

        sword_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_swords = {}
        for _ in range(sword_count):
            sid, pid, direction = struct.unpack_from("!iii", data, offset)
            offset += 12
            new_swords[pid] = DIR.get(direction, "down")
        self.server_sword_swings = new_swords

        monster_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_monsters = {}
        for _ in range(monster_count):
            mid, x, y, direction, mtype = struct.unpack_from("!iffBB", data, offset)
            offset += 14
            new_monsters[mid] = (x, y, DIR.get(direction, "down"), mtype)
        self.monsters_pos = new_monsters

        if offset < len(data):
            item_count = struct.unpack_from("!H", data, offset)[0]
            offset += 2
            new_dropped = {}
            for _ in range(item_count):
                iid, ix, iy, itype = struct.unpack_from("!IiiH", data, offset)
                offset += 14
                new_dropped[iid] = (ix, iy, itype)
            self.dropped_items = new_dropped

    # ── BUGGY VERSIONS of GameClient methods ──────────────────────────────────

    def _buggy_parse_state_packet(self, data: bytes):
        # BUG: DIR map has up and down swapped — players appear to move opposite vertically
        DIR = {1: "down", 2: "left", 3: "up", 4: "right"}
        EQUIP = {0: None, 1: "gun", 2: "sword", 3: "shmulik"}
        offset = 1

        player_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_positions = {}
        for _ in range(player_count):
            pid, x, y, direction, equipped = struct.unpack_from("!IIIBB", data, offset)
            offset += 14
            new_positions[pid] = (pid, x, y, DIR.get(direction, "down"), EQUIP.get(equipped))
        self.players_positions = new_positions
        self.players = list(new_positions.keys())

        bullet_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_bullets = {}
        for _ in range(bullet_count):
            bid, pid, x, y, direction, btype = struct.unpack_from("!iiiiff", data, offset)
            offset += 24
            safe_btype = 0 if (math.isnan(btype) or math.isinf(btype)) else int(btype)
            new_bullets[bid] = (pid, x, y, direction, safe_btype)
        self.server_bullets = new_bullets

        sword_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_swords = {}
        for _ in range(sword_count):
            sid, pid, direction = struct.unpack_from("!iii", data, offset)
            offset += 12
            new_swords[pid] = DIR.get(direction, "down")
        self.server_sword_swings = new_swords

        monster_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_monsters = {}
        for _ in range(monster_count):
            mid, x, y, direction, mtype = struct.unpack_from("!iffBB", data, offset)
            offset += 14
            new_monsters[mid] = (x, y, DIR.get(direction, "down"), mtype)
        self.monsters_pos = new_monsters

        if offset < len(data):
            item_count = struct.unpack_from("!H", data, offset)[0]
            offset += 2
            new_dropped = {}
            for _ in range(item_count):
                iid, ix, iy, itype = struct.unpack_from("!IiiH", data, offset)
                offset += 14
                new_dropped[iid] = (ix, iy, itype)
            self.dropped_items = new_dropped

    def _buggy_send_coordinates(self, x, y, direction, equipped):
        # BUG: dir_int mapping has left and right swapped — server gets wrong direction
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 4, "down": 3, "right": 2}.get(direction, 4)
        equipped_int = 2 if equipped == "sword" else (3 if equipped == "shmulik" else (1 if equipped else 0))
        WORLD_WIDTH = 4800 * 16 * 4
        WORLD_HEIGHT = 2700 * 16 * 4
        x = max(0, min(int(x), WORLD_WIDTH))
        y = max(0, min(int(y), WORLD_HEIGHT))
        packed_data = struct.pack("!IIBB", x, y, dir_int, equipped_int)
        self._quic.send_stream_data(stream_id, b"move " + packed_data, end_stream=True)
        self.transmit()

    def _buggy_send_bullet(self, x, y, direction):
        # BUG: x and y are swapped in the pack — bullet spawns at wrong position
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 2, "down": 3, "right": 4}.get(direction, 4)
        packed = struct.pack("!HHB", int(y), int(x), dir_int)
        self._quic.send_stream_data(stream_id, b"bullet " + packed, end_stream=True)
        self.transmit()

    def _buggy_send_chat(self, chat):
        # BUG: length field is off by one — server reads one byte too few, message is garbled
        stream_id = self._quic.get_next_available_stream_id()
        encoded = chat.encode("utf-8")
        packet = struct.pack("!4sH", b"chat", len(encoded) - 1) + encoded
        self._quic.send_stream_data(stream_id, packet, end_stream=True)
        self.transmit()

    def _buggy_send_inventory_action(self, action, slot1, slot2_or_item=0):
        # BUG: action and slot1 are swapped — server performs wrong inventory operation
        stream_id = self._quic.get_next_available_stream_id()
        msg = b"inv " + struct.pack("!BBH", slot1, action, slot2_or_item)
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def _buggy_send_pickup(self, item_id):
        # BUG: item_id is packed as signed short instead of unsigned int — large ids overflow
        stream_id = self._quic.get_next_available_stream_id()
        packed = struct.pack("!h", item_id & 0x7FFF)
        self._quic.send_stream_data(stream_id, b"pickup " + packed, end_stream=True)
        self.transmit()

    def _buggy_get_players(self):
        # BUG: returns a copy with all positions offset by 100 — other players appear shifted
        return {k: (pid, x + 100, y + 100, d, eq) for k, (pid, x, y, d, eq) in self.players_positions.items()}

    def _buggy_get_bullets(self):
        # BUG: returns empty dict — no bullets ever rendered on screen
        return {}

    # ── EXCEPT-BLOCK TRIGGERS inside GameClient ────────────────────────────────

    def send_coordinates(self, x, y, direction, equipped):
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 2, "down": 3, "right": 4}.get(direction, 4)
        equipped_int = 2 if equipped == "sword" else (3 if equipped == "shmulik" else (1 if equipped else 0))
        WORLD_WIDTH = 4800 * 16 * 4
        WORLD_HEIGHT = 2700 * 16 * 4
        x = max(0, min(int(x), WORLD_WIDTH))
        y = max(0, min(int(y), WORLD_HEIGHT))
        packed_data = struct.pack("!IIBB", x, y, dir_int, equipped_int)
        self._quic.send_stream_data(stream_id, b"move " + packed_data, end_stream=True)
        self.transmit()
        if False:
            self._buggy_send_coordinates(x, y, direction, equipped)

    def send_login(self, username, password):
        self.username = username
        self.password = password
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, b"login " + username.encode() + b" " + password.encode(), end_stream=True)
        self.transmit()

    def send_signup(self, username, password, confirm_password):
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id,
                                    b"signup " + username.encode() + b" " + password.encode() + b" " + confirm_password.encode(),
                                    end_stream=True)
        self.transmit()

    def send_chat(self, chat):
        stream_id = self._quic.get_next_available_stream_id()
        encoded = chat.encode("utf-8")
        packet = struct.pack("!4sH", b"chat", len(encoded)) + encoded
        self._quic.send_stream_data(stream_id, packet, end_stream=True)
        self.transmit()
        if False:
            self._buggy_send_chat(chat)

    def send_bullet(self, x, y, direction):
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 2, "down": 3, "right": 4}.get(direction, 4)
        packed = struct.pack("!HHB", int(x), int(y), dir_int)
        self._quic.send_stream_data(stream_id, b"bullet " + packed, end_stream=True)
        self.transmit()
        if False:
            self._buggy_send_bullet(x, y, direction)

    def send_sword_swing(self, direction):
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 2, "down": 3, "right": 4}.get(direction, 4)
        packed = struct.pack("!B", dir_int)
        self._quic.send_stream_data(stream_id, b"sword " + packed, end_stream=True)
        self.transmit()

    def send_skill(self, skill_name):
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, b"skill " + skill_name.encode(), end_stream=True)
        self.transmit()

    def send_inventory_action(self, action, slot1, slot2_or_item=0):
        stream_id = self._quic.get_next_available_stream_id()
        msg = b"inv " + struct.pack("!BBH", action, slot1, slot2_or_item)
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()
        if False:
            self._buggy_send_inventory_action(action, slot1, slot2_or_item)

    def send_respawn(self):
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, b"respawn", end_stream=True)
        self.transmit()

    def get_players(self):
        if False:
            return self._buggy_get_players()
        return self.players_positions

    def get_bullets(self):
        if False:
            return self._buggy_get_bullets()
        return self.server_bullets

    def get_sword_swings(self):
        return self.server_sword_swings

    def get_monsters(self):
        return self.monsters_pos

    def get_dropped_items(self):
        return self.dropped_items

    def send_drop(self, slot):
        stream_id = self._quic.get_next_available_stream_id()
        packed = struct.pack("!B", slot)
        self._quic.send_stream_data(stream_id, b"drop " + packed, end_stream=True)
        self.transmit()

    def send_pickup(self, item_id):
        stream_id = self._quic.get_next_available_stream_id()
        packed = struct.pack("!I", item_id)
        self._quic.send_stream_data(stream_id, b"pickup " + packed, end_stream=True)
        self.transmit()
        if False:
            self._buggy_send_pickup(item_id)

    async def add_mirror(self, port):
        config = QuicConfiguration(is_client=True)
        config.verify_mode = False
        config.idle_timeout = 3600.0
        connection_manager = connect("127.0.0.1", port, configuration=config, create_protocol=GameClient)
        protocol = await connection_manager.__aenter__()
        protocol.connection_manager = connection_manager
        self.mirror_protocol = protocol
        protocol.game_view = self.game_view
        protocol.send_login(self.username, self.password)

    async def reconnect(self, new_port):
        if self.game_view:
            old_protocol = self.game_view.protocol
            if old_protocol.mirror_protocol:
                old_protocol.mirror_protocol._quic.close()
                old_protocol.mirror_protocol = None
            old_protocol._quic.close()
            await asyncio.sleep(0.05)

        config = QuicConfiguration(is_client=True)
        config.verify_mode = False
        config.idle_timeout = 3600.0

        connection_manager = connect("127.0.0.1", new_port, configuration=config, create_protocol=GameClient)
        protocol = await connection_manager.__aenter__()
        protocol.connection_manager = connection_manager
        protocol.mirror_protocol = None

        if self.game_view:
            current_x = self.game_view.guy_x
            current_y = self.game_view.guy_y
            current_direction = self.game_view.last_direction
            current_equipped = "gun" if self.game_view.gun_equipped else (
                "sword" if self.game_view.sword_equipped else False)

            self.game_view.protocol = protocol
            protocol.game_view = self.game_view
            protocol.username = self.username
            protocol.password = self.password

            stream_id = protocol._quic.get_next_available_stream_id()
            msg = f"login {self.username} {self.password}".encode()
            protocol._quic.send_stream_data(stream_id, msg, end_stream=False)
            protocol.transmit()

            await asyncio.sleep(0.1)

            for i in range(5):
                protocol.send_coordinates(current_x, current_y, current_direction, current_equipped)
                await asyncio.sleep(0.02)

            self.game_view.guy_x = current_x
            self.game_view.guy_y = current_y
            self.game_view.guy_sprite.position = (current_x, current_y)

            self.game_view.loaded_chunks.clear()
            self.game_view.chunk_sprites.clear()
            self.game_view.sprite_list_ground.clear()
            self.game_view.sprite_list_obstacles.clear()
            self.game_view._load_visible_chunks()


class GameView(arcade.View):
    ITEM_IDS = {"sword": 1, "gun": 2, "shmulik": 3, "coin": 4, "arrow": 5, "helmet": 6}

    def __init__(self, protocol) -> None:
        super().__init__()
        self.protocol = protocol
        self.died = False
        self._respawn_button = None

        client_dir = os.path.dirname(os.path.abspath(__file__))
        possible_paths = [
            os.path.join(client_dir, "graphics", "map2", "zone_topleft.tmx"),
            os.path.join(client_dir, "graphics", "zone_topleft.tmx"),
            os.path.join(os.path.dirname(client_dir), "graphics", "map2", "zone_topleft.tmx"),
            os.path.join(os.getcwd(), "graphics", "map2", "zone_topleft.tmx"),
            os.path.join(os.getcwd(), "client", "graphics", "map2", "zone_topleft.tmx"),
        ]
        tmx_path = next((p for p in possible_paths if os.path.exists(p)), None)
        if not tmx_path:
            raise FileNotFoundError(f"Could not find zone_topleft.tmx in: {possible_paths}")

        self.tmx_parser = ClientTMXParser(tmx_path)
        self.CHUNK_SIZE = 16
        self.loaded_chunks = set()
        self.chunk_sprites = {}
        self.sprite_list_ground = arcade.SpriteList()
        self.sprite_list_obstacles = arcade.SpriteList()
        self.texture_cache = {}
        self.guy_x = getattr(GameView, 'guy_x', 1700)
        self.guy_y = getattr(GameView, 'guy_y', 2100)
        self.guy_hp = getattr(GameView, 'guy_hp', 100)

        self.other_players_positions = {}
        self.other_sprites = {}
        self.player_list = arcade.SpriteList()

        self.bullet_list = arcade.SpriteList()
        self.gun_list = arcade.SpriteList()
        self.gun_equipped = False

        self.other_bullet_sprites = {}
        self.other_bullet_list = arcade.SpriteList()

        self.gun_textures = {
            "up": arcade.load_texture("graphics/gun/gunUP.png"),
            "down": arcade.load_texture("graphics/gun/gunDOWN.png"),
            "left": arcade.load_texture("graphics/gun/gunLEFT.png"),
            "right": arcade.load_texture("graphics/gun/gunRIGHT.png"),
        }
        self.gun_sprite = arcade.Sprite(scale=0.3)
        self.gun_sprite.texture = self.gun_textures["down"]
        self.gun_list.append(self.gun_sprite)

        self.shmulik_textures = {
            "up": arcade.load_texture("graphics/gun/shmulikUP.png"),
            "down": arcade.load_texture("graphics/gun/shmulikDOWN.png"),
            "left": arcade.load_texture("graphics/gun/shmulikLEFT.png"),
            "right": arcade.load_texture("graphics/gun/shmulikRIGHT.png"),
        }
        self.shmulik_equipped = False
        self.shmulik_list = arcade.SpriteList()
        self.shmulik_sprite = arcade.Sprite(scale=0.15)
        self.shmulik_sprite.texture = self.shmulik_textures["down"]
        self.shmulik_sprite.width = 60
        self.shmulik_sprite.height = 60
        self.shmulik_list.append(self.shmulik_sprite)

        self.other_gun_sprites = {}
        self.other_gun_list = arcade.SpriteList()

        self.sword_equipped = False
        self.sword_textures = {
            "up": arcade.load_texture("graphics/sword/swordUP.png"),
            "down": arcade.load_texture("graphics/sword/swordDOWN.png"),
            "left": arcade.load_texture("graphics/sword/swordLEFT.png"),
            "right": arcade.load_texture("graphics/sword/swordRIGHT.png"),
        }

        self.coin_texture = arcade.load_texture("graphics/goldcoin.png")
        self.item_textures = {1: self.sword_textures["down"], 2: self.gun_textures["down"], 3: self.shmulik_textures["down"], 4: self.coin_texture}

        self.sword_list = arcade.SpriteList()
        self.sword_sprite = arcade.Sprite(scale=0.1)
        self.sword_sprite.texture = self.sword_textures["down"]
        self.sword_list.append(self.sword_sprite)
        self.sword_swinging = False
        self.sword_swing_progress = 0.0
        self.sword_swing_speed = 5.0

        self.other_sword_sprites = {}
        self.other_sword_list = arcade.SpriteList()
        self.other_sword_swings = {}
        self.max_hp = 100
        self.speed_boost_timer = 0
        self.is_speed_boosted = False
        self.shield_active = False
        self.shield_timer = 0.0
        self.cooldowns = {"speed_boost": 0.0, "life_boost": 0.0, "shield": 0.0}
        self.COOLDOWN_MAX = {"speed_boost": 10.0, "life_boost": 15.0, "shield": 12.0}

        self.monster_gun_sprites = {}
        self.monster_gun_list = arcade.SpriteList()
        self.monster_sword_sprites = {}
        self.monster_sword_list = arcade.SpriteList()
        self.monster_sword_swings = {}
        self.monsters_list = arcade.SpriteList()
        self.monster_sprites = {}
        self.monsters_pos = {}

        self.dropped_items = {}
        self.dropped_item_list = arcade.SpriteList()
        self.dropped_item_sprites = {}
        self.chat = ""
        self.send_chat_msg = False
        self.guy_speed = 300
        self.directions = {"left": False, "right": False, "up": False, "down": False}

        self.auto_move = False
        self.auto_slide_dir = None
        self.auto_slide_timer = 0.0

        sheet1 = arcade.load_spritesheet("graphics/guysheet1.png")
        texture_list = sheet1.get_texture_grid(size=(128, 128), columns=4, count=16)
        fd = 0.1
        d_frames = [arcade.TextureKeyframe(texture_list[i], duration=int(fd * 1000)) for i in range(0, 4)]
        l_frames = [arcade.TextureKeyframe(texture_list[i], duration=int(fd * 1000)) for i in range(4, 8)]
        r_frames = [arcade.TextureKeyframe(texture_list[i], duration=int(fd * 1000)) for i in range(8, 12)]
        u_frames = [arcade.TextureKeyframe(texture_list[i], duration=int(fd * 1000)) for i in range(12, 16)]
        self.dAnimation = arcade.TextureAnimation(d_frames)
        self.lAnimation = arcade.TextureAnimation(l_frames)
        self.rAnimation = arcade.TextureAnimation(r_frames)
        self.uAnimation = arcade.TextureAnimation(u_frames)

        self.guy_sprite = arcade.TextureAnimationSprite(animation=self.dAnimation, scale=1)
        self.guy_sprite.position = self.guy_x, self.guy_y
        self.player_list.append(self.guy_sprite)

        self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=self.sprite_list_obstacles)
        self.camera = arcade.camera.Camera2D()
        self.ui_camera = arcade.camera.Camera2D()
        self.last_direction = "down"

        self.active_panel = None
        self.chat_panel_rect = {"left": 20, "bottom": 90, "width": 420, "height": 260}
        self.inventory_panel_rect = {"left": 470, "bottom": 90, "width": 360, "height": 260}
        self.players_panel_rect = {"left": 860, "bottom": 90, "width": 380, "height": 400}
        self.inspect_rect = {"left": 20, "bottom": 240, "width": 320, "height": 110}

        self.chat_input = ""
        self.typing_chat = False
        self.chat_lines = []

        self.selected_inventory_index = None
        self.selected_player_id = None
        self._players_row_rects = []
        self._world_player_hitboxes = []
        self._inventory_slot_rects = []
        self._ui_buttons = []
        self._prev_other_positions = {}
        self._other_moving_timer = {}

        self.my_pid = getattr(self.protocol, "player_id", None)
        self.my_username = getattr(self.protocol, "username", None)

        self.DARK_PINK = (180, 20, 100)
        self.PANEL_PINK = (255, 105, 180, 180)
        self.PINK_BG = (255, 160, 200, 180)

        self._text_cache = {
            "hp": arcade.Text("", 0, 0, self.DARK_PINK, 18),
            "chat_lines": [arcade.Text("", 0, 0, self.DARK_PINK, 12) for _ in range(8)],
            "chat_input": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "chat_name": [arcade.Text("", 0, 0, arcade.color.WHITE, 12) for _ in range(8)],
            "chat_msg": [arcade.Text("", 0, 0, self.DARK_PINK, 12) for _ in range(8)],
            "players_header": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "players_you": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "players_online": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "players_rows": [arcade.Text("", 0, 0, arcade.color.WHITE, 12) for _ in range(12)],
            "inv_footer": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "inspect_title": arcade.Text("Selected Player", 0, 0, arcade.color.WHITE, 14),
            "inspect_id": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "inspect_name": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "inspect_hp": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "server_fps": arcade.Text("", 0, 0, self.DARK_PINK, 18),
        }

        self._load_visible_chunks(max_per_call=999)

    def _get_chunk_key(self, world_x, world_y):
        TILE_SIZE = 16
        TILE_SCALE = 4
        tile_x = int(world_x // (TILE_SIZE * TILE_SCALE))
        tile_y = int(world_y // (TILE_SIZE * TILE_SCALE))
        chunk_x = int(tile_x // self.CHUNK_SIZE)
        chunk_y = int(tile_y // self.CHUNK_SIZE)
        return (chunk_x, chunk_y)

    def sync_dropped_item_sprites(self, new_items: dict):
        self.dropped_items = new_items
        for iid in list(self.dropped_item_sprites):
            if iid not in new_items:
                self.dropped_item_list.remove(self.dropped_item_sprites.pop(iid))
        for iid, (ix, iy, itype) in new_items.items():
            if iid not in self.dropped_item_sprites:
                tex = self.item_textures.get(itype)
                if tex:
                    sp = arcade.Sprite()
                    sp.texture = tex
                    sp.width = 60
                    sp.height = 60
                    sp.center_x = ix
                    sp.center_y = iy
                    self.dropped_item_list.append(sp)
                    self.dropped_item_sprites[iid] = sp

    def _load_visible_chunks(self, max_per_call=3):
        cx, cy = self._get_chunk_key(self.guy_x, self.guy_y)
        should_be_loaded = set()

        for dx in range(-2, 3):
            for dy in range(-2, 3):
                chunk_x = cx + dx
                chunk_y = cy + dy
                for layer_name in self.tmx_parser.layers.keys():
                    chunk_key = (chunk_x, chunk_y, layer_name)
                    should_be_loaded.add(chunk_key)

        loaded_count = 0
        physics_dirty = False
        for chunk_key in should_be_loaded:
            if chunk_key not in self.loaded_chunks:
                cx_k, cy_k, layer_name = chunk_key
                self._load_chunk(cx_k, cy_k, layer_name)
                self.loaded_chunks.add(chunk_key)
                loaded_count += 1
                if layer_name in ('obstacles', 'collitions'):
                    physics_dirty = True
                if loaded_count >= max_per_call:
                    break

        chunks_to_unload = self.loaded_chunks - should_be_loaded
        if chunks_to_unload:
            for chunk_key in chunks_to_unload:
                self._unload_chunk(chunk_key)
                self.loaded_chunks.discard(chunk_key)
            physics_dirty = True

        if physics_dirty:
            self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=self.sprite_list_obstacles)

    def _unload_chunk(self, chunk_key):
        if chunk_key not in self.chunk_sprites:
            return
        for sprite in self.chunk_sprites[chunk_key]:
            if sprite in self.sprite_list_ground:
                self.sprite_list_ground.remove(sprite)
            elif sprite in self.sprite_list_obstacles:
                self.sprite_list_obstacles.remove(sprite)
        del self.chunk_sprites[chunk_key]

    def _load_chunk(self, chunk_x, chunk_y, layer_name):
        chunk_key = (chunk_x, chunk_y, layer_name)
        sprites = self.tmx_parser.get_chunk(chunk_x, chunk_y, layer_name, self.CHUNK_SIZE)
        TILE_PIXEL_SIZE = 64
        self.chunk_sprites[chunk_key] = []

        for sprite_data in sprites:
            x = sprite_data['x'] + TILE_PIXEL_SIZE // 2
            y = sprite_data['y'] + TILE_PIXEL_SIZE // 2
            texture_path = sprite_data['texture']

            if layer_name in ('obstacles', 'collitions'):
                sprite = arcade.SpriteSolidColor(TILE_PIXEL_SIZE, TILE_PIXEL_SIZE,
                                                 (75, 0, 130) if (x // TILE_PIXEL_SIZE + y // TILE_PIXEL_SIZE) % 2 == 0 else (0, 0, 0))
                sprite.center_x = x
                sprite.center_y = y
                self.sprite_list_obstacles.append(sprite)
                self.chunk_sprites[chunk_key].append(sprite)
                continue

            if texture_path not in self.texture_cache:
                try:
                    self.texture_cache[texture_path] = arcade.load_texture(texture_path)
                except Exception:
                    continue

            sprite = arcade.Sprite(scale=4)
            sprite.texture = self.texture_cache[texture_path]
            sprite.center_x = x
            sprite.center_y = y
            self.sprite_list_ground.append(sprite)
            self.chunk_sprites[chunk_key].append(sprite)

        if layer_name in ('obstacles', 'collitions'):
            self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=self.sprite_list_obstacles)

    # ── BUGGY GameView methods ─────────────────────────────────────────────────

    def _buggy_add_item(self, item):
        # BUG: always inserts into slot 0, overwriting whatever is there
        inventory[0] = item
        self.protocol.send_inventory_action(1, 0, GameView.ITEM_IDS.get(item, 0))
        return 0

    def _buggy_remove_item(self, slot):
        # BUG: clears slot 0 regardless of which slot was requested
        inventory[0] = 0
        self.protocol.send_inventory_action(2, 0)
        return True

    def _buggy_will_collide(self, dx, dy):
        # BUG: never restores position — causes player sprite to teleport on collision check
        self.guy_sprite.center_x += dx
        self.guy_sprite.center_y += dy
        collided = len(arcade.check_for_collision_with_list(
            self.guy_sprite, self.sprite_list_obstacles
        )) > 0
        return collided

    def _buggy_get_direction(self):
        # BUG: left and right are swapped — controls feel mirrored
        if self.directions["right"]:
            return "left"
        if self.directions["left"]:
            return "right"
        if self.directions["up"]:
            return "up"
        if self.directions["down"]:
            return "down"
        return "none"

    def _buggy_shoot_bullet(self):
        # BUG: bullet speed is negative — bullet goes opposite direction
        bullet = arcade.Sprite("graphics/gun/bullet.png", scale=0.3)
        bullet.position = self.gun_sprite.position
        bullet.lifespan = 1.5
        bullet_speed = -10
        if self.last_direction == "up":
            bullet.change_y = bullet_speed
            bullet.angle = 90
        elif self.last_direction == "down":
            bullet.change_y = -bullet_speed
            bullet.angle = -90
        elif self.last_direction == "left":
            bullet.change_x = -bullet_speed
            bullet.angle = 180
        elif self.last_direction == "right":
            bullet.change_x = bullet_speed
            bullet.angle = 0
        self.bullet_list.append(bullet)
        self.protocol.send_bullet(self.gun_sprite.center_x, self.gun_sprite.center_y, self.last_direction)

    def _buggy_anim_from_dir(self, direction):
        # BUG: up and down animations are swapped
        if direction == "left":
            return self.lAnimation
        elif direction == "right":
            return self.rAnimation
        elif direction == "up":
            return self.dAnimation   # intentionally wrong
        else:
            return self.uAnimation   # intentionally wrong

    # ── Original GameView methods (with except-block wiring) ──────────────────

    def on_draw(self) -> None:
        self.camera.use()
        self.clear((255, 255, 255))

        if getattr(self.protocol, 'kicked', False):
            arcade.set_background_color((75, 0, 130))
            self.clear()
            arcade.draw_text("GAME OVER", self.guy_x, self.guy_y + 50,
                             arcade.color.RED, font_size=50, anchor_x="center", bold=True)
            arcade.draw_text("YOU WERE KICKED FOR CHEATING", self.guy_x, self.guy_y - 20,
                             arcade.color.WHITE, font_size=20, anchor_x="center")
            return

        if self.died:
            self.clear((75, 0, 0))
            self.ui_camera.use()
            cx = self.window.width / 2
            cy = self.window.height / 2
            arcade.draw_text("YOU DIED", cx, cy + 80,
                             arcade.color.RED, font_size=60, anchor_x="center", bold=True)
            bw, bh = 200, 50
            bx1, bx2 = cx - bw / 2, cx + bw / 2
            by1, by2 = cy - 20, cy + bh - 20
            arcade.draw_lrbt_rectangle_filled(bx1, bx2, by1, by2, (180, 20, 100))
            arcade.draw_lrbt_rectangle_outline(bx1, bx2, by1, by2, arcade.color.WHITE, 2)
            arcade.draw_text("RESPAWN", cx, by1 + 14, arcade.color.WHITE, 20, anchor_x="center")
            self._respawn_button = {"left": bx1, "right": bx2, "bottom": by1, "top": by2}
            return

        self.sprite_list_ground.draw()
        self.sprite_list_obstacles.draw()
        self.dropped_item_list.draw()

        self._world_player_hitboxes = []
        for key, (pid, x, y, direction, equipped) in self.other_players_positions.items():
            if pid == player_id:
                continue
            anim = self.anim_from_dir(direction)
            if pid not in self.other_sprites:
                sprite = arcade.TextureAnimationSprite(animation=anim, scale=1)
                self.other_sprites[pid] = {"sprite": sprite, "animation": anim}
                self.player_list.append(sprite)
            sprite_info = self.other_sprites[pid]
            if anim and sprite_info["sprite"].animation != anim:
                sprite_info["sprite"].animation = anim
            if sprite_info["sprite"].position != (x, y):
                sprite_info["sprite"].position = x, y
            screen_x = x - self.camera.position[0] + self.window.width / 2
            screen_y = y - self.camera.position[1] + self.window.height / 2
            self._world_player_hitboxes.append({
                "pid": pid,
                "left": screen_x - 64, "right": screen_x + 64,
                "bottom": screen_y - 64, "top": screen_y + 64,
            })

        self.monsters_list.draw()
        self.monster_gun_list.draw()
        self.monster_sword_list.draw()
        self.other_gun_list.draw()
        self.other_sword_list.draw()
        self.other_bullet_list.draw()
        self.bullet_list.draw()
        if self.gun_equipped:
            self.gun_list.draw()
        if self.shmulik_equipped:
            self.shmulik_list.draw()
        if self.sword_equipped:
            self.sword_list.draw()
        self.player_list.draw()

        if self.shield_active:
            arcade.draw_circle_outline(self.guy_x, self.guy_y, 75, arcade.color.CYAN, 3)
            arcade.draw_circle_filled(self.guy_x, self.guy_y, 75, (0, 255, 255, 60))

        self.ui_camera.use()
        self.draw_ui()

    def draw_ui(self):
        hp_t = self._text_cache["hp"]
        hp_t.text = f"HP: {self.guy_hp}"
        hp_t.x = 20
        hp_t.y = self.window.height - 40
        hp_t.draw()

        fps_t = self._text_cache["server_fps"]
        fps_t.text = f"Server FPS: {self.protocol.server_fps}"
        fps_t.x = 20
        fps_t.y = self.window.height - 65
        fps_t.color = self.DARK_PINK
        fps_t.draw()

        self.draw_bottom_buttons()
        nearby = any(
            math.hypot(self.guy_x - ix, self.guy_y - iy) <= PICKUP_RANGE
            for ix, iy, _ in self.dropped_items.values()
        )
        if nearby:
            arcade.draw_text("E: pick up", self.window.width / 2, self.window.height - 70,
                             arcade.color.YELLOW, 16, anchor_x="center")
        if self.active_panel == "chat":
            self._draw_chat_panel()
        elif self.active_panel == "inventory":
            self._draw_inventory_panel()
        elif self.active_panel == "players":
            self._draw_players_panel()
        self._draw_inspect_card()
        self._draw_skill_cooldowns_ui()

    def draw_bottom_buttons(self):
        bottom_y = 35
        start_x = self.window.width / 2 - 190
        buttons = [("Chat", "chat"), ("Inventory", "inventory"), ("Players", "players")]
        self._ui_buttons = []
        x = start_x
        for label, key in buttons:
            w, h = 120, 35
            left, right = x, x + w
            bottom, top = bottom_y, bottom_y + h
            arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, self.PINK_BG)
            border = self.DARK_PINK if self.active_panel == key else arcade.color.WHITE
            arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, border, 2)
            arcade.draw_text(label, left + 20, bottom + 10, self.DARK_PINK, 14)
            self._ui_buttons.append({"key": key, "left": left, "right": right, "bottom": bottom, "top": top})
            x += w + 20

    def _darker(self, color, factor=0.55):
        r, g, b = color[:3]
        return (int(r * factor), int(g * factor), int(b * factor))

    def _draw_skill_cooldowns_ui(self):
        w, h, gap = 170, 42, 10
        start_x = self.window.width - w - 20
        panels = [
            ("life_boost", "1 - life boost", (200, 0, 0)),
            ("speed_boost", "2 - speed boost", (120, 0, 180)),
            ("shield", "3 - shield", (0, 80, 200)),
        ]
        for i, (skill, label, color) in enumerate(panels):
            x1 = start_x
            y1 = 20 + i * (h + gap)
            x2 = x1 + w
            cd_left = float(self.cooldowns.get(skill, 0.0))
            ready = cd_left <= 0.0
            alpha = 220 if ready else 120
            arcade.draw_lrbt_rectangle_filled(x1, x2, y1, y1 + h, (*color, alpha))
            arcade.draw_lrbt_rectangle_outline(x1, x2, y1, y1 + h, arcade.color.WHITE, 2)
            arcade.draw_text(label, x1 + 10, y1 + 12, arcade.color.WHITE, 14)
            if not ready:
                arcade.draw_text(f"{cd_left:.1f}s", x2 - 10, y1 + 12, self._darker(color, 0.7), 14, anchor_x="right")

    def _draw_panel_box(self, rect: dict, title: str):
        left = rect["left"]
        bottom = rect["bottom"]
        right = left + rect["width"]
        top = bottom + rect["height"]
        arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, self.PANEL_PINK)
        arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, arcade.color.WHITE, 2)
        arcade.draw_text(title, left + 12, top - 28, arcade.color.WHITE, 14)

    def _draw_chat_panel(self):
        rect = self.chat_panel_rect
        self._draw_panel_box(rect, "Chat")
        lines = self.chat_lines[-8:]
        base_x = rect["left"] + 12
        y0 = rect["bottom"] + rect["height"] - 55
        for i in range(8):
            name_t = self._text_cache["chat_name"][i]
            msg_t = self._text_cache["chat_msg"][i]
            y = y0 - i * 18
            if i < len(lines):
                line = lines[i]
                if ": " in line:
                    name_part, msg_part = line.split(": ", 1)
                    name_text = f"{name_part}: "
                elif ":" in line:
                    name_part, msg_part = line.split(":", 1)
                    name_text = f"{name_part}: "
                    msg_part = msg_part.lstrip()
                else:
                    name_text = ""
                    msg_part = line
                name_t.text = name_text
                name_t.x = base_x
                name_t.y = y
                name_t.color = arcade.color.WHITE
                name_t.draw()
                msg_t.text = msg_part
                msg_t.x = base_x + name_t.content_width
                msg_t.y = y
                msg_t.color = self.DARK_PINK
                msg_t.draw()
            else:
                name_t.text = ""
                msg_t.text = ""
        inp = self._text_cache["chat_input"]
        inp.text = f"> {self.chat_input}" + ("|" if self.typing_chat else "")
        inp.x = rect["left"] + 12
        inp.y = rect["bottom"] + 12
        inp.color = self.DARK_PINK
        inp.draw()

    def _draw_inventory_panel(self):
        rect = self.inventory_panel_rect
        self._draw_panel_box(rect, "Inventory")
        slot_w, slot_h, padding = 60, 60, 10
        left = rect["left"] + 12
        top = rect["bottom"] + rect["height"] - 45
        self._inventory_slot_rects = []
        for i in range(5):
            sl = left + i * (slot_w + padding)
            sr = sl + slot_w
            sb = top - slot_h
            st = top
            arcade.draw_lrbt_rectangle_filled(sl, sr, sb, st, (*self.DARK_PINK, 180))
            outline = self.DARK_PINK if self.selected_inventory_index == i else arcade.color.WHITE
            arcade.draw_lrbt_rectangle_outline(sl, sr, sb, st, outline, 2)
            item = inventory.get(i)
            if item:
                tex = self.item_textures.get(item)
                if tex:
                    arcade.draw_texture_rect(tex, arcade.XYWH(sl + slot_w // 2, sb + slot_h // 2, slot_w - 8, slot_h - 8))
                else:
                    arcade.draw_text(str(item), sl + 6, sb + 22, self.DARK_PINK, 10)
            self._inventory_slot_rects.append({"idx": i, "left": sl, "right": sr, "bottom": sb, "top": st})
        arcade.draw_text("Click a slot to select", rect["left"] + 12, rect["bottom"] + 12, self.DARK_PINK, 12)

    def _draw_players_panel(self):
        rect = self.players_panel_rect
        left = rect["left"]
        bottom = rect["bottom"]
        top = bottom + rect["height"]
        self._draw_panel_box(rect, "Players")
        self._players_row_rects = []

        t = self._text_cache["players_header"]
        t.text = "Click a player to select"
        t.x = left + 12
        t.y = top - 55
        t.color = self.DARK_PINK
        t.draw()

        you_t = self._text_cache["players_you"]
        you_t.text = f"You: {self.my_username} (id {self.my_pid})" if self.my_username and self.my_pid is not None else ""
        you_t.x = left + 12
        you_t.y = top - 80
        you_t.color = self.DARK_PINK
        you_t.draw()

        players_list = [
            (pid, data[0] if len(data) > 0 else "unknown")
            for pid, data in self.other_players_positions.items()
            if self.my_pid is None or pid != self.my_pid
        ]
        players_list.sort(key=lambda t: str(t[0]))

        online_t = self._text_cache["players_online"]
        online_t.text = f"Online: {len(players_list) + (1 if self.my_pid is not None else 0)}"
        online_t.x = left + 12
        online_t.y = top - 100
        online_t.color = self.DARK_PINK
        online_t.draw()

        row_h = 22
        start_y = top - 125
        max_rows = int((rect["height"] - 150) / row_h)
        max_draw = min(max_rows, len(self._text_cache["players_rows"]))

        for i in range(max_draw):
            row_t = self._text_cache["players_rows"][i]
            if i < len(players_list):
                pid, username = players_list[i]
                row_top = start_y - i * row_h
                row_bottom = row_top - row_h
                if self.selected_player_id == pid:
                    arcade.draw_lrbt_rectangle_filled(
                        left + 10, left + rect["width"] - 10, row_bottom, row_top, (*self.DARK_PINK, 180))
                row_t.text = f"{username} (id {pid})"
                row_t.x = left + 14
                row_t.y = row_bottom + 4
                row_t.color = arcade.color.WHITE
                row_t.draw()
                self._players_row_rects.append({
                    "pid": pid,
                    "left": left + 10, "right": left + rect["width"] - 10,
                    "bottom": row_bottom, "top": row_top,
                })
            else:
                row_t.text = ""
                row_t.draw()

        if not players_list and len(self._text_cache["players_rows"]) > 0:
            r0 = self._text_cache["players_rows"][0]
            r0.text = "(No other players online)"
            r0.x = left + 14
            r0.y = top - 150
            r0.color = self.DARK_PINK
            r0.draw()

    def _draw_inspect_card(self):
        if self.selected_player_id is None:
            return
        r = self.inspect_rect
        left, bottom = r["left"], r["bottom"]
        right, top = left + r["width"], bottom + r["height"]
        arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, self.PINK_BG)
        arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, arcade.color.WHITE, 2)
        arcade.draw_text("Selected Player", left + 12, top - 28, arcade.color.WHITE, 14)
        arcade.draw_text(f"ID: {self.selected_player_id}", left + 12, top - 52, self.DARK_PINK, 12)
        hp = None
        pid = self.selected_player_id
        if pid in self.other_players_positions:
            data = self.other_players_positions[pid]
            if len(data) >= 6:
                hp = data[5]
        arcade.draw_text("Name: (unknown)", left + 12, top - 72, self.DARK_PINK, 12)
        arcade.draw_text(f"HP: {hp}" if hp is not None else "HP: (unknown)", left + 12, top - 92, self.DARK_PINK, 12)

    def on_mouse_press(self, x, y, button, modifiers):
        if self.died and self._respawn_button:
            b = self._respawn_button
            if b["left"] <= x <= b["right"] and b["bottom"] <= y <= b["top"]:
                self.died = False
                self.protocol.died = False
                self.guy_hp = 100
                self.guy_x = 1700
                self.guy_y = 2100
                self.guy_sprite.position = (self.guy_x, self.guy_y)
                self.protocol.send_respawn()
                return

        if self.died:
            return

        for b in self._ui_buttons:
            if b["left"] <= x <= b["right"] and b["bottom"] <= y <= b["top"]:
                key = b["key"]
                if self.active_panel == key:
                    self.active_panel = None
                    if key == "chat":
                        self.typing_chat = False
                    if key == "players":
                        self.selected_player_id = None
                else:
                    self.active_panel = key
                    self.typing_chat = key == "chat"
                    if key != "players":
                        self.selected_player_id = None
                return
        if self.active_panel == "inventory":
            for s in self._inventory_slot_rects:
                if s["left"] <= x <= s["right"] and s["bottom"] <= y <= s["top"]:
                    self.selected_inventory_index = s["idx"]
                    return
        if self.active_panel == "players":
            for r in self._players_row_rects:
                if r["left"] <= x <= r["right"] and r["bottom"] <= y <= r["top"]:
                    pid = r["pid"]
                    self.selected_player_id = None if self.selected_player_id == pid else pid
                    return
        for hb in self._world_player_hitboxes:
            if hb["left"] <= x <= hb["right"] and hb["bottom"] <= y <= hb["top"]:
                pid = hb["pid"]
                self.selected_player_id = None if self.selected_player_id == pid else pid
                return

    def on_text(self, text: str):
        if self.died:
            return
        if not self.typing_chat:
            return
        if text in ("\r", "\n"):
            return
        if len(self.chat_input) < 120:
            self.chat_input += text

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        if self.died:
            return

        if self.typing_chat:
            if symbol == arcade.key.ESCAPE:
                self.typing_chat = False
                self.active_panel = None
                return
            if symbol == arcade.key.BACKSPACE:
                self.chat_input = self.chat_input[:-1]
                return
            if symbol == arcade.key.ENTER:
                msg = self.chat_input.strip()
                if msg:
                    self.chat = msg
                    self.send_chat_msg = True
                self.chat_input = ""
                return
        else:
            if symbol in (arcade.key.LEFT, arcade.key.A):
                self.directions["left"] = True
            if symbol in (arcade.key.RIGHT, arcade.key.D):
                self.directions["right"] = True
            if symbol in (arcade.key.UP, arcade.key.W):
                self.directions["up"] = True
            if symbol in (arcade.key.DOWN, arcade.key.S):
                self.directions["down"] = True
            if symbol == arcade.key.X:
                if not self.auto_move:
                    self.auto_move = True
                else:
                    self.auto_move = False
                    self.directions = {"left": False, "right": False, "up": False, "down": False}

            if symbol == arcade.key.C:
                if self.active_panel == "chat":
                    self.active_panel = None
                    self.typing_chat = False
                else:
                    self.active_panel = "chat"
                    self.typing_chat = True
                return

        if symbol == arcade.key.KEY_1:
            if self.cooldowns["life_boost"] <= 0:
                self.guy_hp = min(self.max_hp, self.guy_hp + 20)
                self.cooldowns["life_boost"] = self.COOLDOWN_MAX["life_boost"]
                self.protocol.send_skill("life_boost")
        if symbol == arcade.key.KEY_2:
            if not self.is_speed_boosted and self.cooldowns["speed_boost"] <= 0:
                self.protocol.send_skill("speed_boost")
                self.cooldowns["speed_boost"] = self.COOLDOWN_MAX["speed_boost"]
                self.is_speed_boosted = True
                self.speed_boost_timer = 4.0

                def apply_boost():
                    self.guy_speed = 720

                threading.Timer(0.08, apply_boost).start()
        if symbol == arcade.key.KEY_3:
            if not self.shield_active and self.cooldowns["shield"] <= 0:
                self.shield_active = True
                self.shield_timer = 7.0
                self.cooldowns["shield"] = self.COOLDOWN_MAX["shield"]
                self.protocol.send_skill("shield")

        if symbol == arcade.key.T:
            self.gun_equipped = not self.gun_equipped
            if self.gun_equipped:
                self.sword_equipped = False
                self.shmulik_equipped = False
            self.protocol.send_coordinates(self.guy_sprite.center_x, self.guy_sprite.center_y, self.last_direction,
                                           "gun" if self.gun_equipped else False)
        if symbol == arcade.key.Y:
            self.sword_equipped = not self.sword_equipped
            if self.sword_equipped:
                self.gun_equipped = False
                self.shmulik_equipped = False
            self.protocol.send_coordinates(self.guy_sprite.center_x, self.guy_sprite.center_y, self.last_direction,
                                           "sword" if self.sword_equipped else False)
        if symbol == arcade.key.U:
            self.shmulik_equipped = not self.shmulik_equipped
            if self.shmulik_equipped:
                self.gun_equipped = False
                self.sword_equipped = False
            self.protocol.send_coordinates(self.guy_sprite.center_x, self.guy_sprite.center_y, self.last_direction,
                                           "shmulik" if self.shmulik_equipped else False)
        if symbol == arcade.key.Q:
            if self.selected_inventory_index is not None:
                item = inventory.get(self.selected_inventory_index, 0)
                if item != 0:
                    inventory[self.selected_inventory_index] = 0
                    self.protocol.send_drop(self.selected_inventory_index)
                    self.selected_inventory_index = None

        if symbol == arcade.key.E:
            nearest_id = None
            nearest_dist = float('inf')
            for iid, (ix, iy, itype) in self.dropped_items.items():
                dist = math.hypot(self.guy_x - ix, self.guy_y - iy)
                if dist <= PICKUP_RANGE and dist < nearest_dist:
                    nearest_dist = dist
                    nearest_id = iid
            if nearest_id is not None:
                self.protocol.send_pickup(nearest_id)

        if symbol == arcade.key.SPACE and self.gun_equipped:
            self.shoot_bullet()
            if False:
                self._buggy_shoot_bullet()
        if symbol == arcade.key.SPACE and self.shmulik_equipped:
            self.shoot_shmulik_bullet()
            play_gun_sound()
        if symbol == arcade.key.SPACE and self.sword_equipped and not self.sword_swinging:
            self.sword_swinging = True
            self.sword_swing_progress = 0.0
            self.protocol.send_sword_swing(self.last_direction)

    def on_key_release(self, symbol: int, modifiers: int) -> None:
        if self.typing_chat:
            return
        if symbol in (arcade.key.LEFT, arcade.key.A):
            self.directions["left"] = False
        if symbol in (arcade.key.RIGHT, arcade.key.D):
            self.directions["right"] = False
        if symbol in (arcade.key.UP, arcade.key.W):
            self.directions["up"] = False
        if symbol in (arcade.key.DOWN, arcade.key.S):
            self.directions["down"] = False

    def anim_from_dir(self, direction):
        if direction == "left":
            return self.lAnimation
        elif direction == "right":
            return self.rAnimation
        elif direction == "up":
            return self.uAnimation
        else:
            if False:
                return self._buggy_anim_from_dir(direction)
            return self.dAnimation

    def get_direction(self):
        if self.directions["left"]:
            return "left"
        if self.directions["right"]:
            return "right"
        if self.directions["up"]:
            return "up"
        if self.directions["down"]:
            return "down"
        if False:
            return self._buggy_get_direction()
        return "none"

    def shoot_bullet(self):
        bullet = arcade.Sprite("graphics/gun/bullet.png", scale=0.3)
        bullet.position = self.gun_sprite.position
        bullet.lifespan = 1.5
        bullet_speed = 10
        if self.last_direction == "up":
            bullet.change_y = bullet_speed
            bullet.angle = 90
        elif self.last_direction == "down":
            bullet.change_y = -bullet_speed
            bullet.angle = -90
        elif self.last_direction == "left":
            bullet.change_x = -bullet_speed
            bullet.angle = 180
        elif self.last_direction == "right":
            bullet.change_x = bullet_speed
            bullet.angle = 0
        self.bullet_list.append(bullet)
        self.protocol.send_bullet(self.gun_sprite.center_x, self.gun_sprite.center_y, self.last_direction)

    def shoot_shmulik_bullet(self):
        bullet = arcade.Sprite("graphics/gun/shmulikBULLET.png", scale=0.15)
        bullet.position = self.shmulik_sprite.position
        bullet.lifespan = 1.5
        bullet_speed = 10
        if self.last_direction == "up":
            bullet.change_y = bullet_speed
            bullet.angle = 90
        elif self.last_direction == "down":
            bullet.change_y = -bullet_speed
            bullet.angle = -90
        elif self.last_direction == "left":
            bullet.change_x = -bullet_speed
            bullet.angle = 180
        elif self.last_direction == "right":
            bullet.change_x = bullet_speed
            bullet.angle = 0
        self.bullet_list.append(bullet)
        self.protocol.send_bullet(self.shmulik_sprite.center_x, self.shmulik_sprite.center_y, self.last_direction)

    def _sync_other_guns(self, players_positions):
        gun_offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
        current_pids = {pid for _, (pid, x, y, d, equipped) in players_positions.items()}
        for pid in list(self.other_gun_sprites.keys()):
            if pid not in current_pids:
                self.other_gun_list.remove(self.other_gun_sprites.pop(pid))
        for key, (pid, x, y, direction, equipped) in players_positions.items():
            if pid == player_id:
                continue
            if equipped not in ("gun", "shmulik"):
                if pid in self.other_gun_sprites:
                    self.other_gun_list.remove(self.other_gun_sprites.pop(pid))
                continue
            if pid not in self.other_gun_sprites:
                scale = 0.15 if equipped == "shmulik" else 0.3
                gun = arcade.Sprite(scale=scale)
                gun.texture = self.gun_textures["down"]
                if equipped == "shmulik":
                    gun.width = 60
                    gun.height = 60
                self.other_gun_sprites[pid] = gun
                self.other_gun_list.append(gun)
            gun = self.other_gun_sprites[pid]
            textures = self.shmulik_textures if equipped == "shmulik" else self.gun_textures
            gun.texture = textures[direction]
            if equipped == "shmulik":
                gun.width = 60
                gun.height = 60
            else:
                gun.scale = 0.3
            ox, oy = gun_offsets.get(direction, (0, 0))
            gun.position = (x + ox, y + oy)

    def _sync_other_swords(self, players_positions, sword_swings, delta_time=0.0):
        current_pids = {pid for _, (pid, x, y, d, equipped) in players_positions.items()}
        for pid in list(self.other_sword_sprites.keys()):
            if pid not in current_pids:
                self.other_sword_list.remove(self.other_sword_sprites.pop(pid))
                self.other_sword_swings.pop(pid, None)
        for pid, swing_dir in sword_swings.items():
            if pid >= 0 and pid not in self.other_sword_swings:
                self.other_sword_swings[pid] = [0.0, swing_dir]
        for key, (pid, x, y, direction, equipped) in players_positions.items():
            if pid == player_id:
                continue
            if equipped != "sword":
                if pid in self.other_sword_sprites:
                    self.other_sword_list.remove(self.other_sword_sprites.pop(pid))
                self.other_sword_swings.pop(pid, None)
                continue
            if pid not in self.other_sword_sprites:
                sword = arcade.Sprite(scale=0.1)
                sword.texture = self.sword_textures["down"]
                self.other_sword_sprites[pid] = sword
                self.other_sword_list.append(sword)
            sword = self.other_sword_sprites[pid]
            if pid in self.other_sword_swings:
                self.other_sword_swings[pid][0] += self.sword_swing_speed * delta_time
                if self.other_sword_swings[pid][0] >= 1.0:
                    del self.other_sword_swings[pid]
            is_swinging = pid in self.other_sword_swings
            swing_progress = self.other_sword_swings[pid][0] if is_swinging else 0.0
            swing_dir = self.other_sword_swings[pid][1] if is_swinging else direction
            self._position_sword_sprite(sword, x, y, swing_dir, swing_progress)

    def _sync_bullets(self, server_bullets):
        current_ids = set(server_bullets.keys())
        for bid in set(self.other_bullet_sprites) - current_ids:
            self.other_bullet_list.remove(self.other_bullet_sprites.pop(bid))
        for bid, (pid, x, y, direction, btype) in server_bullets.items():
            if pid == player_id:
                continue
            if bid not in self.other_bullet_sprites:
                tex_path = "graphics/gun/shmulikBULLET.png" if btype == 1 else "graphics/gun/bullet.png"
                scale = 0.15 if btype == 1 else 0.3
                sprite = arcade.Sprite(tex_path, scale=scale)
                sprite.angle = {1: 90, 2: 180, 3: -90}.get(direction, 0)
                self.other_bullet_sprites[bid] = sprite
                self.other_bullet_list.append(sprite)
            self.other_bullet_sprites[bid].position = (x, y)

    def _sync_monster_weapons(self, delta_time=0.0):
        gun_offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
        sword_swings = self.protocol.get_sword_swings()
        for id_, swing_dir in sword_swings.items():
            if id_ < 0 and id_ not in self.monster_sword_swings:
                self.monster_sword_swings[id_] = [0.0, swing_dir]
        for mid, (x, y, direction, mtype) in self.monsters_pos.items():
            if mtype == 2:
                if mid not in self.monster_gun_sprites:
                    gun = arcade.Sprite(scale=0.3)
                    gun.texture = self.gun_textures["down"]
                    self.monster_gun_sprites[mid] = gun
                    self.monster_gun_list.append(gun)
                gun = self.monster_gun_sprites[mid]
                gun.texture = self.gun_textures[direction]
                ox, oy = gun_offsets[direction]
                gun.position = (x + ox, y + oy)
            else:
                if mid not in self.monster_sword_sprites:
                    sword = arcade.Sprite(scale=0.1)
                    sword.texture = self.sword_textures["down"]
                    self.monster_sword_sprites[mid] = sword
                    self.monster_sword_list.append(sword)
                sword = self.monster_sword_sprites[mid]
                if mid in self.monster_sword_swings:
                    self.monster_sword_swings[mid][0] += self.sword_swing_speed * delta_time
                    if self.monster_sword_swings[mid][0] >= 1.0:
                        del self.monster_sword_swings[mid]
                is_swinging = mid in self.monster_sword_swings
                swing_progress = self.monster_sword_swings[mid][0] if is_swinging else 0.0
                swing_dir = self.monster_sword_swings[mid][1] if is_swinging else direction
                self._position_sword_sprite(sword, x, y, swing_dir, swing_progress)

    def _position_sword_sprite(self, sword, x, y, swing_dir, swing_progress):
        if swing_dir in ("left", "right"):
            sword.texture = self.sword_textures["up"]
            swing_sign = {"right": +1, "left": -1}[swing_dir]
            swing_deg = swing_sign * swing_progress * 90
            hx = x + (-20 if swing_dir == "left" else 20)
            hy = y - 10
            rad = math.radians(swing_deg)
            sword.position = (hx + -math.sin(rad) * 9, hy + math.cos(rad) * 9)
            sword.angle = swing_deg
        else:
            render_dir = swing_dir if swing_dir in ("up", "down") else "down"
            sword.texture = self.sword_textures[render_dir]
            swing_deg = -swing_progress * 90
            blade_dir = {"up": (0, 1), "down": (0, -1)}[render_dir]
            hx, hy = (x + 30, y + 10) if render_dir == "up" else (x - 25, y - 60)
            rad = math.radians(swing_deg)
            cos_a, sin_a = math.cos(rad), math.sin(rad)
            bdx, bdy = blade_dir
            sword.position = (
                hx + (bdx * cos_a - bdy * sin_a) * 9,
                hy + (bdx * sin_a + bdy * cos_a) * 9,
            )
            sword.angle = swing_deg

    def on_update(self, delta_time: float) -> None:
        if self.protocol.pending_hp is not None:
            self.guy_hp = self.protocol.pending_hp
            self.protocol.pending_hp = None

        if self.protocol.died and not self.died:
            self.died = True
            self.guy_hp = 0
            self.directions = {"left": False, "right": False, "up": False, "down": False}

        if self.died:
            return

        if self.my_pid is None:
            self.my_pid = getattr(self.protocol, "player_id", None)
            self.my_username = getattr(self.protocol, "username", None)

        self.monsters_pos = self.protocol.get_monsters()
        current_ids = set(self.monsters_pos.keys())
        existing_ids = set(self.monster_sprites.keys())
        for mid in (existing_ids - current_ids):
            self.monster_sprites.pop(mid).remove_from_sprite_lists()
            if mid in self.monster_gun_sprites:
                self.monster_gun_sprites.pop(mid).remove_from_sprite_lists()
            if mid in self.monster_sword_sprites:
                self.monster_sword_sprites.pop(mid).remove_from_sprite_lists()
            self.monster_sword_swings.pop(mid, None)
        for mid, (x, y, direction, mtype) in self.monsters_pos.items():
            if mid not in self.monster_sprites:
                sprite = arcade.TextureAnimationSprite(animation=self.anim_from_dir(direction), scale=1)
                sprite.position = x, y
                self.monster_sprites[mid] = sprite
                self.monsters_list.append(sprite)
            else:
                sprite = self.monster_sprites[mid]
                anim = self.anim_from_dir(direction)
                if sprite.animation != anim:
                    sprite.animation = anim
                sprite.position = x, y
        self.monsters_list.update_animation(delta_time)
        self._sync_monster_weapons(delta_time)

        if not self.auto_move:
            self.guy_sprite.change_x = (self.directions['right'] - self.directions[
                'left']) * self.guy_speed * delta_time
            self.guy_sprite.change_y = (self.directions['up'] - self.directions['down']) * self.guy_speed * delta_time
        else:
            (dx, dy) = self.handle_automove()
            self.guy_sprite.change_x = dx * self.guy_speed * delta_time
            self.guy_sprite.change_y = dy * self.guy_speed * delta_time

        self.collision_ig.update()
        self.guy_x, self.guy_y = self.guy_sprite.position
        if not hasattr(self, "_last_chunk_x") or math.hypot(self.guy_x - self._last_chunk_x,
                                                            self.guy_y - self._last_chunk_y) > 64:
            self._load_visible_chunks()
            self._last_chunk_x = self.guy_x
            self._last_chunk_y = self.guy_y
        self.guy_sprite.update_animation(delta_time)

        MOVING_GRACE = 0.12
        for key, (pid, x, y, direction, equipped) in self.other_players_positions.items():
            if pid == player_id:
                continue
            if pid not in self.other_sprites:
                continue
            prev = self._prev_other_positions.get(pid)
            if prev != (x, y):
                self._other_moving_timer[pid] = MOVING_GRACE
            self._prev_other_positions[pid] = (x, y)
            timer = self._other_moving_timer.get(pid, 0.0)
            is_moving = timer > 0.0
            if is_moving:
                self._other_moving_timer[pid] = max(0.0, timer - delta_time)
            sprite = self.other_sprites[pid]["sprite"]
            anim = self.anim_from_dir(direction)
            if sprite.animation != anim:
                sprite.animation = anim
            if is_moving:
                sprite.update_animation(delta_time)
            else:
                sprite.texture = anim.keyframes[0].texture

        gone = set(self._prev_other_positions) - {pid for _, (pid, *_) in self.other_players_positions.items()}
        for pid in gone:
            self._prev_other_positions.pop(pid, None)
            self._other_moving_timer.pop(pid, None)
            if pid in self.other_sprites:
                sprite = self.other_sprites.pop(pid)["sprite"]
                if sprite in self.player_list:
                    self.player_list.remove(sprite)

        moving = any(self.directions.values())
        if moving:
            for d, anim in (("left", self.lAnimation), ("right", self.rAnimation),
                            ("up", self.uAnimation), ("down", self.dAnimation)):
                if self.directions[d]:
                    self.last_direction = d
                    if self.guy_sprite.animation != anim:
                        self.guy_sprite.animation = anim
                    break
        else:
            self.guy_sprite.current_frame = 0
            self.guy_sprite.animation = self.anim_from_dir(self.last_direction)

        self.bullet_list.update()
        for bullet in list(self.bullet_list):
            bullet.lifespan -= delta_time
            if bullet.lifespan <= 0:
                bullet.remove_from_sprite_lists()

        if self.gun_equipped:
            self.gun_sprite.texture = self.gun_textures[self.last_direction]
            offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
            ox, oy = offsets[self.last_direction]
            self.gun_sprite.position = (self.guy_x + ox, self.guy_y + oy)

        if self.shmulik_equipped:
            self.shmulik_sprite.texture = self.shmulik_textures[self.last_direction]
            self.shmulik_sprite.width = 60
            self.shmulik_sprite.height = 60
            offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
            ox, oy = offsets[self.last_direction]
            self.shmulik_sprite.position = (self.guy_x + ox, self.guy_y + oy)

        if self.sword_equipped:
            if self.sword_swinging:
                self.sword_swing_progress += self.sword_swing_speed * delta_time
                if self.sword_swing_progress >= 1.0:
                    self.sword_swing_progress = 1.0
                    self.sword_swinging = False
            else:
                self.sword_swing_progress = 0.0
            self._position_sword_sprite(self.sword_sprite, self.guy_x, self.guy_y, self.last_direction,
                                        self.sword_swing_progress)

        if self.shield_active:
            self.shield_timer -= delta_time
            if self.shield_timer <= 0:
                self.shield_active = False

        if self.speed_boost_timer > 0:
            self.speed_boost_timer -= delta_time
            if self.speed_boost_timer <= 0:
                self.guy_speed = 300
                self.is_speed_boosted = False

        if self.auto_slide_timer > 0:
            self.auto_slide_timer -= delta_time
        else:
            self.auto_slide_dir = None

        for skill in self.cooldowns:
            if self.cooldowns[skill] > 0:
                self.cooldowns[skill] = max(0.0, self.cooldowns[skill] - delta_time)

        self._sync_bullets(self.protocol.get_bullets())
        self._sync_other_guns(self.other_players_positions)
        self._sync_other_swords(self.other_players_positions, self.protocol.get_sword_swings(), delta_time)
        self.camera.position = self.guy_x, self.guy_y

    def add_item(self, item):
        for i in range(5):
            if inventory[i] == 0:
                inventory[i] = item
                self.protocol.send_inventory_action(1, i, GameView.ITEM_IDS[item])
                return i
        if False:
            return self._buggy_add_item(item)
        return False

    def remove_item(self, slot):
        if 0 <= slot < 5 and inventory[slot] != 0:
            inventory[slot] = 0
            self.protocol.send_inventory_action(2, slot)
            return True
        if False:
            return self._buggy_remove_item(slot)
        return False

    def replace_item(self, slot1, slot2):
        if 0 <= slot1 < 5 and 0 <= slot2 < 5:
            inventory[slot1], inventory[slot2] = inventory[slot2], inventory[slot1]
            self.protocol.send_inventory_action(action=3, slot1=slot1, slot2_or_item=slot2)
            return True
        return False

    def will_collide(self, dx, dy):
        old_pos = self.guy_sprite.position
        self.guy_sprite.center_x += dx
        self.guy_sprite.center_y += dy
        collided = len(arcade.check_for_collision_with_list(
            self.guy_sprite, self.sprite_list_obstacles
        )) > 0
        self.guy_sprite.position = old_pos
        if False:
            return self._buggy_will_collide(dx, dy)
        return collided

    def handle_automove(self):
        self.directions = {"left": False, "right": False, "up": False, "down": False}

        max_mon_dist = 450
        stuck_step = self.guy_speed * 1.5

        total_dx = 0.0
        total_dy = 0.0
        threat_found = False

        for mid, (mx, my, mondir, mtype) in self.monsters_pos.items():
            dx = self.guy_x - mx
            dy = self.guy_y - my
            dist = math.hypot(dx, dy)

            if dist == 0:
                continue

            if dist <= max_mon_dist:
                threat_found = True
                weight = 1 / (dist * dist)
                total_dx += (dx / dist) * weight
                total_dy += (dy / dist) * weight

        if not threat_found:
            return 0, 0

        length = math.hypot(total_dx, total_dy)
        if length == 0:
            return 0, 0

        dx = total_dx / length
        dy = total_dy / length

        step_x = dx * self.guy_speed
        step_y = dy * self.guy_speed

        if not self.will_collide(step_x, step_y):
            if abs(dx) >= abs(dy):
                self.directions["right" if dx > 0 else "left"] = True
            else:
                self.directions["up" if dy > 0 else "down"] = True
            return dx, dy

        if abs(dx) >= abs(dy):
            if dx > 0 and not self.will_collide(stuck_step, 0):
                self.directions["right"] = True
                return 1, 0
            if dx < 0 and not self.will_collide(-stuck_step, 0):
                self.directions["left"] = True
                return -1, 0
            if dy > 0 and not self.will_collide(0, stuck_step):
                self.directions["up"] = True
                return 0, 1
            if dy < 0 and not self.will_collide(0, -stuck_step):
                self.directions["down"] = True
                return 0, -1
        else:
            if dy > 0 and not self.will_collide(0, stuck_step):
                self.directions["up"] = True
                return 0, 1
            if dy < 0 and not self.will_collide(0, -stuck_step):
                self.directions["down"] = True
                return 0, -1
            if dx > 0 and not self.will_collide(stuck_step, 0):
                self.directions["right"] = True
                return 1, 0
            if dx < 0 and not self.will_collide(-stuck_step, 0):
                self.directions["left"] = True
                return -1, 0

        return 0, 0


async def main():
    config = QuicConfiguration(is_client=True)
    config.verify_mode = False
    config.idle_timeout = 3600.0

    global root
    root = tk.Tk()
    root.protocol("WM_DELETE_WINDOW", on_close)
    root.geometry("800x600")
    root.resizable(False, False)
    ip_screen()

    try:
        while root.winfo_exists():
            root.update_idletasks()
            root.update()
            await asyncio.sleep(0.016)
    except tk.TclError:
        pass

    connection_manager = connect(server_ip, 9999, configuration=config, create_protocol=GameClient)
    async with connection_manager as protocol:
        protocol.connection_manager = connection_manager

        root = tk.Tk()
        root.protocol("WM_DELETE_WINDOW", on_close)
        root.geometry("800x600")
        root.resizable(False, False)
        log_in_screen(protocol)

        try:
            while root.winfo_exists():
                root.update_idletasks()
                root.update()
                await asyncio.sleep(0.016)
        except tk.TclError:
            pass

        window = arcade.Window(title="הפועל זונה", fullscreen=False, vsync=False)
        window.set_vsync(False)
        game_view = GameView(protocol)
        protocol.game_view = game_view
        window.show_view(game_view)

        last_time = time.perf_counter()
        net_timer = 0.0
        while not window.has_exit:
            now = time.perf_counter()
            dt = now - last_time
            last_time = now

            window.dispatch_events()
            game_view.on_update(dt)

            current_protocol = game_view.protocol
            game_view.other_players_positions = current_protocol.get_players()
            game_view.sync_dropped_item_sprites(current_protocol.get_dropped_items())

            if current_protocol.inbox_chat:
                game_view.chat_lines.extend(current_protocol.inbox_chat)
                current_protocol.inbox_chat.clear()

            window.switch_to()
            window.clear()
            game_view.on_draw()
            window.flip()

            net_timer += dt
            moving = any(game_view.directions.values())
            if net_timer >= 0.05 and moving and not game_view.died:
                direction = game_view.get_direction()
                equipped = "gun" if game_view.gun_equipped else ("sword" if game_view.sword_equipped else ("shmulik" if game_view.shmulik_equipped else False))
                current_protocol.send_coordinates(
                    game_view.guy_sprite.center_x,
                    game_view.guy_sprite.center_y,
                    direction,
                    equipped
                )
                net_timer = 0.0

            if game_view.send_chat_msg:
                current_protocol.send_chat(game_view.chat)
                game_view.send_chat_msg = False

            elapsed = time.perf_counter() - now
            remaining = 1 / 60 - elapsed
            if sys.platform == "win32":
                await asyncio.sleep(max(remaining, 0))
            else:
                await asyncio.sleep(max(remaining, 0))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass