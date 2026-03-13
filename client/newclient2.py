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

def on_close():
    pass

def clear_window(window):
    for widget in window.winfo_children():
        widget.destroy()

def to_game_pressed():
    root.quit()  # exits the UI loop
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
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)  # padding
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
    tk.Label(root).grid(row=0, column=0, padx=30, pady=20)  # padding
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
        self.mirror_protocol = None
        self.primary_protocol = self
        self.game_view = None

    def quic_event_received(self, event):
        try:
            if isinstance(event, StreamDataReceived):
                if event.data == b"":
                    return
                raw = event.data.decode().strip()

                if raw.startswith("mirror_to"):
                    parts = raw.split()
                    new_port = int(parts[1])
                    asyncio.create_task(self.add_mirror(new_port))
                    if self.game_view:
                        self.game_view.load_neighbor_zone(new_port)
                    return

                elif raw.startswith("connect_to"):
                    parts = raw.split()
                    new_port = int(parts[1])
                    asyncio.create_task(self.reconnect(new_port))
                    return

                elif raw.startswith("drop_mirror"):
                    if self.mirror_protocol:
                        asyncio.create_task(self.mirror_protocol._quic.close())
                        self.mirror_protocol = None
                    if self.game_view:
                        self.game_view.drop_neighbor_zone()
                    return

                msg = event.data.decode().split(" ")

                if msg[0] == "login":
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
                    else:
                        result = tk.Label(root)
                        result.grid(row=7, column=2, columnspan=5)
                        result.destroy()
                        result = tk.Label(root, text="username unavailable or password and confirmation do not match", fg="red")
                        result.grid(row=7, column=2, columnspan=2)
                    return

                elif msg[0] == "chat":
                    data = msg[1:]
                    joined = "".join(data)
                    print(joined)
                    print("ads")
                    return

                elif msg[0] == "monst_pos":
                    monsters = event.data.decode().split(";")
                    monsters.pop(0)  # gets monst_pos out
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
                        if len(parts) != 4:
                            continue
                        pid, x, y, direction = p.split()
                        pid = int(pid)
                        x = int(x)
                        y = int(y)
                        direction = int(direction)
                        if direction == 1:
                            direction = "up"
                        elif direction == 2:
                            direction = "left"
                        elif direction == 3:
                            direction = "down"
                        else:
                            direction = "right"
                        new_players_positions[pid] = (pid, x, y, direction)
                    self.players_positions = new_players_positions
                    self.players = list(new_players_positions.keys())
                    return
        except Exception as e:
            import traceback
            print(f"[CLIENT] CRASH in quic_event_received: {e}")
            traceback.print_exc()

    async def add_mirror(self, port):
        config = QuicConfiguration(is_client=True)
        config.verify_mode = False
        connection_manager = connect(
            "127.0.0.1", port,
            configuration=config,
            create_protocol=GameClient
        )
        protocol = await connection_manager.__aenter__()
        self.mirror_protocol = protocol
        protocol.game_view = self.game_view
        protocol.send_login(self.username, self.password)

    async def reconnect(self, new_port):
        await asyncio.sleep(0.1)

        config = QuicConfiguration(is_client=True)
        config.verify_mode = False
        connection_manager = connect(
            "127.0.0.1", new_port,
            configuration=config,
            create_protocol=GameClient
        )
        protocol = await connection_manager.__aenter__()
        if self.game_view:
            self.game_view.protocol = protocol
            protocol.game_view = self.game_view
            self.game_view.load_zone(new_port)
        self._quic.close()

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
        packed_data = struct.pack("!IIB", int(x), int(y), int(direction))
        msg = b"move " + packed_data
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_login(self, username, password):
        self.username = username
        self.password = password
        stream_id = self._quic.get_next_available_stream_id()
        msg = b"login " + username.encode('utf-8') + b" " + password.encode('utf-8')
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_signup(self, username, password, confirm_password):
        stream_id = self._quic.get_next_available_stream_id()
        msg = b"signup " + username.encode('utf-8') + b" " + password.encode('utf-8') + b" " + confirm_password.encode('utf-8')
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_chat(self, chat):
        print("SENDING CHAT:", chat)
        stream_id = self._quic.get_next_available_stream_id()
        encoded = chat.encode("utf-8")
        packet = struct.pack("!4sH", b"chat", len(encoded)) + encoded
        self._quic.send_stream_data(stream_id, packet, end_stream=True)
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


# Zone map definitions
ZONE_MAPS = {
    9999: "graphics/map2/zone_topleft.tmx",
    9998: "graphics/map2/zone_topright.tmx",
    9997: "graphics/map2/zone_bottomleft.tmx",
    9996: "graphics/map2/zone_bottomright.tmx",
}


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
        self.other_players_positions = {}
        self.other_sprites = {}
        self.player_list = arcade.SpriteList()
        self.guy_x = 1700
        self.guy_y = 2100
        self.chat = ""
        self.send_chat_msg = False
        self.guy_speed = 275
        self.guy_hp = 100
        self.max_hp = 100
        self.speed_boost_timer = 0
        self.is_speed_boosted = False
        self.shield_active = False
        self.shield_timer = 0.0
        self.cooldowns = {
            "speed_boost": 0.0,
            "life_boost": 0.0,
            "shield": 0.0
        }
        self.COOLDOWN_MAX = {
            "speed_boost": 10.0,
            "life_boost": 15.0,
            "shield": 12.0
        }
        self.directions = {"left": False, "right": False, "up": False, "down": False}
        self.hit_box_base_color = (0, 0, 0, 255)
        self.hit_box_coll_color = (255, 0, 0, 255)
        self.colliding = False
        self.collides_withplayer: arcade.Sprite | None = None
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

        self.current_zone = 9999
        self.overworld_map = arcade.load_tilemap(ZONE_MAPS[self.current_zone], scaling=4, use_spatial_hash=True)
        objects = self.overworld_map.sprite_lists["collitions"]
        self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=objects)
        self.neighbor_map = None

        self.camera = arcade.camera.Camera2D()
        self.last_direction = "down"

        self.SCREEN_W = 800
        self.SCREEN_H = 600

    def load_zone(self, port):
        self.current_zone = port
        self.overworld_map = arcade.load_tilemap(ZONE_MAPS[port], scaling=4, use_spatial_hash=True)
        objects = self.overworld_map.sprite_lists["collitions"]
        self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=objects)
        self.neighbor_map = None
        print(f"Loaded zone for server {port}")

    def load_neighbor_zone(self, port):
        if port in ZONE_MAPS:
            self.neighbor_map = arcade.load_tilemap(ZONE_MAPS[port], scaling=4, use_spatial_hash=True)
            print(f"Loaded neighbor zone {port}")

    def drop_neighbor_zone(self):
        self.neighbor_map = None
        print("Dropped neighbor zone")

    def on_draw(self) -> None:
        self.camera.use()
        self.clear((255, 255, 255))

        self.overworld_map.sprite_lists["ground"].draw()
        self.overworld_map.sprite_lists["collitions"].draw()

        if self.neighbor_map:
            self.neighbor_map.sprite_lists["ground"].draw()
            self.neighbor_map.sprite_lists["collitions"].draw()

        if not hasattr(self, "other_sprites"):
            self.other_sprites = {}

        for key, (pid, x, y, direction) in self.other_players_positions.items():
            if pid == player_id:
                continue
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

            if pid not in self.other_sprites:
                starting_anim = anim if anim else self.dAnimation
                sprite = arcade.TextureAnimationSprite(animation=starting_anim, scale=1)
                self.other_sprites[pid] = {"sprite": sprite, "animation": starting_anim}
                self.player_list.append(sprite)

            sprite_info = self.other_sprites[pid]

            if anim and sprite_info["sprite"].animation != anim:
                sprite_info["sprite"].animation = anim

            if sprite_info["sprite"].position != (x, y):
                sprite_info["sprite"].position = x, y
                sprite_info["sprite"].update_animation(0.01)
            else:
                sprite_info["sprite"].current_frame = 0

        self.monsters_list.draw()
        self.player_list.draw()

        if self.shield_active:
            arcade.draw_circle_outline(self.guy_x, self.guy_y, 75, arcade.color.CYAN, 3)
            arcade.draw_circle_filled(self.guy_x, self.guy_y, 75, (0, 255, 255, 60))

        arcade.draw_text(
            f"HP: {self.guy_hp}",
            self.guy_x,
            self.guy_y + 60,
            arcade.color.RED,
            font_size=12,
            anchor_x="center"
        )

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        if symbol in (arcade.key.LEFT, arcade.key.A):
            self.directions["left"] = True
        if symbol in (arcade.key.RIGHT, arcade.key.D):
            self.directions["right"] = True
        if symbol in (arcade.key.UP, arcade.key.W):
            self.directions["up"] = True
        if symbol in (arcade.key.DOWN, arcade.key.S):
            self.directions["down"] = True
        if symbol == arcade.key.C:
            self.chat = input("")
            self.send_chat_msg = True

        if symbol == arcade.key.KEY_1:
            if self.cooldowns["life_boost"] <= 0:
                self.guy_hp = min(100, self.guy_hp + 20)
                print(f"Used Life Boost! HP: {self.guy_hp}")
                self.cooldowns["life_boost"] = self.COOLDOWN_MAX["life_boost"]
                if hasattr(self.window, 'protocol') and self.window.protocol:
                    self.window.protocol.send_skill("life_boost")

        if symbol == arcade.key.KEY_2:
            if not self.is_speed_boosted and self.cooldowns["speed_boost"] <= 0:
                self.guy_speed = 650
                self.speed_boost_timer = 4.0
                self.is_speed_boosted = True
                self.cooldowns["speed_boost"] = self.COOLDOWN_MAX["speed_boost"]
                print("Speed Boost is on")
                if hasattr(self.window, 'protocol') and self.window.protocol:
                    self.window.protocol.send_skill("speed_boost")

        if symbol == arcade.key.KEY_3:
            if not self.shield_active and self.cooldowns["shield"] <= 0:
                self.shield_active = True
                self.shield_timer = 7.0
                self.cooldowns["shield"] = self.COOLDOWN_MAX["shield"]
                print("Shield Activated!")
                if hasattr(self.window, 'protocol') and self.window.protocol:
                    self.window.protocol.send_skill("shield")

    def on_key_release(self, symbol: int, modifiers: int) -> None:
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

        if self.directions['left']:  self.guy_x -= self.guy_speed * delta_time
        if self.directions['right']: self.guy_x += self.guy_speed * delta_time
        if self.directions['up']:    self.guy_y += self.guy_speed * delta_time
        if self.directions['down']:  self.guy_y -= self.guy_speed * delta_time

        self.player_list.update_animation(delta_time)
        self.guy_sprite.position = self.guy_x, self.guy_y

        moving = any(self.directions.values())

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

            if new_animation and self.guy_sprite.animation != new_animation:
                self.guy_sprite.animation = new_animation
            self.guy_sprite.update_animation(delta_time)
        else:
            self.guy_sprite.current_frame = 0
            if self.last_direction == "left":
                self.guy_sprite.animation = self.lAnimation
            elif self.last_direction == "right":
                self.guy_sprite.animation = self.rAnimation
            elif self.last_direction == "up":
                self.guy_sprite.animation = self.uAnimation
            elif self.last_direction == "down":
                self.guy_sprite.animation = self.dAnimation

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
    config.idle_timeout = 3600.0  # prevent disconnect during slow tilemap loading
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

        window = arcade.Window(title="tamar hamalca", fullscreen=False)
        game_view = GameView(protocol)
        protocol.game_view = game_view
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

            game_view.other_players_positions = game_view.protocol.get_players()

            window.clear()
            game_view.on_draw()
            window.flip()

            net_timer += dt
            moving = any(game_view.directions.values())
            if net_timer >= 0.05 and moving:
                direction = game_view.get_direction()
                game_view.protocol.send_coordinates(
                    game_view.guy_sprite.center_x,
                    game_view.guy_sprite.center_y,
                    direction
                )
                if game_view.protocol.mirror_protocol:
                    game_view.protocol.mirror_protocol.send_coordinates(
                        game_view.guy_sprite.center_x,
                        game_view.guy_sprite.center_y,
                        direction
                    )
                net_timer = 0.0

            if game_view.send_chat_msg:
                game_view.protocol.send_chat(game_view.chat)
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