import arcade
import asyncio
from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
import time
import tkinter as tk
import struct

TITLE_FONT = ("Arial", 24, "bold")
player_id: int

inventory = {
    0: None,
    1: None,
    2: None,
    3: None,
    4: None,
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


class GameClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.players_positions = {}  # pid -> (username, x, y, direction_str)
        self.players = []
        self.monsters_pos = {}
        self.chat_all = None

        # UI-related
        self.username = None
        self.player_id = None
        self.inbox_chat = []

    def quic_event_received(self, event):
        if not isinstance(event, StreamDataReceived):
            return

        decoded = event.data.decode(errors="ignore")
        msg = decoded.split(" ")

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
                tk.Label(root, text="username or password incorrect", fg="red").grid(row=5, column=2, columnspan=2)
            return

        if msg[0] == "signup":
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
                to_login = tk.Button(root, text="to log in", command=lambda: log_in_screen(self), padx=20, pady=20)
                to_login.grid(row=2, column=1)
            else:
                result = tk.Label(root)
                result.grid(row=7, column=2, columnspan=5)
                result.destroy()
                result = tk.Label(root, text="username unavailable or password and confirmation do not match", fg="red")
                result.grid(row=7, column=2, columnspan=2)
            return

        if msg[0] == "chat":
            joined = "".join(msg[1:])
            self.inbox_chat.append(joined)  # NEW: store for UI
            print(joined)  # optional: keep console print
            return

        if msg[0] == "monst_pos":
            monsters = decoded.split(";")
            monsters.pop(0)
            new_monsters_pos = {}
            for mon in monsters:
                if not mon.strip():
                    continue
                parts = mon.split()
                if len(parts) != 4:
                    continue
                mid = int(parts[0])
                x = float(parts[1])
                y = float(parts[2])
                direction = int(parts[3])

                if direction == 1:
                    direction = "up"
                elif direction == 2:
                    direction = "left"
                elif direction == 3:
                    direction = "down"
                else:
                    direction = "right"

                new_monsters_pos[mid] = (x, y, direction)
            self.monsters_pos = new_monsters_pos
            return

        # Players snapshot: "pid username x y dir;pid username x y dir;..."
        raw_players = decoded.split(";")
        new_players_positions = {}

        for p in raw_players:
            if not p.strip():
                continue
            parts = p.split()
            if len(parts) != 6:
                continue

            pid_str, username, x_str, y_str, direction_str, hp_str = parts
            pid = int(pid_str)
            x = int(x_str)
            y = int(y_str)
            direction = int(direction_str)
            hp = int(hp_str)

            if direction == 1:
                direction = "up"
            elif direction == 2:
                direction = "left"
            elif direction == 3:
                direction = "down"
            else:
                direction = "right"

            new_players_positions[pid] = (username, x, y, direction, hp)

        self.players_positions = new_players_positions
        self.players = list(new_players_positions.keys())

    def send_coordinates(self, x, y, direction):
        stream_id = self._quic.get_next_available_stream_id()
        if direction == "up":
            direction = 1
        elif direction == "left":
            direction = 2
        elif direction == "down":
            direction = 3
        else:
            direction = 4

        packed_data = struct.pack("!HHB", int(x), int(y), int(direction))
        msg = b"move " + packed_data
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_login(self, username, password):
        self.username = username
        stream_id = self._quic.get_next_available_stream_id()
        msg = b"login " + username.encode("utf-8") + b" " + password.encode("utf-8")
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_signup(self, username, password, confirm_password):
        stream_id = self._quic.get_next_available_stream_id()
        msg = (
            b"signup "
            + username.encode("utf-8")
            + b" "
            + password.encode("utf-8")
            + b" "
            + confirm_password.encode("utf-8")
        )
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_chat(self, chat):
        encoded = chat.encode("utf-8")
        packet = struct.pack("!4sH", b"chat", len(encoded)) + encoded
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, packet, end_stream=True)
        self.transmit()

    def send_skill(self, skill_name: str):
        # Server expects: b"skill <name>"
        stream_id = self._quic.get_next_available_stream_id()
        msg = b"skill " + skill_name.encode("utf-8")
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_inventory_action(self, action, slot1, slot2_or_item=0):
        msg = b"inv " + struct.pack("!BBH", action, slot1, slot2_or_item)
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def get_players(self):
        return self.players_positions

    def get_monsters(self):
        return self.monsters_pos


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
        self.other_players_positions = {}  # pid -> (username, x, y, direction)
        self.other_sprites = {}
        self.player_list = arcade.SpriteList()

        self.guy_x = 1700
        self.guy_y = 2100
        self.guy_speed = 275

        self.chat = ""
        self.send_chat_msg = False

        # Combat/skills (from GitHub)
        self.guy_hp = 100
        self.max_hp = 100
        self.speed_boost_timer = 0
        self.is_speed_boosted = False
        self.shield_active = False
        self.shield_timer = 0.0

        self.cooldowns = {"speed_boost": 0.0, "life_boost": 0.0, "shield": 0.0}
        self.COOLDOWN_MAX = {"speed_boost": 10.0, "life_boost": 15.0, "shield": 12.0}

        self.directions = {"left": False, "right": False, "up": False, "down": False}

        self.monsters_list = arcade.SpriteList()
        self.monster_sprites = {}
        self.monsters_pos = {}

        sheet1 = arcade.load_spritesheet("graphics/guysheet1.png")
        texture_list = sheet1.get_texture_grid(size=(128, 128), columns=4, count=16)

        fd = 0.35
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
        self.last_direction = "down"

        # UI (merged)
        self.active_panel = None  # "chat" / "inventory" / "players" / None

        self.chat_panel_rect = {"left": 20, "bottom": 90, "width": 420, "height": 260}
        self.inventory_panel_rect = {"left": 470, "bottom": 90, "width": 360, "height": 260}
        self.players_panel_rect = {"left": 860, "bottom": 90, "width": 380, "height": 400}

        self.chat_input = ""
        self.typing_chat = False
        self.chat_lines = []

        self.selected_inventory_index = None
        self.selected_player_id = None
        self._players_row_rects = []
        self._world_player_hitboxes = []  # list of dicts: {pid,left,right,bottom,top}
        # Click areas for players in the WORLD (in screen coords)

        self.my_pid = getattr(self.protocol, "player_id", None)
        self.my_username = getattr(self.protocol, "username", None)

        self.inspect_rect = {"left": 20, "bottom": 240, "width": 320, "height": 110}

        self.DARK_PINK = (180, 20, 100)
        self.PANEL_PINK = (255, 105, 180, 180)
        self.PINK_BG = (255, 160, 200, 180)  # background pink (with alpha)

    # ---------- UI ----------
    def draw_ui(self):
        arcade.draw_text(f"HP: {self.guy_hp}", 20, self.window.height - 40, self.DARK_PINK, 18)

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
        start_x = self.window.width / 2 - 190

        buttons = [("Chat", "chat"), ("Inventory", "inventory"), ("Players", "players")]
        self._ui_buttons = []

        x = start_x
        for label, key in buttons:
            w, h = 120, 35
            left = x
            right = x + w
            bottom = bottom_y
            top = bottom_y + h

            arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, self.PINK_BG)

            border_color = self.DARK_PINK if self.active_panel == key else arcade.color.WHITE
            arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, border_color, 2)

            arcade.draw_text(label, left + 20, bottom + 10, self.DARK_PINK, 14)

            self._ui_buttons.append({"key": key, "left": left, "right": right, "bottom": bottom, "top": top})
            x += w + 20

    def _darker(self, color, factor=0.55):
        """Return a darker version of an RGB(A) color."""
        r, g, b = color[:3]
        return (int(r * factor), int(g * factor), int(b * factor))

    def _draw_skill_cooldowns_ui(self):
        w = 170
        h = 42
        gap = 10
        start_x = self.window.width - w - 20
        start_y = 20

        panels = [
            ("life_boost", "1 - life boost", (200, 0, 0)),  # red
            ("speed_boost", "2 - speed boost", (120, 0, 180)),  # purple
            ("shield", "3 - shield", (0, 80, 200)),  # blue
        ]

        for i, (skill, label, color) in enumerate(panels):
            x1 = start_x
            y1 = start_y + i * (h + gap)
            x2 = x1 + w
            y2 = y1 + h

            cd_left = float(self.cooldowns.get(skill, 0.0))
            ready = cd_left <= 0.0

            # Panel bg + border
            alpha = 220 if ready else 120
            arcade.draw_lrbt_rectangle_filled(x1, x2, y1, y2, (*color, alpha))
            arcade.draw_lrbt_rectangle_outline(x1, x2, y1, y2, arcade.color.WHITE, 2)

            # Label text
            arcade.draw_text(
                label,
                x1 + 10,
                y1 + 12,
                arcade.color.WHITE,
                14
            )

            # Cooldown time (darker version of the panel color)
            if not ready:
                time_color = self._darker(color, 0.7)
                arcade.draw_text(
                    f"{cd_left:.1f}s",
                    x2 - 10,
                    y1 + 12,
                    time_color,
                    14,
                    anchor_x="right"
                )

    def _draw_panel_box(self, rect: dict, title: str):
        left = rect["left"]
        bottom = rect["bottom"]
        right = left + rect["width"]
        top = bottom + rect["height"]

        PANEL_PINK = (255, 105, 180, 180)  # RGBA
        arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, PANEL_PINK)

        # White border for now (we will upgrade in step 6)
        arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, arcade.color.WHITE, 2)

        # Panel title stays white
        arcade.draw_text(title, left + 12, top - 28, arcade.color.WHITE, 14)
    def _draw_chat_panel(self):
        rect = self.chat_panel_rect
        self._draw_panel_box(rect, "Chat")

        y = rect["bottom"] + rect["height"] - 55
        for line in self.chat_lines[-8:]:
            x0 = rect["left"] + 12

            # Split "name: message"
            if ": " in line:
                name_part, msg_part = line.split(": ", 1)
                name_text = f"{name_part}: "  # keep ": " at the end
            else:
                name_text = ""
                msg_part = line

            # Draw name in white
            arcade.draw_text(name_text, x0, y, arcade.color.WHITE, 12)

            # Draw message after the name (same line)
            name_width = arcade.Text(name_text, x0, y, arcade.color.WHITE, 12).content_width
            arcade.draw_text(msg_part, x0 + name_width, y, self.DARK_PINK, 12)

            y -= 18

        input_y = rect["bottom"] + 12
        arcade.draw_text(
            f"> {self.chat_input}" + ("|" if self.typing_chat else ""),
            rect["left"] + 12,
            input_y,
            self.DARK_PINK,
            12
        )

    def _draw_inventory_panel(self):
        rect = self.inventory_panel_rect
        self._draw_panel_box(rect, "Inventory")

        slot_w, slot_h = 60, 60
        padding = 10

        left = rect["left"] + 12
        top = rect["bottom"] + rect["height"] - 45

        self._inventory_slot_rects = []

        for i in range(5):
            slot_left = left + i * (slot_w + padding)
            slot_top = top
            slot_right = slot_left + slot_w
            slot_bottom = slot_top - slot_h

            arcade.draw_lrbt_rectangle_filled(slot_left, slot_right, slot_bottom, slot_top, (*self.DARK_PINK, 180))

            outline = self.DARK_PINK if self.selected_inventory_index == i else arcade.color.WHITE
            arcade.draw_lrbt_rectangle_outline(slot_left, slot_right, slot_bottom, slot_top, outline, 2)

            item = inventory.get(i)
            if item:
                arcade.draw_text(str(item), slot_left + 6, slot_bottom + 22, self.DARK_PINK, 10)

            self._inventory_slot_rects.append(
                {"idx": i, "left": slot_left, "right": slot_right, "bottom": slot_bottom, "top": slot_top}
            )

        arcade.draw_text("Click a slot to select", rect["left"] + 12, rect["bottom"] + 12, self.DARK_PINK, 12)

    def _draw_players_panel(self):
        rect = self.players_panel_rect
        self._draw_panel_box(rect, "Players")

        left = rect["left"]
        bottom = rect["bottom"]
        top = bottom + rect["height"]

        self._players_row_rects = []

        arcade.draw_text("Click a player to select", left + 12, top - 55, self.DARK_PINK, 12)
        if self.my_username and self.my_pid is not None:
            arcade.draw_text(f"You: {self.my_username} (id {self.my_pid})", left + 12, top - 80,
                             self.DARK_PINK, 12)

        players_list = []
        for pid, data in self.other_players_positions.items():
            username, x, y_pos, direction = data[:4]
            hp = data[4] if len(data) > 4 else None  # optional, for later
            if self.my_pid is not None and pid == self.my_pid:
                continue
            players_list.append((pid, username))

        players_list.sort(key=lambda t: str(t[0]))

        id_total = 1 if (self.my_pid is not None) else 0
        arcade.draw_text(f"Online: {len(players_list) + id_total}", left + 12, top - 100, self.DARK_PINK, 12)

        row_h = 22
        start_y = top - 125
        max_rows = int((rect["height"] - 150) / row_h)

        for i, (pid, username) in enumerate(players_list[:max_rows]):
            row_top = start_y - i * row_h
            row_bottom = row_top - row_h

            if self.selected_player_id == pid:
                arcade.draw_lrbt_rectangle_filled(
                    left + 10, left + rect["width"] - 10, row_bottom, row_top, (*self.DARK_PINK, 180)
                )

            arcade.draw_text(f"{username} (id {pid})", left + 14, row_bottom + 4, arcade.color.WHITE, 12)

            self._players_row_rects.append({
                "pid": pid,
                "left": left + 10,
                "right": left + rect["width"] - 10,
                "bottom": row_bottom,
                "top": row_top
            })

        if not players_list:
            arcade.draw_text("(No other players online)", left + 14, top - 150, arcade.color.LIGHT_GRAY, 12)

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

        # Read selected player data from the latest snapshot
        username = None
        hp = None

        if self.selected_player_id in self.other_players_positions:
            data = self.other_players_positions[self.selected_player_id]

            # Expected: (username, x, y, direction, hp)
            if len(data) >= 5:
                username, _, _, _, hp = data
            elif len(data) >= 1:
                username = data[0]

        # Draw name
        if username:
            arcade.draw_text(f"Name: {username}", left + 12, top - 72, self.DARK_PINK, 12)
        else:
            arcade.draw_text("Name: (unknown)", left + 12, top - 72, self.DARK_PINK, 12)

        # Draw HP
        if hp is not None:
            arcade.draw_text(f"HP: {hp}", left + 12, top - 92, self.DARK_PINK, 12)
        else:
            arcade.draw_text("HP: (unknown)", left + 12, top - 92, self.DARK_PINK, 12)
    # ---------- World ----------
    def anim_from_dir(self, direction):
        if direction == "left":
            return self.lAnimation
        elif direction == "right":
            return self.rAnimation
        elif direction == "up":
            return self.uAnimation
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
        return "none"

    def on_draw(self) -> None:
        self.camera.use()
        self.clear((255, 255, 255))
        self.overworld_map.sprite_lists["Ground"].draw()
        self.overworld_map.sprite_lists["Objects"].draw()

        if not hasattr(self, "other_sprites"):
            self.other_sprites = {}

        self._world_player_hitboxes = [] # Reset world click hitboxes every frame

        # Reset world click hitboxes every frame
        self._world_player_hitboxes = []

        for pid, data in self.other_players_positions.items():
            username, x, y, direction = data[:4]

            if self.my_pid is not None and pid == self.my_pid:
                continue

            anim = self.anim_from_dir(direction)

            if pid not in self.other_sprites:
                sprite = arcade.TextureAnimationSprite(animation=anim, scale=1)
                self.other_sprites[pid] = {"sprite": sprite}
                self.player_list.append(sprite)

            sprite = self.other_sprites[pid]["sprite"]

            if sprite.animation != anim:
                sprite.animation = anim

            if sprite.position != (x, y):
                sprite.position = (x, y)
                sprite.update_animation(0.01)
            else:
                sprite.current_frame = 0

            # --- World -> Screen hitbox for mouse clicks (always) ---
            screen_x = x - self.camera.position[0] + (self.window.width / 2)
            screen_y = y - self.camera.position[1] + (self.window.height / 2)

            half_w = 64
            half_h = 64

            self._world_player_hitboxes.append({
                "pid": pid,
                "left": screen_x - half_w,
                "right": screen_x + half_w,
                "bottom": screen_y - half_h,
                "top": screen_y + half_h
            })

        self.monsters_list.draw()
        self.player_list.draw()

        if self.shield_active:
            arcade.draw_circle_outline(self.guy_x, self.guy_y, 75, arcade.color.CYAN, 3)
            arcade.draw_circle_filled(self.guy_x, self.guy_y, 75, (0, 255, 255, 60))

        #arcade.draw_text(
            #f"HP: {self.guy_hp}",
            #self.guy_x,
            #self.guy_y + 60,
            #arcade.color.RED,
            #font_size=12,
            #anchor_x="center"
        #)

        self.ui_camera.use()
        self.draw_ui()

    # ---------- Input ----------
    def on_mouse_press(self, x, y, button, modifiers):
        # Bottom UI buttons (Chat / Inventory / Players)
        if hasattr(self, "_ui_buttons"):
            for b in self._ui_buttons:
                if b["left"] <= x <= b["right"] and b["bottom"] <= y <= b["top"]:
                    key = b["key"]

                    # Toggle off current panel
                    if self.active_panel == key:
                        self.active_panel = None

                        if key == "chat":
                            self.typing_chat = False

                        # Close inspect card when closing Players panel
                        if key == "players":
                            self.selected_player_id = None

                    # Switch to a different panel
                    else:
                        self.active_panel = key

                        if key == "chat":
                            self.typing_chat = True
                        else:
                            self.typing_chat = False

                        # Close inspect card when leaving Players panel
                        if key != "players":
                            self.selected_player_id = None

                    return  # UI click handled

        # Inventory slot click (only when panel is open)
        if self.active_panel == "inventory" and hasattr(self, "_inventory_slot_rects"):
            for s in self._inventory_slot_rects:
                if s["left"] <= x <= s["right"] and s["bottom"] <= y <= s["top"]:
                    self.selected_inventory_index = s["idx"]
                    return

        # Players row click (toggle selected player)
        if self.active_panel == "players" and hasattr(self, "_players_row_rects"):
            for r in self._players_row_rects:
                if r["left"] <= x <= r["right"] and r["bottom"] <= y <= r["top"]:
                    pid = r["pid"]
                    self.selected_player_id = None if self.selected_player_id == pid else pid
                    return

        # World click: click a player on the map (not the UI panel)
        if hasattr(self, "_world_player_hitboxes"):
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
        # Chat typing controls (but do NOT block movement)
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
            # IMPORTANT: no return here, so movement keys still work

        # Movement always works (even if typing_chat is True)
        if symbol in (arcade.key.LEFT, arcade.key.A):
            self.directions["left"] = True
        if symbol in (arcade.key.RIGHT, arcade.key.D):
            self.directions["right"] = True
        if symbol in (arcade.key.UP, arcade.key.W):
            self.directions["up"] = True
        if symbol in (arcade.key.DOWN, arcade.key.S):
            self.directions["down"] = True

        # Toggle chat panel
        if symbol == arcade.key.C:
            if self.active_panel == "chat":
                self.active_panel = None
                self.typing_chat = False
            else:
                self.active_panel = "chat"
                self.typing_chat = True
            return

        # Skills
        if symbol == arcade.key.KEY_1:
            if self.cooldowns["life_boost"] <= 0:
                self.guy_hp = min(self.max_hp, self.guy_hp + 20)
                self.cooldowns["life_boost"] = self.COOLDOWN_MAX["life_boost"]
                if hasattr(self.window, "protocol") and self.window.protocol:
                    self.window.protocol.send_skill("life_boost")

        if symbol == arcade.key.KEY_2:
            if not self.is_speed_boosted and self.cooldowns["speed_boost"] <= 0:
                self.guy_speed = 650
                self.speed_boost_timer = 4.0
                self.is_speed_boosted = True
                self.cooldowns["speed_boost"] = self.COOLDOWN_MAX["speed_boost"]
                if hasattr(self.window, "protocol") and self.window.protocol:
                    self.window.protocol.send_skill("speed_boost")

        if symbol == arcade.key.KEY_3:
            if not self.shield_active and self.cooldowns["shield"] <= 0:
                self.shield_active = True
                self.shield_timer = 7.0
                self.cooldowns["shield"] = self.COOLDOWN_MAX["shield"]
                if hasattr(self.window, "protocol") and self.window.protocol:
                    self.window.protocol.send_skill("shield")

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

    # ---------- Update ----------
    def on_update(self, delta_time: float) -> None:
        self.monsters_pos = self.protocol.get_monsters()

        current_ids = set(self.monsters_pos.keys())
        existing_ids = set(self.monster_sprites.keys())

        for mid in (existing_ids - current_ids):
            sprite = self.monster_sprites.pop(mid)
            sprite.remove_from_sprite_lists()

        for mid, (x, y, direction) in self.monsters_pos.items():
            if mid not in self.monster_sprites:
                anim = self.anim_from_dir(direction)
                sprite = arcade.TextureAnimationSprite(animation=anim, scale=1)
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
        self.collision_ig.update()

        if self.directions["left"]:
            self.guy_x -= self.guy_speed * delta_time
        if self.directions["right"]:
            self.guy_x += self.guy_speed * delta_time
        if self.directions["up"]:
            self.guy_y += self.guy_speed * delta_time
        if self.directions["down"]:
            self.guy_y -= self.guy_speed * delta_time

        self.player_list.update_animation(delta_time)
        self.guy_sprite.position = self.guy_x, self.guy_y

        moving = any(self.directions.values())
        if moving:
            if self.directions["left"]:
                self.guy_sprite.animation = self.lAnimation
                self.last_direction = "left"
            elif self.directions["right"]:
                self.guy_sprite.animation = self.rAnimation
                self.last_direction = "right"
            elif self.directions["up"]:
                self.guy_sprite.animation = self.uAnimation
                self.last_direction = "up"
            elif self.directions["down"]:
                self.guy_sprite.animation = self.dAnimation
                self.last_direction = "down"
            self.guy_sprite.update_animation(delta_time)
        else:
            self.guy_sprite.current_frame = 0

        self.camera.position = self.guy_x, self.guy_y

        if self.shield_active:
            self.shield_timer -= delta_time
            if self.shield_timer <= 0:
                self.shield_active = False
                print("Shield is over.")

        if self.speed_boost_timer > 0:
            self.speed_boost_timer -= delta_time
            if self.speed_boost_timer <= 0:
                self.guy_speed = 275
                self.is_speed_boosted = False
                print("Speed Boost ended.")

        for skill in self.cooldowns:
            if self.cooldowns[skill] > 0:
                self.cooldowns[skill] -= delta_time
                if self.cooldowns[skill] < 0:
                    self.cooldowns[skill] = 0

    def add_item(self, item):
        for i in range(5):
            if inventory[i] is None:
                inventory[i] = item
                self.protocol.send_inventory_action(1, i, GameView.ITEM_IDS[item])
                return i
        return False

    def remove_item(self, slot):
        if 0 <= slot < 5 and inventory[slot] is not None:
            inventory[slot] = None
            self.protocol.send_inventory_action(2, slot)
            return True
        return False

    def replace_item(self, slot1, slot2):
        if 0 <= slot1 < 5 and 0 <= slot2 < 5:
            inventory[slot1], inventory[slot2] = inventory[slot2], inventory[slot1]
            self.protocol.send_inventory_action(action=3, slot1=slot1, slot2_or_item=slot2)
            return True
        return False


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
                await asyncio.sleep(0.01)
        except tk.TclError:
            pass

        window = arcade.Window(title="hapoel zona", fullscreen=False)
        window.protocol = protocol  # allow GameView to call protocol methods
        game_view = GameView(protocol)
        window.show_view(game_view)

        last_time = time.perf_counter()
        net_timer = 0.0

        while not window.has_exit:
            target_dt = 1 / 60
            current_time = time.perf_counter()
            dt = current_time - last_time
            last_time = current_time

            window.dispatch_events()
            game_view.on_update(dt)

            game_view.other_players_positions = protocol.get_players()

            # Move received chat messages into the UI list
            if hasattr(protocol, "inbox_chat") and protocol.inbox_chat:
                game_view.chat_lines.extend(protocol.inbox_chat)
                protocol.inbox_chat.clear()

            window.clear()
            game_view.on_draw()
            window.flip()

            # Send movement periodically (even if idle)
            net_timer += dt
            if net_timer >= 0.05:
                direction = game_view.get_direction()
                protocol.send_coordinates(
                    game_view.guy_sprite.center_x,
                    game_view.guy_sprite.center_y,
                    direction
                )
                net_timer = 0.0

            if game_view.send_chat_msg:
                protocol.send_chat(game_view.chat)
                game_view.send_chat_msg = False

            frame_time = time.perf_counter() - current_time
            sleep_time = target_dt - frame_time
            await asyncio.sleep(max(0, sleep_time))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass