# Fix macOS crash when switching windows (NSPersistentUIRequiresSecureCoding / SIGTRAP)
# Must be set before any GUI (tkinter/arcade) is initialized
import os
try:
    os.environ["NSDocumentRevisionsDebugMode"] = "NO"
    os.environ["PYTHONAPPKIT_DISABLE_STATE_RESTORATION"] = "YES"
    os.environ["ApplePersistenceIgnoreState"] = "YES"
    os.environ["NSQuitAlwaysKeepsWindows"] = "NO"
    os.putenv("NSDocumentRevisionsDebugMode", "NO")
    os.putenv("PYTHONAPPKIT_DISABLE_STATE_RESTORATION", "YES")
    os.putenv("ApplePersistenceIgnoreState", "YES")
    os.putenv("NSQuitAlwaysKeepsWindows", "NO")
except Exception:
    pass

import arcade
import asyncio
import signal

# Suppress SIGTRAP from macOS AppKit state restoration (harmless on non-macOS)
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

TITLE_FONT = ("Arial", 24, "bold")
player_id: int

inventory = {
    0: 0,
    1: 0,
    2: 0,
    3: 0,
    4: 0,
}


def print_inventory():
    print("inventory is:")
    for i in range(5):
        if inventory[i] is not None:
            print(f"in slot number {i} there is {inventory[i]}")
        else:
            print(f"slot number {i} is empty")


def play_gun_sound():
    gun_sound = arcade.load_sound("sounds/voice.wav")
    arcade.play_sound(gun_sound, volume=1.0)


def on_close():
    pass


def clear_window(window):
    for widget in window.winfo_children():
        widget.destroy()


def to_game_pressed():
    root.quit()
    root.destroy()


def log_in_submit(self):
    username = username_box.get()
    password = password_box.get()
    self.send_login(username, password)


def sign_up_submit(self):
    result = tk.Label(root)
    result.grid(row=7, column=2, columnspan=5)
    username = username_box.get()
    password = password_box.get()
    confirm_password = confirm_password_box.get()
    self.send_signup(username, password, confirm_password)


def sign_up_screen(self):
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
    submit_button = tk.Button(root, text="submit", command=lambda: sign_up_submit(self))
    submit_button.grid(row=8, column=2, padx=15, pady=15)
    log_in_button = tk.Button(root, text="to log in", command=lambda: log_in_screen(self))
    log_in_button.grid(row=9, column=2, padx=30, pady=15)


def log_in_screen(self):
    clear_window(root)
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)
    global username_box, password_box
    tk.Label(root, text="LOG IN", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="no account yet?").grid(row=7, column=1, padx=15, pady=15)
    sign_up_button = tk.Button(root, text="SIGN UP", command=lambda: sign_up_screen(self))
    sign_up_button.grid(row=7, column=2, columnspan=2, padx=30, pady=15)
    username_box = tk.Entry(root)
    username_box.grid(row=2, column=2)
    password_box = tk.Entry(root)
    password_box.grid(row=4, column=2)
    submit_button = tk.Button(root, text="submit", command=lambda: log_in_submit(self))
    submit_button.grid(row=6, column=2, padx=15, pady=15)


# ===========================================================================
# Network protocol
# ===========================================================================

class GameClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.players_positions = {}
        self.players = []
        self.chat_all = None
        self.server_bullets = {}
        self.server_sword_swings = {}   # pid -> direction string
        self.monsters_pos = {}
        self.kicked = False

        # Extra state used by UI panels
        self.username = None
        self.player_id = None
        self.inbox_chat = []            # pending chat lines for the UI

    # ------------------------------------------------------------------
    # Incoming packets
    # ------------------------------------------------------------------
    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            data = event.data

            if isinstance(event, StreamDataReceived):
                data = event.data

                if data == b"kicked_for_cheating":
                    self.kicked = True  # נסמן שהועפנו
                    return

            # --- BINARY STATE PACKET (0x01) — server broadcast ---
            if data[0:1] == b"\x01":
                self._parse_state_packet(data)
                return

            # All other messages are text-based
            raw = data.decode()
            msg = raw.split(" ")

            # --- LOGIN ---
            if msg[0] == "login":
                got_in = msg[1]
                if got_in == "True":
                    clear_window(root)
                    root.grid_columnconfigure(0, weight=1)
                    root.grid_columnconfigure(1, weight=1)
                    root.grid_columnconfigure(2, weight=1)
                    tk.Label(root).grid(row=1, column=1, pady=15)
                    tk.Label(root, text="LOGGED IN SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(
                        row=0, column=1, pady=10
                    )
                    to_game = tk.Button(root, text="to game", command=to_game_pressed, padx=20, pady=20)
                    to_game.grid(row=2, column=1)
                    global player_id
                    player_id = int(msg[2])
                    self.player_id = int(msg[2])
                else:
                    tk.Label(root, text="username or password incorrect", fg="red").grid(
                        row=5, column=2, columnspan=2
                    )
                return

            # --- SIGNUP ---
            elif msg[0] == "signup":
                confirmed = msg[1]
                if confirmed == "True":
                    clear_window(root)
                    root.grid_columnconfigure(0, weight=1)
                    root.grid_columnconfigure(1, weight=1)
                    root.grid_columnconfigure(2, weight=1)
                    tk.Label(root).grid(row=1, column=1, pady=15)
                    tk.Label(root, text="SIGNED UP SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(
                        row=0, column=1, pady=10
                    )
                    to_login = tk.Button(
                        root, text="to log in", command=lambda: log_in_screen(self), padx=20, pady=20
                    )
                    to_login.grid(row=2, column=1)
                else:
                    result = tk.Label(root)
                    result.grid(row=7, column=2, columnspan=5)
                    result.destroy()
                    result = tk.Label(
                        root,
                        text="username unavailable or password and confirmation do not match",
                        fg="red",
                    )
                    result.grid(row=7, column=2, columnspan=2)
                return

            # --- CHAT ---
            elif msg[0] == "chat":
                line = "".join(msg[1:])
                self.inbox_chat.append(line)
                print(line)
                return

    # ------------------------------------------------------------------
    # Binary state packet parser
    # ------------------------------------------------------------------
    def _parse_state_packet(self, data: bytes):
        DIR = {1: "up", 2: "left", 3: "down", 4: "right"}
        EQUIP = {0: None, 1: "gun", 2: "sword"}
        offset = 1

        # --- Players ---
        player_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_positions = {}
        for _ in range(player_count):
            pid, x, y, direction, equipped, hp = struct.unpack_from("!IhhBBh", data, offset)  # 12 bytes
            offset += 12
            new_positions[pid] = (pid, x, y, DIR.get(direction, "down"), EQUIP.get(equipped))
        self.players_positions = new_positions
        self.players = list(new_positions.keys())

        # --- Bullets ---
        bullet_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_bullets = {}
        for _ in range(bullet_count):
            bid, id_, x, y, direction = struct.unpack_from("!Iihhf", data, offset)  # 16 bytes
            offset += 16
            new_bullets[bid] = (id_, x, y, direction)
        self.server_bullets = new_bullets

        # --- Sword swings ---
        sword_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_swords = {}
        for _ in range(sword_count):
            sid, id_, direction = struct.unpack_from("!IiB", data, offset)
            offset += 9
            new_swords[id_] = DIR.get(direction, "down")
        self.server_sword_swings = new_swords

        # --- Monsters ---
        monster_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_monsters = {}
        for _ in range(monster_count):
            mid, x, y, direction, mtype = struct.unpack_from("!iffBB", data, offset)
            offset += 14
            new_monsters[mid] = (x, y, DIR.get(direction, "down"), mtype)
        self.monsters_pos = new_monsters
    # ------------------------------------------------------------------
    # Outgoing packets
    # ------------------------------------------------------------------
    def send_coordinates(self, x, y, direction, equipped):
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 2, "down": 3, "right": 4}.get(direction, 4)
        equipped_int = 2 if equipped == "sword" else (1 if equipped else 0)
        packed_data = struct.pack("!hhBB", int(x), int(y), dir_int, equipped_int)
        self._quic.send_stream_data(stream_id, b"move " + packed_data, end_stream=True)
        self.transmit()

    def send_login(self, username, password):
        self.username = username
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(
            stream_id,
            b"login " + username.encode() + b" " + password.encode(),
            end_stream=True,
        )
        self.transmit()

    def send_signup(self, username, password, confirm_password):
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(
            stream_id,
            b"signup "
            + username.encode()
            + b" "
            + password.encode()
            + b" "
            + confirm_password.encode(),
            end_stream=True,
        )
        self.transmit()

    def send_chat(self, chat):
        stream_id = self._quic.get_next_available_stream_id()
        encoded = chat.encode("utf-8")
        packet = struct.pack("!4sH", b"chat", len(encoded)) + encoded
        self._quic.send_stream_data(stream_id, packet, end_stream=True)
        self.transmit()

    def send_bullet(self, x, y, direction):
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 2, "down": 3, "right": 4}.get(direction, 4)
        packed = struct.pack("!HHB", int(x), int(y), dir_int)
        self._quic.send_stream_data(stream_id, b"bullet " + packed, end_stream=True)
        self.transmit()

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

    # ------------------------------------------------------------------
    # Getters
    # ------------------------------------------------------------------
    def get_players(self):
        return self.players_positions

    def get_bullets(self):
        return self.server_bullets

    def get_sword_swings(self):
        return self.server_sword_swings

    def get_monsters(self):
        return self.monsters_pos


# ===========================================================================
# Game view
# ===========================================================================

class GameView(arcade.View):
    ITEM_IDS = {
        "sword": 1,
        "shield": 2,
        "potion": 3,
        "bow": 4,
        "arrow": 5,
        "helmet": 6,
    }

    def __init__(self, protocol) -> None:
        super().__init__()
        self.protocol = protocol

        # ---- Other players ----
        self.other_players_positions = {}
        self.other_sprites = {}
        self.player_list = arcade.SpriteList()

        # ---- Own bullets ----
        self.bullet_list = arcade.SpriteList()

        # ---- Gun ----
        self.gun_list = arcade.SpriteList()
        self.gun_equipped = False
        self.gun_textures = {
            "up":    arcade.load_texture("graphics/gun/gunUP.png"),
            "down":  arcade.load_texture("graphics/gun/gunDOWN.png"),
            "left":  arcade.load_texture("graphics/gun/gunLEFT.png"),
            "right": arcade.load_texture("graphics/gun/gunRIGHT.png"),
        }
        self.gun_sprite = arcade.Sprite(scale=0.3)
        self.gun_sprite.texture = self.gun_textures["down"]
        self.gun_list.append(self.gun_sprite)

        self.other_gun_sprites = {}
        self.other_gun_list = arcade.SpriteList()

        # ---- Sword ----
        self.sword_equipped = False
        self.sword_textures = {
            "up":    arcade.load_texture("graphics/sword/swordUP.png"),
            "down":  arcade.load_texture("graphics/sword/swordDOWN.png"),
            "left":  arcade.load_texture("graphics/sword/swordLEFT.png"),
            "right": arcade.load_texture("graphics/sword/swordRIGHT.png"),
        }
        self.sword_list = arcade.SpriteList()
        self.sword_sprite = arcade.Sprite(scale=0.1)
        self.sword_sprite.texture = self.sword_textures["down"]
        self.sword_list.append(self.sword_sprite)
        self.sword_swinging = False
        self.sword_swing_progress = 0.0
        self.sword_swing_speed = 5.0

        self.other_sword_sprites = {}
        self.other_sword_list = arcade.SpriteList()
        self.other_sword_swings = {}    # pid -> [progress, direction]

        # ---- Other bullets ----
        self.other_bullet_sprites = {}
        self.other_bullet_list = arcade.SpriteList()

        # ---- Player stats ----
        self.guy_hp = 100
        self.max_hp = 100
        self.speed_boost_timer = 0
        self.is_speed_boosted = False
        self.shield_active = False
        self.shield_timer = 0.0
        self.cooldowns = {
            "speed_boost": 0.0,
            "life_boost": 0.0,
            "shield": 0.0,
        }
        self.COOLDOWN_MAX = {
            "speed_boost": 10.0,
            "life_boost": 15.0,
            "shield": 12.0,
        }

        # ---- Monsters ----
        self.monster_gun_sprites = {}
        self.monster_gun_list = arcade.SpriteList()
        self.monster_sword_sprites = {}
        self.monster_sword_list = arcade.SpriteList()
        self.monster_sword_swings = {}  # mid -> [progress, direction]
        self.monsters_list = arcade.SpriteList()
        self.monster_sprites = {}
        self.monsters_pos = {}

        # ---- Player position / movement ----
        self.guy_x = 1700
        self.guy_y = 2100
        self.guy_speed = 5              # pixels per frame (physics engine units)
        self.directions = {"left": False, "right": False, "up": False, "down": False}
        self.last_direction = "down"
        self.collides_withplayer = None

        # ---- Chat / networking ----
        self.chat = ""
        self.send_chat_msg = False

        # ---- Sprite / animation setup ----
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

        self.overworld_map = arcade.load_tilemap("graphics/map/world.tmx", scaling=1)
        objects = self.overworld_map.sprite_lists["Objects"]
        self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=objects)

        self.camera = arcade.camera.Camera2D()
        self.ui_camera = arcade.camera.Camera2D()

        # ---- UI panels (from UI branch) ----
        self.active_panel = None        # "chat" / "inventory" / "players" / None

        self.chat_panel_rect      = {"left": 20,  "bottom": 90, "width": 420, "height": 260}
        self.inventory_panel_rect = {"left": 470, "bottom": 90, "width": 360, "height": 260}
        self.players_panel_rect   = {"left": 860, "bottom": 90, "width": 380, "height": 400}
        self.inspect_rect         = {"left": 20,  "bottom": 240, "width": 320, "height": 110}

        self.chat_input = ""
        self.typing_chat = False
        self.chat_lines = []

        self.selected_inventory_index = None
        self.selected_player_id = None
        self._players_row_rects = []
        self._world_player_hitboxes = []
        self._inventory_slot_rects = []
        self._ui_buttons = []
        self._prev_other_positions = {}      # pid -> (x, y)
        self._other_moving_timer = {}        # pid -> seconds remaining of "is moving" grace period

        self.my_pid = getattr(self.protocol, "player_id", None)
        self.my_username = getattr(self.protocol, "username", None)

        # ---- UI colours ----
        self.DARK_PINK  = (180, 20, 100)
        self.PANEL_PINK = (255, 105, 180, 180)
        self.PINK_BG    = (255, 160, 200, 180)

        # ---- Text cache ----
        self._text_cache = {
            "hp": arcade.Text("", 0, 0, self.DARK_PINK, 18),
            "chat_lines": [arcade.Text("", 0, 0, self.DARK_PINK, 12) for _ in range(8)],
            "chat_input": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "chat_name":  [arcade.Text("", 0, 0, arcade.color.WHITE, 12) for _ in range(8)],
            "chat_msg":   [arcade.Text("", 0, 0, self.DARK_PINK, 12) for _ in range(8)],
            "players_header": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "players_you":    arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "players_online": arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "players_rows":   [arcade.Text("", 0, 0, arcade.color.WHITE, 12) for _ in range(12)],
            "inv_footer":     arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "inspect_title":  arcade.Text("Selected Player", 0, 0, arcade.color.WHITE, 14),
            "inspect_id":     arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "inspect_name":   arcade.Text("", 0, 0, self.DARK_PINK, 12),
            "inspect_hp":     arcade.Text("", 0, 0, self.DARK_PINK, 12),
        }

    # =======================================================================
    # Drawing
    # =======================================================================

    def on_draw(self) -> None:
        # --- World camera ---
        self.camera.use()
        self.clear((255, 255, 255))
        self.overworld_map.sprite_lists["Ground"].draw()
        self.overworld_map.sprite_lists["Objects"].draw()

        # Reset world-space player click hitboxes every frame
        self._world_player_hitboxes = []

        # אם השחקן הועף, נצייר רק את מסך ה-Game Over
        if getattr(self.protocol, 'kicked', False):
            arcade.set_background_color(arcade.color.BLACK)
            self.clear()
            arcade.draw_text("GAME OVER", self.guy_x, self.guy_y + 50,
                             arcade.color.RED, font_size=50, anchor_x="center", bold=True)
            arcade.draw_text("YOU WERE KICKED FOR CHEATING", self.guy_x, self.guy_y - 20,
                             arcade.color.WHITE, font_size=20, anchor_x="center")
            return  # עוצר את שאר הציור (המפה והשחקנים)

        # Draw other players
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

            # Build screen-space hitbox for mouse clicks
            screen_x = x - self.camera.position[0] + self.window.width  / 2
            screen_y = y - self.camera.position[1] + self.window.height / 2
            self._world_player_hitboxes.append({
                "pid": pid,
                "left":   screen_x - 64,
                "right":  screen_x + 64,
                "bottom": screen_y - 64,
                "top":    screen_y + 64,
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
        if self.sword_equipped:
            self.sword_list.draw()
        self.player_list.draw()

        # Shield visual
        if self.shield_active:
            arcade.draw_circle_outline(self.guy_x, self.guy_y, 75, arcade.color.CYAN, 3)
            arcade.draw_circle_filled(self.guy_x, self.guy_y, 75, (0, 255, 255, 60))

        # --- UI camera ---
        self.ui_camera.use()
        self.draw_ui()

    # ------------------------------------------------------------------
    # UI drawing helpers
    # ------------------------------------------------------------------

    def draw_ui(self):
        # HP
        hp_t = self._text_cache["hp"]
        hp_t.text = f"HP: {self.guy_hp}"
        hp_t.x = 20
        hp_t.y = self.window.height - 40
        hp_t.draw()

        self.draw_bottom_buttons()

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
        start_x  = self.window.width / 2 - 190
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
            ("life_boost",  "1 - life boost",  (200, 0, 0)),
            ("speed_boost", "2 - speed boost", (120, 0, 180)),
            ("shield",      "3 - shield",      (0, 80, 200)),
        ]
        for i, (skill, label, color) in enumerate(panels):
            x1 = start_x
            y1 = 20 + i * (h + gap)
            x2 = x1 + w
            y2 = y1 + h
            cd_left = float(self.cooldowns.get(skill, 0.0))
            ready = cd_left <= 0.0
            alpha = 220 if ready else 120
            arcade.draw_lrbt_rectangle_filled(x1, x2, y1, y2, (*color, alpha))
            arcade.draw_lrbt_rectangle_outline(x1, x2, y1, y2, arcade.color.WHITE, 2)
            arcade.draw_text(label, x1 + 10, y1 + 12, arcade.color.WHITE, 14)
            if not ready:
                arcade.draw_text(f"{cd_left:.1f}s", x2 - 10, y1 + 12,
                                 self._darker(color, 0.7), 14, anchor_x="right")

    def _draw_panel_box(self, rect: dict, title: str):
        left   = rect["left"]
        bottom = rect["bottom"]
        right  = left   + rect["width"]
        top    = bottom + rect["height"]
        arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, self.PANEL_PINK)
        arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, arcade.color.WHITE, 2)
        arcade.draw_text(title, left + 12, top - 28, arcade.color.WHITE, 14)

    def _draw_chat_panel(self):
        rect = self.chat_panel_rect
        self._draw_panel_box(rect, "Chat")
        lines  = self.chat_lines[-8:]
        base_x = rect["left"] + 12
        y0     = rect["bottom"] + rect["height"] - 55

        for i in range(8):
            name_t = self._text_cache["chat_name"][i]
            msg_t  = self._text_cache["chat_msg"][i]
            y = y0 - i * 18
            if i < len(lines):
                line = lines[i]
                if ": " in line:
                    name_part, msg_part = line.split(": ", 1)
                    name_text = f"{name_part}: "
                elif ":" in line:
                    name_part, msg_part = line.split(":", 1)
                    name_text = f"{name_part}: "
                    msg_part  = msg_part.lstrip()
                else:
                    name_text = ""
                    msg_part  = line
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
                msg_t.text  = ""

        inp = self._text_cache["chat_input"]
        inp.text  = f"> {self.chat_input}" + ("|" if self.typing_chat else "")
        inp.x     = rect["left"] + 12
        inp.y     = rect["bottom"] + 12
        inp.color = self.DARK_PINK
        inp.draw()

    def _draw_inventory_panel(self):
        rect = self.inventory_panel_rect
        self._draw_panel_box(rect, "Inventory")
        slot_w, slot_h, padding = 60, 60, 10
        left = rect["left"] + 12
        top  = rect["bottom"] + rect["height"] - 45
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
                arcade.draw_text(str(item), sl + 6, sb + 22, self.DARK_PINK, 10)
            self._inventory_slot_rects.append(
                {"idx": i, "left": sl, "right": sr, "bottom": sb, "top": st}
            )
        arcade.draw_text("Click a slot to select", rect["left"] + 12, rect["bottom"] + 12, self.DARK_PINK, 12)

    def _draw_players_panel(self):
        rect   = self.players_panel_rect
        left   = rect["left"]
        bottom = rect["bottom"]
        top    = bottom + rect["height"]
        self._draw_panel_box(rect, "Players")
        self._players_row_rects = []

        t = self._text_cache["players_header"]
        t.text = "Click a player to select"
        t.x = left + 12; t.y = top - 55; t.color = self.DARK_PINK; t.draw()

        you_t = self._text_cache["players_you"]
        if self.my_username and self.my_pid is not None:
            you_t.text = f"You: {self.my_username} (id {self.my_pid})"
        else:
            you_t.text = ""
        you_t.x = left + 12; you_t.y = top - 80; you_t.color = self.DARK_PINK; you_t.draw()

        players_list = [
            (pid, data[0] if len(data) > 0 else "unknown")
            for pid, data in self.other_players_positions.items()
            if self.my_pid is None or pid != self.my_pid
        ]
        players_list.sort(key=lambda t: str(t[0]))

        online_t = self._text_cache["players_online"]
        online_t.text = f"Online: {len(players_list) + (1 if self.my_pid is not None else 0)}"
        online_t.x = left + 12; online_t.y = top - 100; online_t.color = self.DARK_PINK; online_t.draw()

        row_h     = 22
        start_y   = top - 125
        max_rows  = int((rect["height"] - 150) / row_h)
        max_draw  = min(max_rows, len(self._text_cache["players_rows"]))

        for i in range(max_draw):
            row_t = self._text_cache["players_rows"][i]
            if i < len(players_list):
                pid, username = players_list[i]
                row_top    = start_y - i * row_h
                row_bottom = row_top - row_h
                if self.selected_player_id == pid:
                    arcade.draw_lrbt_rectangle_filled(
                        left + 10, left + rect["width"] - 10,
                        row_bottom, row_top,
                        (*self.DARK_PINK, 180)
                    )
                row_t.text = f"{username} (id {pid})"
                row_t.x = left + 14; row_t.y = row_bottom + 4
                row_t.color = arcade.color.WHITE; row_t.draw()
                self._players_row_rects.append({
                    "pid": pid,
                    "left": left + 10, "right": left + rect["width"] - 10,
                    "bottom": row_bottom, "top": row_top,
                })
            else:
                row_t.text = ""; row_t.draw()

        if not players_list and len(self._text_cache["players_rows"]) > 0:
            r0 = self._text_cache["players_rows"][0]
            r0.text = "(No other players online)"
            r0.x = left + 14; r0.y = top - 150
            r0.color = self.DARK_PINK; r0.draw()

    def _draw_inspect_card(self):
        if self.selected_player_id is None:
            return
        r = self.inspect_rect
        left, bottom = r["left"], r["bottom"]
        right, top   = left + r["width"], bottom + r["height"]
        arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, self.PINK_BG)
        arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, arcade.color.WHITE, 2)
        arcade.draw_text("Selected Player", left + 12, top - 28, arcade.color.WHITE, 14)
        arcade.draw_text(f"ID: {self.selected_player_id}", left + 12, top - 52, self.DARK_PINK, 12)

        username = hp = None
        pid = self.selected_player_id
        if pid in self.other_players_positions:
            data = self.other_players_positions[pid]
            # Binary state packet: (pid, x, y, direction, equipped)
            # UI panel needs username & hp — fall back gracefully if not present
            if len(data) >= 5:
                username = data[0] if isinstance(data[0], str) else None
                hp_val   = data[4]
                hp       = hp_val if isinstance(hp_val, (int, float)) else None
            elif len(data) >= 1:
                username = data[0] if isinstance(data[0], str) else None

        arcade.draw_text(
            f"Name: {username}" if username else "Name: (unknown)",
            left + 12, top - 72, self.DARK_PINK, 12,
        )
        arcade.draw_text(
            f"HP: {hp}" if hp is not None else "HP: (unknown)",
            left + 12, top - 92, self.DARK_PINK, 12,
        )

    # =======================================================================
    # Input
    # =======================================================================

    def on_mouse_press(self, x, y, button, modifiers):
        # Bottom buttons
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

        # Inventory slots
        if self.active_panel == "inventory":
            for s in self._inventory_slot_rects:
                if s["left"] <= x <= s["right"] and s["bottom"] <= y <= s["top"]:
                    self.selected_inventory_index = s["idx"]
                    return

        # Players panel rows
        if self.active_panel == "players":
            for r in self._players_row_rects:
                if r["left"] <= x <= r["right"] and r["bottom"] <= y <= r["top"]:
                    pid = r["pid"]
                    self.selected_player_id = None if self.selected_player_id == pid else pid
                    return

        # World-space player click
        for hb in self._world_player_hitboxes:
            if hb["left"] <= x <= hb["right"] and hb["bottom"] <= y <= hb["top"]:
                pid = hb["pid"]
                self.selected_player_id = None if self.selected_player_id == pid else pid
                return

    def on_text(self, text: str):
        if not self.typing_chat:
            return
        if text in ("\r", "\n"):
            return
        if len(self.chat_input) < 120:
            self.chat_input += text

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        # Chat input controls (do NOT block movement keys)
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
            # Fall through so movement keys still work while typing

        # Movement
        if symbol in (arcade.key.LEFT, arcade.key.A):
            self.directions["left"] = True
        if symbol in (arcade.key.RIGHT, arcade.key.D):
            self.directions["right"] = True
        if symbol in (arcade.key.UP, arcade.key.W):
            self.directions["up"] = True
        if symbol in (arcade.key.DOWN, arcade.key.S):
            self.directions["down"] = True

        # Toggle chat panel with C
        if symbol == arcade.key.C:
            if self.active_panel == "chat":
                self.active_panel = None
                self.typing_chat  = False
            else:
                self.active_panel = "chat"
                self.typing_chat  = True
            return

        # Skills
        if symbol == arcade.key.KEY_1:
            if self.cooldowns["life_boost"] <= 0:
                self.guy_hp = min(self.max_hp, self.guy_hp + 20)
                self.cooldowns["life_boost"] = self.COOLDOWN_MAX["life_boost"]
                self.protocol.send_skill("life_boost")

        if symbol == arcade.key.KEY_2:
            if not self.is_speed_boosted and self.cooldowns["speed_boost"] <= 0:
                self.guy_speed = 12
                self.speed_boost_timer = 4.0
                self.is_speed_boosted  = True
                self.cooldowns["speed_boost"] = self.COOLDOWN_MAX["speed_boost"]
                self.protocol.send_skill("speed_boost")

        if symbol == arcade.key.KEY_3:
            if not self.shield_active and self.cooldowns["shield"] <= 0:
                self.shield_active = True
                self.shield_timer  = 7.0
                self.cooldowns["shield"] = self.COOLDOWN_MAX["shield"]
                self.protocol.send_skill("shield")

        # Weapons
        if symbol == arcade.key.T:
            self.gun_equipped = not self.gun_equipped
            if self.gun_equipped:
                self.sword_equipped = False
            self.protocol.send_coordinates(
                self.guy_sprite.center_x,
                self.guy_sprite.center_y,
                self.last_direction,
                "gun" if self.gun_equipped else False,
            )

        if symbol == arcade.key.Y:
            self.sword_equipped = not self.sword_equipped
            if self.sword_equipped:
                self.gun_equipped = False
            self.protocol.send_coordinates(
                self.guy_sprite.center_x,
                self.guy_sprite.center_y,
                self.last_direction,
                "sword" if self.sword_equipped else False,
            )

        if symbol == arcade.key.SPACE and self.gun_equipped:
            self.shoot_bullet()

        if symbol == arcade.key.SPACE and self.sword_equipped and not self.sword_swinging:
            self.sword_swinging       = True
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

    # =======================================================================
    # Helpers
    # =======================================================================

    def anim_from_dir(self, direction):
        return {"left": self.lAnimation, "right": self.rAnimation,
                "up": self.uAnimation}.get(direction, self.dAnimation)

    def get_direction(self):
        for d in ("left", "right", "up", "down"):
            if self.directions[d]:
                return d
        return "none"

    # ------------------------------------------------------------------
    # Shooting
    # ------------------------------------------------------------------
    def shoot_bullet(self):
        bullet = arcade.Sprite("graphics/gun/bullet.png", scale=0.3)
        bullet.position = self.gun_sprite.position
        bullet.lifespan  = 1.5
        speed = 10
        if self.last_direction == "up":
            bullet.change_y = speed;  bullet.angle = 90
        elif self.last_direction == "down":
            bullet.change_y = -speed; bullet.angle = -90
        elif self.last_direction == "left":
            bullet.change_x = -speed; bullet.angle = 180
        elif self.last_direction == "right":
            bullet.change_x = speed;  bullet.angle = 0
        self.bullet_list.append(bullet)
        self.protocol.send_bullet(
            self.gun_sprite.center_x, self.gun_sprite.center_y, self.last_direction
        )

    # ------------------------------------------------------------------
    # Network sync helpers
    # ------------------------------------------------------------------
    def _sync_other_guns(self, players_positions):
        gun_offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
        current_pids = {pid for _, (pid, x, y, d, eq) in players_positions.items()}
        for pid in list(self.other_gun_sprites):
            if pid not in current_pids:
                self.other_gun_list.remove(self.other_gun_sprites.pop(pid))
        for key, (pid, x, y, direction, equipped) in players_positions.items():
            if pid == player_id:
                continue
            if equipped != "gun":
                if pid in self.other_gun_sprites:
                    self.other_gun_list.remove(self.other_gun_sprites.pop(pid))
                continue
            if pid not in self.other_gun_sprites:
                gun = arcade.Sprite(scale=0.3)
                gun.texture = self.gun_textures["down"]
                self.other_gun_sprites[pid] = gun
                self.other_gun_list.append(gun)
            gun = self.other_gun_sprites[pid]
            gun.texture = self.gun_textures[direction]
            ox, oy = gun_offsets.get(direction, (0, 0))
            gun.position = (x + ox, y + oy)

    def _sync_other_swords(self, players_positions, sword_swings, delta_time=0.0):
        current_pids = {pid for _, (pid, x, y, d, eq) in players_positions.items()}
        for pid in list(self.other_sword_sprites):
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
            is_swinging    = pid in self.other_sword_swings
            swing_progress = self.other_sword_swings[pid][0] if is_swinging else 0.0
            swing_dir      = self.other_sword_swings[pid][1] if is_swinging else direction
            self._position_sword_sprite(sword, x, y, swing_dir, swing_progress)

    def _sync_bullets(self, server_bullets):
        current_ids = set(server_bullets.keys())
        for bid in set(self.other_bullet_sprites) - current_ids:
            self.other_bullet_list.remove(self.other_bullet_sprites.pop(bid))
        for bid, (pid, x, y, direction) in server_bullets.items():
            if pid == player_id:
                continue
            if bid not in self.other_bullet_sprites:
                sprite = arcade.Sprite("graphics/gun/bullet.png", scale=0.3)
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
            if mtype == 2:      # ranged → gun
                if mid not in self.monster_gun_sprites:
                    gun = arcade.Sprite(scale=0.3)
                    gun.texture = self.gun_textures["down"]
                    self.monster_gun_sprites[mid] = gun
                    self.monster_gun_list.append(gun)
                gun = self.monster_gun_sprites[mid]
                gun.texture = self.gun_textures[direction]
                ox, oy = gun_offsets[direction]
                gun.position = (x + ox, y + oy)
            else:               # melee → sword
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
                is_swinging    = mid in self.monster_sword_swings
                swing_progress = self.monster_sword_swings[mid][0] if is_swinging else 0.0
                swing_dir      = self.monster_sword_swings[mid][1] if is_swinging else direction
                self._position_sword_sprite(sword, x, y, swing_dir, swing_progress)

    def _position_sword_sprite(self, sword, x, y, swing_dir, swing_progress):
        """Shared sword positioning logic for players and monsters."""
        if swing_dir in ("left", "right"):
            sword.texture = self.sword_textures["up"]
            swing_sign = {"right": +1, "left": -1}[swing_dir]
            swing_deg  = swing_sign * swing_progress * 90
            hx = x + (-20 if swing_dir == "left" else 20)
            hy = y - 10
            rad = math.radians(swing_deg)
            sword.position = (hx + -math.sin(rad) * 9, hy + math.cos(rad) * 9)
            sword.angle = swing_deg
        else:
            render_dir = swing_dir if swing_dir in ("up", "down") else "down"
            sword.texture = self.sword_textures[render_dir]
            swing_deg  = -swing_progress * 90
            blade_dir  = {"up": (0, 1), "down": (0, -1)}[render_dir]
            hx, hy = (x + 30, y + 10) if render_dir == "up" else (x - 25, y - 60)
            rad    = math.radians(swing_deg)
            cos_a, sin_a = math.cos(rad), math.sin(rad)
            bdx, bdy = blade_dir
            sword.position = (
                hx + (bdx * cos_a - bdy * sin_a) * 9,
                hy + (bdx * sin_a + bdy * cos_a) * 9,
            )
            sword.angle = swing_deg

    # =======================================================================
    # Update
    # =======================================================================

    def on_update(self, delta_time: float) -> None:
        # --- my_pid sync (in case login happened after __init__) ---
        if self.my_pid is None:
            self.my_pid      = getattr(self.protocol, "player_id", None)
            self.my_username = getattr(self.protocol, "username", None)

        # --- Monster sync ---
        self.monsters_pos = self.protocol.get_monsters()
        current_ids  = set(self.monsters_pos.keys())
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

        # --- Movement (physics engine) ---
        self.guy_sprite.change_x = (self.directions["right"] - self.directions["left"]) * self.guy_speed
        self.guy_sprite.change_y = (self.directions["up"]    - self.directions["down"])  * self.guy_speed
        self.collision_ig.update()
        self.guy_x, self.guy_y = self.guy_sprite.position

        # --- Player animations ---
        # Only update local player via guy_sprite directly; other players are handled below
        self.guy_sprite.update_animation(delta_time)
        MOVING_GRACE = 0.12  # seconds — slightly longer than one server tick (0.05 s)

        for key, (pid, x, y, direction, equipped) in self.other_players_positions.items():
            if pid == player_id:
                continue
            if pid not in self.other_sprites:
                continue

            prev = self._prev_other_positions.get(pid)
            if prev != (x, y):                          # position changed → reset grace timer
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

        # Clean up entries for players who left
        gone = set(self._prev_other_positions) - {pid for _, (pid, *_) in self.other_players_positions.items()}
        for pid in gone:
            self._prev_other_positions.pop(pid, None)
            self._other_moving_timer.pop(pid, None)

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

        # --- Own bullets ---
        self.bullet_list.update()
        for bullet in list(self.bullet_list):
            bullet.lifespan -= delta_time
            if bullet.lifespan <= 0:
                bullet.remove_from_sprite_lists()

        # --- Gun position ---
        if self.gun_equipped:
            self.gun_sprite.texture = self.gun_textures[self.last_direction]
            offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
            ox, oy = offsets[self.last_direction]
            self.gun_sprite.position = (self.guy_x + ox, self.guy_y + oy)

        # --- Sword position and swing ---
        if self.sword_equipped:
            if self.sword_swinging:
                self.sword_swing_progress += self.sword_swing_speed * delta_time
                if self.sword_swing_progress >= 1.0:
                    self.sword_swing_progress = 1.0
                    self.sword_swinging = False
            else:
                self.sword_swing_progress = 0.0
            self._position_sword_sprite(
                self.sword_sprite,
                self.guy_x, self.guy_y,
                self.last_direction,
                self.sword_swing_progress,
            )

        # --- Shield timer ---
        if self.shield_active:
            self.shield_timer -= delta_time
            if self.shield_timer <= 0:
                self.shield_active = False

        # --- Speed boost timer ---
        if self.speed_boost_timer > 0:
            self.speed_boost_timer -= delta_time
            if self.speed_boost_timer <= 0:
                self.guy_speed       = 5
                self.is_speed_boosted = False

        # --- Skill cooldowns ---
        for skill in self.cooldowns:
            if self.cooldowns[skill] > 0:
                self.cooldowns[skill] = max(0.0, self.cooldowns[skill] - delta_time)

        # --- Sync network state ---
        self._sync_bullets(self.protocol.get_bullets())
        self._sync_other_guns(self.other_players_positions)
        self._sync_other_swords(self.other_players_positions, self.protocol.get_sword_swings(), delta_time)

        # --- Camera ---
        self.camera.position = self.guy_x, self.guy_y

    # ------------------------------------------------------------------
    # Inventory
    # ------------------------------------------------------------------
    def add_item(self, item):
        for i in range(5):
            if inventory[i] == 0:
                inventory[i] = item
                self.protocol.send_inventory_action(1, i, GameView.ITEM_IDS[item])
                return i
        return False

    def remove_item(self, slot):
        if 0 <= slot < 5 and inventory[slot] != 0:
            inventory[slot] = 0
            self.protocol.send_inventory_action(2, slot)
            return True
        return False

    def replace_item(self, slot1, slot2):
        if 0 <= slot1 < 5 and 0 <= slot2 < 5:
            inventory[slot1], inventory[slot2] = inventory[slot2], inventory[slot1]
            self.protocol.send_inventory_action(action=3, slot1=slot1, slot2_or_item=slot2)
            return True
        return False


# ===========================================================================
# Entry point
# ===========================================================================

async def main():
    config = QuicConfiguration(is_client=True)
    config.verify_mode = False

    async with connect("127.0.0.1", 9999, configuration=config, create_protocol=GameClient) as protocol:
        global root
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

        window = arcade.Window(title="hapoel zona", fullscreen=False)
        window.protocol = protocol          # allow GameView to reference if needed
        game_view = GameView(protocol)
        window.show_view(game_view)

        last_time = time.perf_counter()
        net_timer = 0.0

        while not window.has_exit:
            now = time.perf_counter()
            dt  = now - last_time
            last_time = now

            window.dispatch_events()
            game_view.on_update(dt)

            game_view.other_players_positions = protocol.get_players()

            # Forward incoming chat lines to the view
            if protocol.inbox_chat:
                game_view.chat_lines.extend(protocol.inbox_chat)
                protocol.inbox_chat.clear()

            window.clear()
            game_view.on_draw()
            window.flip()

            # Send position update
            net_timer += dt
            if net_timer >= 0.05 and any(game_view.directions.values()):
                protocol.send_coordinates(
                    game_view.guy_sprite.center_x,
                    game_view.guy_sprite.center_y,
                    game_view.get_direction(),
                    "gun" if game_view.gun_equipped else ("sword" if game_view.sword_equipped else False),
                )
                net_timer = 0.0

            if game_view.send_chat_msg:
                protocol.send_chat(game_view.chat)
                game_view.send_chat_msg = False

            elapsed = time.perf_counter() - now
            await asyncio.sleep(max(1 / 60 - elapsed, 0.004))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
