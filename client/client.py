#from unittest import skip
import arcade
import asyncio
from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
import time
import tkinter as tk
import struct
#from pyglet.image import Animation

TITLE_FONT = ("Arial", 24, "bold")
player_id: int

def on_close():
    pass

def clear_window(window):
    for widget in window.winfo_children():
        widget.destroy()

def to_game_pressed():
    root.quit()  # exits the UI loop
    root.destroy()

def log_in_submit(self):
    # getting input from boxes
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
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)  # padding
    # creating labels input boxes and submit button
    tk.Label(root, text="SIGN UP", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="pick a Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="pick a password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="confirm password:").grid(row=6,column=1,padx=10,pady=10)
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
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)  # padding
    # creating labels input boxes and submit button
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
        self.players_positions = {}
        self.players = []
        self.monsters_pos = {}
        self.chat_all = None
        self.username = None
        self.player_id = None

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            msg = event.data.decode().split(" ")

            if msg[0] == "login":
                got_in = msg[1]
                if got_in == "True":
                    clear_window(root)
                    root.grid_columnconfigure(0, weight=1)
                    root.grid_columnconfigure(1, weight=1)
                    root.grid_columnconfigure(2, weight=1)
                    tk.Label(root).grid(row=1, column=1, pady=15)
                    tk.Label(
                        root,
                        text="LOGGED IN SUCCESSFULLY",
                        font=TITLE_FONT,
                        fg="green"
                    ).grid(row=0, column=1, pady=10)

                    to_game = tk.Button(root, text="to game", command=to_game_pressed, padx=20, pady=20)
                    to_game.grid(row=2, column=1)

                    global player_id
                    player_id = int(msg[2])
                    self.player_id = int(msg[2])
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
                    tk.Label(
                        root,
                        text="SIGNED UP SUCCESSFULLY",
                        font=TITLE_FONT,
                        fg="green"
                    ).grid(row=0, column=1, pady=10)

                    to_login = tk.Button(root, text="to log in", command=lambda: log_in_screen(self), padx=20, pady=20)
                    to_login.grid(row=2, column=1)
                else:
                    result = tk.Label(root)
                    result.grid(row=7, column=2, columnspan=5)
                    result.destroy()
                    result = tk.Label(
                        root,
                        text="username unavailable or password and confirmation do not match",
                        fg="red"
                    )
                    result.grid(row=7, column=2, columnspan=2)
                return

            elif msg[0] == "chat":
                joined = "".join(msg[1:])
                print(joined)
                return

            elif msg[0] == "monst_pos":
                monsters = event.data.decode().split(";")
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



            else:

                raw_players = event.data.decode().split(";")

                new_players_positions = {}

                for p in raw_players:

                    if not p.strip():
                        continue

                    parts = p.split()

                    if len(parts) != 5:
                        continue

                    pid_str, username, x_str, y_str, direction_str = parts

                    pid = int(pid_str)

                    x = int(x_str)

                    y = int(y_str)

                    direction = int(direction_str)

                    if direction == 1:

                        direction = "up"

                    elif direction == 2:

                        direction = "left"

                    elif direction == 3:

                        direction = "down"

                    else:

                        direction = "right"

                    # key = pid, value = (username, x, y, direction)

                    new_players_positions[pid] = (username, x, y, direction)

                self.players_positions = new_players_positions

                self.players = list(new_players_positions.keys())

                return

    def send_coordinates(self, x, y, direction):
        stream_id = self._quic.get_next_available_stream_id()
        if direction == "up":
            direction = 1
        elif direction =="left":
            direction = 2
        elif direction =="down":
            direction = 3
        else:
            direction = 4
        # Pack x, y, direction as binary
        packed_data = struct.pack("!HHB", int(x), int(y), int(direction))  # 2 bytes x, 2 bytes y, 1 byte direction
        # Prepend the ASCII "move " (5 bytes)
        msg = b"move " + packed_data
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_login(self,username,password):
        self.username = username
        stream_id = self._quic.get_next_available_stream_id()
        # concatenate the bytes directly, with a space separator for parsing
        msg = b"login " + username.encode('utf-8') + b" " + password.encode('utf-8')
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_signup(self, username, password, confirm_password):
        stream_id = self._quic.get_next_available_stream_id()
        msg = b"signup " + username.encode('utf-8') + b" " + password.encode('utf-8') + b" " + confirm_password.encode(
            'utf-8')
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_chat(self, chat):
        print("SENDING CHAT:", chat)
        stream_id = self._quic.get_next_available_stream_id()
        encoded = chat.encode("utf-8")
        packet = struct.pack("!4sH", b"chat", len(encoded)) + encoded
        self._quic.send_stream_data(stream_id, packet, end_stream=True)
        self.transmit()

    def get_players(self):
        return self.players_positions

    def get_monsters(self):
        return self.monsters_pos

class GameView(arcade.View):
    def __init__(self,protocol) -> None:
        super().__init__()
        self.protocol = protocol
        self.other_players_positions = {}
        self.other_sprites = {}
        self.player_list = arcade.SpriteList()
        self.guy_x = 1700
        self.guy_y = 2100
        self.chat = ""
        self.send_chat_msg = False
        self.guy_speed = 275
        self.directions = {"left": False, "right": False, "up": False, "down": False}
        self.hit_box_base_color = (0, 0, 0, 255)
        self.hit_box_coll_color = (255, 0, 0, 255)
        self.colliding = False
        self.collides_withplayer: arcade.Sprite | None = None
        self.monsters_list = arcade.SpriteList()
        self.monster_sprites = {}  # mid -> sprite
        self.monsters_pos = {}

        sheet1 = arcade.load_spritesheet("graphics/guysheet1.png")
        texture_list = sheet1.get_texture_grid(size=(128, 128), columns=4, count=16)

        # Define how fast the walk cycle should be (0.1 seconds per frame)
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

        self.chat_open = False
        self.inventory_open = False
        self.players_open = False

        self.active_panel = None  # "chat" / "inventory" / "players" / None

        # --- UI panel rectangles (fixed on screen coordinates) ---
        #
        self.chat_panel_rect = {
            "left": 20,
            "bottom": 90,
            "width": 420,
            "height": 260
        }

        self.inventory_panel_rect = {
            "left": 470,
            "bottom": 90,
            "width": 360,
            "height": 260
        }

        self.players_panel_rect = {
            "left": 860,
            "bottom": 90,
            "width": 380,
            "height": 400
        }

        self.chat_input = ""
        self.typing_chat = False

        self.chat_lines = []  # רשימת שורות אחרונות

        # --- Inventory (temporary data for UI test) ---
        self.inventory_items = [
            {"name": "Potion", "qty": 3},
            {"name": "Sword", "qty": 1},
            {"name": "Apple", "qty": 12},
        ]
        self.inventory_capacity = 20  # 20 slots (5x4)
        self.selected_inventory_index = None

        # --- Players panel state ---
        self.selected_player_id = None  # מי נבחר מהרשימה
        self._players_row_rects = []  # hitboxes של השורות ברשימה
        self.my_pid = getattr(self.protocol, "player_id", None)
        self.my_username = getattr(self.protocol, "username", None)
        # --- Inspect (selected player info card) ---
        self.inspect_rect = {"left": 20, "bottom": 240, "width": 320, "height": 110}





    def draw_ui(self):
        # HP למעלה (זמני)
        hp = 100
        arcade.draw_text(
            f"HP: {hp}",
            20,
            self.window.height - 40,
            arcade.color.WHITE,
            18
        )

        # כפתורים למטה
        self.draw_bottom_buttons()

        # --- Panels ---
        if self.active_panel == "chat":
            self._draw_panel_box(self.chat_panel_rect, "Chat")

            # הודעות אחרונות
            y = self.chat_panel_rect["bottom"] + self.chat_panel_rect["height"] - 55
            for line in self.chat_lines[-8:]:
                arcade.draw_text(line, self.chat_panel_rect["left"] + 12, y, arcade.color.WHITE, 12)
                y -= 18

            # שורת כתיבה בתחתית
            input_y = self.chat_panel_rect["bottom"] + 12
            arcade.draw_text(
                f"> {self.chat_input}" + ("|" if self.typing_chat else ""),
                self.chat_panel_rect["left"] + 12,
                input_y,
                arcade.color.LIGHT_GRAY,
                12
            )

        if self.active_panel == "inventory":
            self._draw_inventory_panel()

        if self.active_panel == "players":
            self._draw_players_panel()

        self._draw_inspect_card()

    def _draw_players_panel(self):
        # Panel frame
        rect = self.players_panel_rect
        self._draw_panel_box(rect, "Players")

        left = rect["left"]
        bottom = rect["bottom"]
        top = bottom + rect["height"]

        # Reset row hitboxes each draw
        self._players_row_rects = []

        arcade.draw_text(
            "Click a player to select",
            left + 12,
            top - 55,
            arcade.color.LIGHT_GRAY,
            12
        )

        # Show "me" (if known)
        if self.my_username and self.my_pid is not None:
            arcade.draw_text(
                f"You: {self.my_username} (id {self.my_pid})",
                left + 12,
                top - 80,
                arcade.color.YELLOW,
                12
            )

        row_h = 22

        # Build players list from server snapshot: (pid, x, y, direction)
        players = []
        for pid, data in self.other_players_positions.items():
            username, x, y_pos, direction = data

            if self.my_pid is not None and pid == self.my_pid:
                continue

            players.append((pid, username))

        # Stable ordering
        players.sort(key=lambda t: str(t[0]))

        # Online count (include me + others)
        id_total = 1 if (self.my_pid is not None) else 0
        arcade.draw_text(
            f"Online: {len(players) + id_total}",
            left + 12,
            top - 100,
            arcade.color.LIGHT_GRAY,
            12
        )

        # Start drawing rows below header lines
        start_y = top - 125

        # How many rows fit (tweak padding if needed)
        max_rows = int((rect["height"] - 150) / row_h)

        for i, (pid, username) in enumerate(players[:max_rows]):
            row_top = start_y - i * row_h
            row_bottom = row_top - row_h

            # Highlight selected row
            if self.selected_player_id == pid:
                arcade.draw_lrbt_rectangle_filled(
                    left + 10,
                    left + rect["width"] - 10,
                    row_bottom,
                    row_top,
                    (60, 60, 0, 180)
                )

            arcade.draw_text(
                f"{username} (id {pid})",
                left + 14,
                row_bottom + 4,
                arcade.color.WHITE,
                12
            )

            # Store hitbox for clicks
            self._players_row_rects.append({
                "pid": pid,
                "left": left + 10,
                "right": left + rect["width"] - 10,
                "bottom": row_bottom,
                "top": row_top
            })

        # Empty state
        if not players:
            arcade.draw_text(
                "(No other players online)",
                left + 14,
                top - 150,
                arcade.color.LIGHT_GRAY,
                12
            )

    def _draw_inspect_card(self):
        # If nothing selected, don't draw
        if self.selected_player_id is None:
            return

        r = self.inspect_rect
        left = r["left"]
        bottom = r["bottom"]
        right = left + r["width"]
        top = bottom + r["height"]

        # Background + border
        arcade.draw_lrbt_rectangle_filled(left, right, bottom, top, (0, 0, 0, 180))
        arcade.draw_lrbt_rectangle_outline(left, right, bottom, top, arcade.color.WHITE, 2)

        # Title
        arcade.draw_text("Selected Player", left + 12, top - 28, arcade.color.WHITE, 14)

        # Player ID (for now)
        arcade.draw_text(f"ID: {self.selected_player_id}", left + 12, top - 52, arcade.color.WHITE, 12)

        # Placeholder for future HP/username
        arcade.draw_text("HP: (not available yet)", left + 12, top - 72, arcade.color.LIGHT_GRAY, 12)

    def draw_bottom_buttons(self):
        # גובה הכפתורים מהתחתית
        bottom_y = 35
        start_x = self.window.width / 2 - 190  # מרכז בערך

        buttons = [("Chat", "chat"), ("Inventory", "inventory"), ("Players", "players")]

        self._ui_buttons = []

        x = start_x

        for label, key in buttons:
            w, h = 120, 35
            left = x
            right = x + w
            bottom = bottom_y
            top = bottom_y + h

            # רקע
            arcade.draw_lrbt_rectangle_filled(
                left=left,
                right=right,
                bottom=bottom,
                top=top,
                color=(0, 0, 0, 160)
            )

            # מסגרת אם פתוח
            if self.active_panel == key:
                arcade.draw_lrbt_rectangle_outline(
                    left=left,
                    right=right,
                    bottom=bottom,
                    top=top,
                    color=arcade.color.YELLOW,
                    border_width=2
                )

            arcade.draw_text(
                label,
                left + 20,
                bottom + 10,
                arcade.color.WHITE,
                14
            )

            self._ui_buttons.append({
                "key": key,
                "left": left,
                "right": right,
                "bottom": bottom,
                "top": top
            })

            x += w + 20

    def _draw_panel_box(self, rect: dict, title: str):
        """
        מצייר פאנל בסיסי: רקע + מסגרת + כותרת.
        rect הוא dict עם left/bottom/width/height.
        """
        left = rect["left"]
        bottom = rect["bottom"]
        right = left + rect["width"]
        top = bottom + rect["height"]

        # רקע
        arcade.draw_lrbt_rectangle_filled(
            left=left,
            right=right,
            bottom=bottom,
            top=top,
            color=(0, 0, 0, 180)  # שחור שקוף-למחצה
        )

        # מסגרת
        arcade.draw_lrbt_rectangle_outline(
            left=left,
            right=right,
            bottom=bottom,
            top=top,
            color=arcade.color.WHITE,
            border_width=2
        )

        # כותרת
        arcade.draw_text(
            title,
            left + 12,
            top - 28,
            arcade.color.WHITE,
            14
        )

    def _draw_inventory_panel(self):
        rect = self.inventory_panel_rect
        left = rect["left"]
        bottom = rect["bottom"]
        width = rect["width"]
        height = rect["height"]
        right = left + width
        top = bottom + height

        # Draw panel frame
        self._draw_panel_box(rect, "Inventory")

        # Grid settings
        cols = 5
        rows = 4
        slot_size = 60
        padding = 10

        grid_left = left + 12
        grid_top = top - 45

        # Build slots list with fixed capacity
        slots = [None] * self.inventory_capacity
        for i, item in enumerate(self.inventory_items):
            if i < len(slots):
                slots[i] = item

        # store slot rects for click detection
        self._inventory_slot_rects = []

        idx = 0
        for r in range(rows):
            for c in range(cols):
                slot_left = grid_left + c * (slot_size + padding)
                slot_top = grid_top - r * (slot_size + padding)
                slot_right = slot_left + slot_size
                slot_bottom = slot_top - slot_size

                # slot background
                arcade.draw_lrbt_rectangle_filled(
                    slot_left, slot_right, slot_bottom, slot_top,
                    (30, 30, 30, 200)
                )

                # outline (yellow if selected)
                outline_color = arcade.color.YELLOW if self.selected_inventory_index == idx else arcade.color.WHITE
                arcade.draw_lrbt_rectangle_outline(
                    slot_left, slot_right, slot_bottom, slot_top,
                    outline_color, 2
                )

                # item text
                item = slots[idx]
                if item:
                    arcade.draw_text(
                        item["name"],
                        slot_left + 6,
                        slot_bottom + 24,
                        arcade.color.WHITE,
                        10,
                        width=slot_size - 12
                    )
                    arcade.draw_text(
                        f'x{item["qty"]}',
                        slot_left + 6,
                        slot_bottom + 6,
                        arcade.color.LIGHT_GRAY,
                        10
                    )

                self._inventory_slot_rects.append({
                    "idx": idx,
                    "left": slot_left,
                    "right": slot_right,
                    "bottom": slot_bottom,
                    "top": slot_top
                })

                idx += 1

    def on_draw(self) -> None:
        # --- WORLD (moves with camera) ---
        self.camera.use()
        self.clear((255, 255, 255))
        self.overworld_map.sprite_lists["Ground"].draw()
        self.overworld_map.sprite_lists["Objects"].draw()

        # Initialize storage for other player sprites if it doesn't exist
        if not hasattr(self, "other_sprites"):
            self.other_sprites = {}

        for pid, (username, x, y, direction) in self.other_players_positions.items():
            if pid == self.my_pid:
                continue # skip yourself

            # --- PART 1: choose animation by direction ---
            if direction == "left":
                anim = self.lAnimation
            elif direction == "right":
                anim = self.rAnimation
            elif direction == "up":
                anim = self.uAnimation
            elif direction == "down":
                anim = self.dAnimation
            else:
                anim = None

            # Create sprite if not exists
            if pid not in self.other_sprites:
                starting_anim = anim if anim else self.dAnimation
                sprite = arcade.TextureAnimationSprite(animation=starting_anim, scale=1)
                self.other_sprites[pid] = {"sprite": sprite}
                self.player_list.append(sprite)

            sprite = self.other_sprites[pid]["sprite"]

            # Switch animation when direction changes
            if anim and sprite.animation != anim:
                sprite.animation = anim

            # Update position + animation
            if sprite.position != (x, y):
                sprite.position = (x, y)
                sprite.update_animation(0.01)
            else:
                sprite.current_frame = 0

        print("player_list size:", len(self.player_list))
        print("other_sprites keys:", list(self.other_sprites.keys()))
        # draw world entities
        self.monsters_list.draw()
        self.player_list.draw()

        # --- UI (fixed on screen, not moving with world) ---
        self.ui_camera.use()
        self.draw_ui()

    def on_mouse_press(self, x, y, button, modifiers):
        # האם לחצו על אחד מכפתורי ה-UI?
        # draw_bottom_buttons יוצר self._ui_buttons בכל ציור, אז אם עדיין אין - נצא
        if hasattr(self, "_ui_buttons"):
            for b in self._ui_buttons:
                if b["left"] <= x <= b["right"] and b["bottom"] <= y <= b["top"]:
                    # לחיצה על כפתור
                    key = b["key"]

                    # Toggle: אם אותו פאנל פתוח - נסגור, אחרת נפתח אותו
                    if self.active_panel == key:
                        self.active_panel = None
                        if key == "chat":
                            self.typing_chat = False
                    else:
                        self.active_panel = key
                        if key == "chat":
                            self.typing_chat = True

                    return  # חשוב! לא להעביר את הקליק לעולם המשחק

        # קליק על סלוטים של אינבנטורי (רק אם הפאנל פתוח)
        if self.active_panel == "inventory" and hasattr(self, "_inventory_slot_rects"):
            for s in self._inventory_slot_rects:
                if s["left"] <= x <= s["right"] and s["bottom"] <= y <= s["top"]:
                    self.selected_inventory_index = s["idx"]
                    return

        # Players row click
        if self.active_panel == "players" and hasattr(self, "_players_row_rects"):
            for r in self._players_row_rects:
                if r["left"] <= x <= r["right"] and r["bottom"] <= y <= r["top"]:
                    self.selected_player_id = r["pid"]
                    return

        # אם לא לחצנו על UI - כאן זה קליק בעולם המשחק (בעתיד: קליק על שחקן)
        # כרגע נשאיר כמו placeholder
        # print("World click", x, y)
        pass

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        # --- אם אנחנו מקלידים בצ'אט: המקלדת שייכת לצ'אט, לא למשחק ---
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
                    # זה החיבור למערכת הקיימת שלכם ב-main()
                    self.chat = msg
                    self.send_chat_msg = True

                    # Echo מקומי כדי לראות מיד על המסך
                    self.chat_lines.append(f"You: {msg}")

                self.chat_input = ""
                return

            # אם זה מקש אחר בזמן כתיבה - לא עושים כאן כלום;
            # התווים עצמם ייכנסו דרך on_text()
            return

        # --- לא במצב כתיבה: מקשים שולטים במשחק (תנועה וכו') ---
        if symbol in (arcade.key.LEFT, arcade.key.A):
            self.directions["left"] = True
        if symbol in (arcade.key.RIGHT, arcade.key.D):
            self.directions["right"] = True
        if symbol in (arcade.key.UP, arcade.key.W):
            self.directions["up"] = True
        if symbol in (arcade.key.DOWN, arcade.key.S):
            self.directions["down"] = True

        # C פותח/סוגר צ'אט ומדליק מצב כתיבה
        if symbol == arcade.key.C:
            if self.active_panel == "chat":
                self.active_panel = None
                self.typing_chat = False
            else:
                self.active_panel = "chat"
                self.typing_chat = True
            return

    def on_key_release(self, symbol: int, modifiers: int) -> None:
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
        if symbol in (arcade.key.LEFT, arcade.key.A):
            self.directions["left"] = False
        if symbol in (arcade.key.RIGHT, arcade.key.D):
            self.directions["right"] = False
        if symbol in (arcade.key.UP, arcade.key.W):
            self.directions["up"] = False
        if symbol in (arcade.key.DOWN, arcade.key.S):
            self.directions["down"] = False

    def on_text(self, text: str):
        # מקבלים תווים שהמשתמש מקליד (אותיות/מספרים/רווח)
        if not self.typing_chat:
            return

        # Enter מטופל ב-on_key_press
        if text in ("\r", "\n"):
            return

        if len(self.chat_input) < 120:
            self.chat_input += text

    def anim_from_dir(self, direction):
        if direction == "left":
            return self.lAnimation
        elif direction == "right":
            return self.rAnimation
        elif direction == "up":
            return self.uAnimation
        else:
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

    def on_update(self, delta_time: float) -> None:
        self.monsters_pos = self.protocol.get_monsters()
        # --- SYNC MONSTER SPRITES ---
        current_ids = set(self.monsters_pos.keys())
        existing_ids = set(self.monster_sprites.keys())

        # Remove monsters that disappeared
        for mid in (existing_ids - current_ids):
            sprite = self.monster_sprites.pop(mid)
            sprite.remove_from_sprite_lists()

        # Add/update monsters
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

        # keep animations advancing
        self.monsters_list.update_animation(delta_time)

        self.collision_ig.update()

        # Movement logic
        if self.directions['left']: self.guy_x -= self.guy_speed * delta_time
        if self.directions['right']: self.guy_x += self.guy_speed * delta_time
        if self.directions['up']: self.guy_y += self.guy_speed * delta_time
        if self.directions['down']: self.guy_y -= self.guy_speed * delta_time

        # Update player list animations
        self.player_list.update_animation(delta_time)  # Ensure we are updating the animations

        self.guy_sprite.position = self.guy_x, self.guy_y

        moving = any(self.directions.values())

        # Here we control the animation states
        if moving:
            new_animation = None
            if self.directions["left"]:
                new_animation = self.lAnimation
                self.last_direction = "left"
            elif self.directions["right"]:
                new_animation = self.rAnimation
                self.last_direction = "right"
            elif self.directions["up"]:
                new_animation = self.uAnimation
                self.last_direction = "up"
            elif self.directions["down"]:
                new_animation = self.dAnimation
                self.last_direction = "down"

            # Check if we need to change to a new animation
            if new_animation and self.guy_sprite.animation != new_animation:
                self.guy_sprite.animation = new_animation

            # Advance the frame while moving
            self.guy_sprite.update_animation(delta_time)
        else:
            # Idle logic: immediately set frame to idle
            self.guy_sprite.current_frame = 0  # Reset frame to the idle state for the last direction
            # Optional: Reset sprite animation based on your desired idle frame behavior
            if self.last_direction == "left":
                self.guy_sprite.animation = self.lAnimation
            elif self.last_direction == "right":
                self.guy_sprite.animation = self.rAnimation
            elif self.last_direction == "up":
                self.guy_sprite.animation = self.uAnimation
            elif self.last_direction == "down":
                self.guy_sprite.animation = self.dAnimation

        self.camera.position = self.guy_x, self.guy_y

        # אם השחקן הנבחר כבר לא נמצא ברשימה - בטל את הבחירה
        if self.selected_player_id is not None:
            still_exists = any(data[0] == self.selected_player_id for data in self.other_players_positions.values())
            if not still_exists:
                self.selected_player_id = None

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

            # Get latest positions from server
            game_view.other_players_positions = protocol.get_players()
            print("PLAYERS FROM SERVER:", game_view.other_players_positions)

            window.clear()
            # 1. We pass 'dt' to the draw function
            game_view.on_draw()
            window.flip()

            # --- NETWORKING & MOVEMENT LINE ---
            net_timer += dt
            moving = any(game_view.directions.values())

            # Send at least once, and then periodically (even if idle)
            if net_timer >= 0.05:
                direction = game_view.get_direction()  # or game_view.last_direction if you use that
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
            if sleep_time > 0:
                await asyncio.sleep(sleep_time)
            else:
                await asyncio.sleep(0)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass