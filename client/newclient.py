# Fix macOS crash when switching windows
import os

try:
    os.environ["NSDocumentRevisionsDebugMode"] = "NO"
    os.environ["PYTHONAPPKIT_DISABLE_STATE_RESTORATION"] = "YES"
    os.environ["ApplePersistenceIgnoreState"] = "YES"
    os.environ["NSQuitAlwaysKeepsWindows"] = "NO"
except Exception:
    pass

import arcade
import asyncio
import signal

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

# Import client-side TMX parser
from tmx_parser import ClientTMXParser

TITLE_FONT = ("Arial", 24, "bold")
player_id: int

inventory = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0}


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


def log_in_submit(self):
    username = username_box.get()
    password = password_box.get()
    self.send_login(username, password)


def sign_up_submit(self):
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

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            data = event.data

            # --- BINARY STATE PACKET (0x01) ---
            if data[0:1] == b"\x01":
                try:
                    self._parse_state_packet(data)
                except struct.error:
                    pass
                return

            # Text-based messages
            try:
                raw = data.decode()
            except UnicodeDecodeError:
                return

            msg = raw.split(" ")

            # --- LB commands ---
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

            # --- LOGIN/SIGNUP ---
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
                    tk.Label(root, text="LOGGED IN SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(row=0, column=1,
                                                                                                    pady=10)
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
                    tk.Label(root, text="SIGNED UP SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(row=0, column=1,
                                                                                                    pady=10)
                    to_login = tk.Button(root, text="to log in", command=lambda: log_in_screen(self), padx=20, pady=20)
                    to_login.grid(row=2, column=1)
                return

            elif msg[0] == "chat":
                print("".join(msg[1:]))
                return

    def _parse_state_packet(self, data: bytes):
        DIR = {1: "up", 2: "left", 3: "down", 4: "right"}
        EQUIP = {0: None, 1: "gun", 2: "sword"}
        offset = 1

        # Players
        player_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_positions = {}
        for _ in range(player_count):
            pid, x, y, direction, equipped = struct.unpack_from("!IIIBB", data, offset)
            offset += 14
            new_positions[pid] = (pid, x, y, DIR.get(direction, "down"), EQUIP.get(equipped))
        self.players_positions = new_positions
        self.players = list(new_positions.keys())

        # Bullets
        bullet_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_bullets = {}
        for _ in range(bullet_count):
            bid, pid, x, y, direction = struct.unpack_from("!IIIIB", data, offset)
            offset += 13
            new_bullets[bid] = (pid, x, y, direction)
        self.server_bullets = new_bullets

        # Sword swings
        sword_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_swords = {}
        for _ in range(sword_count):
            sid, pid, direction = struct.unpack_from("!IIB", data, offset)
            offset += 9
            new_swords[pid] = DIR.get(direction, "down")
        self.server_sword_swings = new_swords

        # Monsters
        monster_count = struct.unpack_from("!H", data, offset)[0]
        offset += 2
        new_monsters = {}
        for _ in range(monster_count):
            mid, x, y, direction = struct.unpack_from("!IffB", data, offset)
            offset += 13
            new_monsters[mid] = (x, y, DIR.get(direction, "down"))
        self.monsters_pos = new_monsters

    async def add_mirror(self, port):
        config = QuicConfiguration(is_client=True)
        config.verify_mode = False
        config.idle_timeout = 3600.0
        connection_manager = connect("127.0.0.1", port, configuration=config, create_protocol=GameClient)
        protocol = await connection_manager.__aenter__()
        self.mirror_protocol = protocol
        protocol.game_view = self.game_view
        protocol.send_login(self.username, self.password)

    async def reconnect(self, new_port):
        await asyncio.sleep(0.1)
        config = QuicConfiguration(is_client=True)
        config.verify_mode = False
        config.idle_timeout = 3600.0
        connection_manager = connect("127.0.0.1", new_port, configuration=config, create_protocol=GameClient)
        protocol = await connection_manager.__aenter__()
        if self.game_view:
            self.game_view.protocol = protocol
            protocol.game_view = self.game_view
            protocol.username = self.username
            protocol.password = self.password
            stream_id = protocol._quic.get_next_available_stream_id()
            msg = f"login {self.username} {self.password}".encode()
            print(f"[RECONNECT] Logging in to {new_port}")
            protocol._quic.send_stream_data(stream_id, msg, end_stream=False)
            protocol.transmit()

            self.game_view.guy_x = 1700
            self.game_view.guy_y = 2100
            self.game_view.guy_sprite.position = (1700, 2100)
            print(f"[RECONNECT] Reset position to spawn (1700, 2100)")

            # Clear map and reload chunks
            self.game_view.loaded_chunks.clear()
            self.game_view.chunk_sprites.clear()
            self.game_view.sprite_list_ground.clear()
            self.game_view.sprite_list_obstacles.clear()
            self.game_view.sprite_list_water.clear()
            self.game_view._load_visible_chunks()

        self._quic.close()

    def send_coordinates(self, x, y, direction, equipped):
        stream_id = self._quic.get_next_available_stream_id()
        dir_int = {"up": 1, "left": 2, "down": 3, "right": 4}.get(direction, 4)
        equipped_int = 2 if equipped == "sword" else (1 if equipped else 0)

        # Clamp coordinates to valid range (0 to 4,294,967,295 for unsigned int)
        # Also clamp to world bounds
        WORLD_WIDTH = 4800 * 16 * 4
        WORLD_HEIGHT = 2700 * 16 * 4
        x = max(0, min(int(x), WORLD_WIDTH))
        y = max(0, min(int(y), WORLD_HEIGHT))

        packed_data = struct.pack("!IIBB", x, y, dir_int, equipped_int)
        self._quic.send_stream_data(stream_id, b"move " + packed_data, end_stream=True)
        self.transmit()

    def send_login(self, username, password):
        self.username = username
        self.password = password
        stream_id = self._quic.get_next_available_stream_id()
        self._quic.send_stream_data(stream_id, b"login " + username.encode() + b" " + password.encode(),
                                    end_stream=True)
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

    def get_players(self):
        return self.players_positions

    def get_bullets(self):
        return self.server_bullets

    def get_sword_swings(self):
        return self.server_sword_swings

    def get_monsters(self):
        return self.monsters_pos


class GameView(arcade.View):
    ITEM_IDS = {"sword": 1, "shield": 2, "potion": 3, "bow": 4, "arrow": 5, "helmet": 6}

    def __init__(self, protocol) -> None:
        super().__init__()
        self.protocol = protocol

        # ── CLIENT-SIDE MAP LOADING ──────────────────────────────────────
        print("[MAP] Loading TMX file locally...")
        client_dir = os.path.dirname(os.path.abspath(__file__))

        # Try to find TMX file
        possible_paths = [
            os.path.join(client_dir, "graphics", "map2", "zone_topleft.tmx"),
            os.path.join(client_dir, "graphics", "zone_topleft.tmx"),
            os.path.join(os.path.dirname(client_dir), "graphics", "map2", "zone_topleft.tmx"),
        ]

        tmx_path = None
        for path in possible_paths:
            if os.path.exists(path):
                tmx_path = path
                break

        if not tmx_path:
            raise FileNotFoundError(f"Could not find zone_topleft.tmx in: {possible_paths}")

        self.tmx_parser = ClientTMXParser(tmx_path)
        print(f"[MAP] ✓ Loaded TMX locally from {tmx_path}")

        # Chunk management with proper tracking
        self.CHUNK_SIZE = 16
        self.loaded_chunks = set()  # Track which chunks are loaded
        self.chunk_sprites = {}  # {chunk_key: [sprite1, sprite2, ...]}
        self.sprite_list_ground = arcade.SpriteList()
        self.sprite_list_obstacles = arcade.SpriteList()
        self.sprite_list_water = arcade.SpriteList()
        self.texture_cache = {}
        # ──────────────────────────────────────────────────────────────────

        self.other_players_positions = {}
        self.other_sprites = {}
        self.player_list = arcade.SpriteList()

        self.bullet_list = arcade.SpriteList()
        self.gun_list = arcade.SpriteList()
        self.gun_equipped = False

        self.other_bullet_sprites = {}
        self.other_bullet_list = arcade.SpriteList()

        # Gun textures
        self.gun_textures = {
            "up": arcade.load_texture("graphics/gun/gunUP.png"),
            "down": arcade.load_texture("graphics/gun/gunDOWN.png"),
            "left": arcade.load_texture("graphics/gun/gunLEFT.png"),
            "right": arcade.load_texture("graphics/gun/gunRIGHT.png"),
        }
        self.gun_sprite = arcade.Sprite(scale=0.3)
        self.gun_sprite.texture = self.gun_textures["down"]
        self.gun_list.append(self.gun_sprite)

        self.other_gun_sprites = {}
        self.other_gun_list = arcade.SpriteList()

        # Sword textures
        self.sword_equipped = False
        self.sword_textures = {
            "up": arcade.load_texture("graphics/sword/swordUP.png"),
            "down": arcade.load_texture("graphics/sword/swordDOWN.png"),
            "left": arcade.load_texture("graphics/sword/swordLEFT.png"),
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
        self.other_sword_swings = {}

        # Player stats
        self.guy_hp = 100
        self.max_hp = 100
        self.speed_boost_timer = 0
        self.is_speed_boosted = False
        self.shield_active = False
        self.shield_timer = 0.0
        self.cooldowns = {"speed_boost": 0.0, "life_boost": 0.0, "shield": 0.0}
        self.COOLDOWN_MAX = {"speed_boost": 10.0, "life_boost": 15.0, "shield": 12.0}

        # Monsters
        self.monsters_list = arcade.SpriteList()
        self.monster_sprites = {}
        self.monsters_pos = {}

        self.guy_x = 1700
        self.guy_y = 2100
        self.chat = ""
        self.send_chat_msg = False
        self.guy_speed = 5
        self.directions = {"left": False, "right": False, "up": False, "down": False}

        # Animations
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

        # Collision (will be rebuilt as chunks load)
        self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=self.sprite_list_obstacles)

        self.camera = arcade.camera.Camera2D()
        self.last_direction = "down"

        # Load initial chunks
        self._load_visible_chunks()

    # ──────────────────────────────────────────────────────────────────────
    # CLIENT-SIDE CHUNK LOADING
    # ──────────────────────────────────────────────────────────────────────
    def _get_chunk_key(self, world_x, world_y):
        """Convert world position to chunk coordinates"""
        TILE_SIZE = 16
        TILE_SCALE = 4
        tile_x = int(world_x // (TILE_SIZE * TILE_SCALE))
        tile_y = int(world_y // (TILE_SIZE * TILE_SCALE))
        chunk_x = int(tile_x // self.CHUNK_SIZE)
        chunk_y = int(tile_y // self.CHUNK_SIZE)
        return (chunk_x, chunk_y)

    def _load_visible_chunks(self):
        """Load all chunks visible around player and unload distant ones"""
        cx, cy = self._get_chunk_key(self.guy_x, self.guy_y)

        # Track which chunks should be loaded
        should_be_loaded = set()

        # Load 5x5 grid around player
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                chunk_x = cx + dx
                chunk_y = cy + dy

                for layer_name in self.tmx_parser.layers.keys():
                    chunk_key = (chunk_x, chunk_y, layer_name)
                    should_be_loaded.add(chunk_key)

                    if chunk_key not in self.loaded_chunks:
                        self._load_chunk(chunk_x, chunk_y, layer_name)
                        self.loaded_chunks.add(chunk_key)

        # Unload chunks that are too far away (memory management)
        chunks_to_unload = self.loaded_chunks - should_be_loaded
        if chunks_to_unload:
            for chunk_key in chunks_to_unload:
                self._unload_chunk(chunk_key)
                self.loaded_chunks.discard(chunk_key)

            # Rebuild collision after unloading
            self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=self.sprite_list_obstacles)

    def _unload_chunk(self, chunk_key):
        """Remove sprites from a chunk to free memory"""
        if chunk_key not in self.chunk_sprites:
            return

        sprites_to_remove = self.chunk_sprites[chunk_key]

        # Remove sprites from their lists
        for sprite in sprites_to_remove:
            if sprite in self.sprite_list_ground:
                self.sprite_list_ground.remove(sprite)
            elif sprite in self.sprite_list_obstacles:
                self.sprite_list_obstacles.remove(sprite)
            elif sprite in self.sprite_list_water:
                self.sprite_list_water.remove(sprite)

        # Clear tracking
        del self.chunk_sprites[chunk_key]

    def _load_chunk(self, chunk_x, chunk_y, layer_name):
        """Load a specific chunk from TMX"""
        chunk_key = (chunk_x, chunk_y, layer_name)
        sprites = self.tmx_parser.get_chunk(chunk_x, chunk_y, layer_name, self.CHUNK_SIZE)

        TILE_PIXEL_SIZE = 64  # 16 * 4 (TILE_SIZE * TILE_SCALE)

        collision_count = 0
        visual_count = 0

        # Track sprites for this chunk
        self.chunk_sprites[chunk_key] = []

        for sprite_data in sprites:
            # TMX gives top-left corner, arcade needs center
            x = sprite_data['x'] + TILE_PIXEL_SIZE // 2
            y = sprite_data['y'] + TILE_PIXEL_SIZE // 2
            texture_path = sprite_data['texture']

            # Load texture (all sprites now use textures)
            if texture_path not in self.texture_cache:
                try:
                    self.texture_cache[texture_path] = arcade.load_texture(texture_path)
                except Exception as e:
                    print(f"[TEXTURE] Failed to load {texture_path}: {e}")
                    continue

            texture = self.texture_cache[texture_path]

            # Create sprite with texture
            sprite = arcade.Sprite(scale=4)  # Match TILE_SCALE
            sprite.texture = texture
            sprite.center_x = x
            sprite.center_y = y

            # Add to appropriate list
            if layer_name in ('obstacles', 'collisions'):
                self.sprite_list_obstacles.append(sprite)
                self.chunk_sprites[chunk_key].append(sprite)
                collision_count += 1
            elif layer_name == 'water':
                self.sprite_list_water.append(sprite)
                self.chunk_sprites[chunk_key].append(sprite)
                visual_count += 1
            else:  # ground
                self.sprite_list_ground.append(sprite)
                self.chunk_sprites[chunk_key].append(sprite)
                visual_count += 1

        # Rebuild collision after loading obstacles
        if layer_name in ('obstacles', 'collisions'):
            self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite, walls=self.sprite_list_obstacles)
            if collision_count > 0:
                print(
                    f"[CHUNK] Loaded ({chunk_x}, {chunk_y}, {layer_name}): {collision_count} collision tiles, total obstacles: {len(self.sprite_list_obstacles)}")
        elif visual_count > 0:
            print(f"[CHUNK] Loaded ({chunk_x}, {chunk_y}, {layer_name}): {visual_count} visual tiles")

    # ──────────────────────────────────────────────────────────────────────
    # DRAWING
    # ──────────────────────────────────────────────────────────────────────
    def on_draw(self) -> None:
        self.camera.use()
        self.clear((255, 255, 255))

        # Draw loaded chunks (including collision textures)
        self.sprite_list_ground.draw()
        self.sprite_list_obstacles.draw()  # ← Now visible with textures!
        self.sprite_list_water.draw()

        # Draw other players
        for key, (pid, x, y, direction, equipped) in self.other_players_positions.items():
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

        self.monsters_list.draw()
        self.other_gun_list.draw()
        self.other_sword_list.draw()
        self.other_bullet_list.draw()
        self.bullet_list.draw()
        if self.gun_equipped:
            self.gun_list.draw()
        if self.sword_equipped:
            self.sword_list.draw()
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

    # ──────────────────────────────────────────────────────────────────────
    # INPUT
    # ──────────────────────────────────────────────────────────────────────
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
                self.is_speed_boosted = True
                self.cooldowns["speed_boost"] = self.COOLDOWN_MAX["speed_boost"]
                self.protocol.send_skill("speed_boost")

        if symbol == arcade.key.KEY_3:
            if not self.shield_active and self.cooldowns["shield"] <= 0:
                self.shield_active = True
                self.shield_timer = 7.0
                self.cooldowns["shield"] = self.COOLDOWN_MAX["shield"]
                self.protocol.send_skill("shield")

        # Weapons
        if symbol == arcade.key.T:
            self.gun_equipped = not self.gun_equipped
            if self.gun_equipped:
                self.sword_equipped = False
            self.protocol.send_coordinates(self.guy_sprite.center_x, self.guy_sprite.center_y, self.last_direction,
                                           "gun" if self.gun_equipped else False)

        if symbol == arcade.key.Y:
            self.sword_equipped = not self.sword_equipped
            if self.sword_equipped:
                self.gun_equipped = False
            self.protocol.send_coordinates(self.guy_sprite.center_x, self.guy_sprite.center_y, self.last_direction,
                                           "sword" if self.sword_equipped else False)

        if symbol == arcade.key.SPACE and self.gun_equipped:
            self.shoot_bullet()

        if symbol == arcade.key.SPACE and self.sword_equipped and not self.sword_swinging:
            self.sword_swinging = True
            self.sword_swing_progress = 0.0
            self.protocol.send_sword_swing(self.last_direction)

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

    def _sync_other_guns(self, players_positions):
        gun_offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
        current_pids = {pid for _, (pid, x, y, d, equipped) in players_positions.items()}

        for pid in list(self.other_gun_sprites.keys()):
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
        current_pids = {pid for _, (pid, x, y, d, equipped) in players_positions.items()}

        for pid in list(self.other_sword_sprites.keys()):
            if pid not in current_pids:
                self.other_sword_list.remove(self.other_sword_sprites.pop(pid))
                self.other_sword_swings.pop(pid, None)

        for pid, swing_dir in sword_swings.items():
            if pid not in self.other_sword_swings:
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

            if swing_dir in ("left", "right"):
                sword.texture = self.sword_textures["up"]
                swing_sign = {"right": +1, "left": -1}
                swing_deg = swing_sign[swing_dir] * swing_progress * 90
                hx = x + (-20 if swing_dir == "left" else 20)
                hy = y - 10
                half_len = 9
                rad = math.radians(swing_deg)
                sword.position = (hx + -math.sin(rad) * half_len, hy + math.cos(rad) * half_len)
                sword.angle = swing_deg
            else:
                render_dir = swing_dir if swing_dir in ("up", "down") else direction
                if render_dir not in ("up", "down"):
                    render_dir = "down"
                sword.texture = self.sword_textures[render_dir]
                swing_sign = {"up": -1, "down": -1}
                swing_deg = swing_sign.get(render_dir, -1) * swing_progress * 90
                blade_dir = {"up": (0, 1), "down": (0, -1)}
                bdx, bdy = blade_dir[render_dir]
                hx, hy = (x + 30, y + 10) if render_dir == "up" else (x - 25, y - 60)
                half_len = 9
                rad = math.radians(swing_deg)
                cos_a, sin_a = math.cos(rad), math.sin(rad)
                sword.position = (hx + (bdx * cos_a - bdy * sin_a) * half_len,
                                  hy + (bdx * sin_a + bdy * cos_a) * half_len)
                sword.angle = swing_deg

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

    # ──────────────────────────────────────────────────────────────────────
    # UPDATE
    # ──────────────────────────────────────────────────────────────────────
    def on_update(self, delta_time: float) -> None:
        # Monster sync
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

        # ── LOCAL MOVEMENT + COLLISION ──────────────────────────────────
        self.guy_sprite.change_x = (self.directions['right'] - self.directions['left']) * self.guy_speed
        self.guy_sprite.change_y = (self.directions['up'] - self.directions['down']) * self.guy_speed

        self.collision_ig.update()

        # Get position and validate it's in bounds
        self.guy_x, self.guy_y = self.guy_sprite.position

        # Clamp to world bounds (collision can sometimes push sprite out of bounds)
        WORLD_WIDTH = 4800 * 16 * 4
        WORLD_HEIGHT = 2700 * 16 * 4
        self.guy_x = max(0, min(self.guy_x, WORLD_WIDTH))
        self.guy_y = max(0, min(self.guy_y, WORLD_HEIGHT))

        # Update sprite position if we clamped it
        if self.guy_sprite.position != (self.guy_x, self.guy_y):
            self.guy_sprite.position = (self.guy_x, self.guy_y)

        # Load new chunks if player moved to new chunk
        self._load_visible_chunks()
        # ────────────────────────────────────────────────────────────────

        # Animations
        self.player_list.update_animation(delta_time)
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

        # Own bullets
        self.bullet_list.update()
        for bullet in list(self.bullet_list):
            bullet.lifespan -= delta_time
            if bullet.lifespan <= 0:
                bullet.remove_from_sprite_lists()

        # Gun position
        if self.gun_equipped:
            self.gun_sprite.texture = self.gun_textures[self.last_direction]
            offsets = {"up": (40, -10), "down": (-33, -40), "left": (-35, -16), "right": (35, -16)}
            ox, oy = offsets[self.last_direction]
            self.gun_sprite.position = (self.guy_x + ox, self.guy_y + oy)

        # Sword position and swing
        if self.sword_equipped:
            if self.sword_swinging:
                self.sword_swing_progress += self.sword_swing_speed * delta_time
                if self.sword_swing_progress >= 1.0:
                    self.sword_swing_progress = 1.0
                    self.sword_swinging = False
            else:
                self.sword_swing_progress = 0.0

            if self.last_direction in ("left", "right"):
                self.sword_sprite.texture = self.sword_textures["up"]
                handle_pos = {
                    "left": (self.guy_x - 20, self.guy_y - 10),
                    "right": (self.guy_x + 20, self.guy_y - 10),
                }
                hx, hy = handle_pos[self.last_direction]
                half_len = 9
                swing_sign = {"right": +1, "left": -1}
                swing_deg = swing_sign[self.last_direction] * self.sword_swing_progress * 90
                rad = math.radians(swing_deg)
                cos_a, sin_a = math.cos(rad), math.sin(rad)
                rbdx = -sin_a
                rbdy = cos_a
                self.sword_sprite.position = (hx + rbdx * half_len, hy + rbdy * half_len)
                self.sword_sprite.angle = swing_deg
            else:
                self.sword_sprite.texture = self.sword_textures[self.last_direction]
                handle_pos = {
                    "up": (self.guy_x + 30, self.guy_y + 10),
                    "down": (self.guy_x - 25, self.guy_y - 60),
                }
                blade_dir = {"up": (0, 1), "down": (0, -1)}
                swing_sign = {"up": -1, "down": -1}
                half_len = 9
                swing_deg = swing_sign[self.last_direction] * self.sword_swing_progress * 90
                hx, hy = handle_pos[self.last_direction]
                bdx, bdy = blade_dir[self.last_direction]
                rad = math.radians(swing_deg)
                cos_a, sin_a = math.cos(rad), math.sin(rad)
                rbdx = bdx * cos_a - bdy * sin_a
                rbdy = bdx * sin_a + bdy * cos_a
                self.sword_sprite.position = (hx + rbdx * half_len, hy + rbdy * half_len)
                self.sword_sprite.angle = swing_deg

        # Shield timer
        if self.shield_active:
            self.shield_timer -= delta_time
            if self.shield_timer <= 0:
                self.shield_active = False

        # Speed boost timer
        if self.speed_boost_timer > 0:
            self.speed_boost_timer -= delta_time
            if self.speed_boost_timer <= 0:
                self.guy_speed = 5
                self.is_speed_boosted = False

        # Cooldown timers
        for skill in self.cooldowns:
            if self.cooldowns[skill] > 0:
                self.cooldowns[skill] -= delta_time
                if self.cooldowns[skill] < 0:
                    self.cooldowns[skill] = 0

        # Sync bullets and weapons
        self._sync_bullets(self.protocol.get_bullets())
        self._sync_other_guns(self.other_players_positions)
        self._sync_other_swords(self.other_players_positions, self.protocol.get_sword_swings(), delta_time)

        # Camera
        self.camera.position = self.guy_x, self.guy_y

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


async def main():
    config = QuicConfiguration(is_client=True)
    config.verify_mode = False
    config.idle_timeout = 3600.0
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

        window = arcade.Window(title="tamar hamalca", fullscreen=False)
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

            game_view.other_players_positions = protocol.get_players()

            window.clear()
            game_view.on_draw()
            window.flip()

            # Networking
            net_timer += dt
            moving = any(game_view.directions.values())
            if net_timer >= 0.05 and moving:
                direction = game_view.get_direction()
                equipped = "gun" if game_view.gun_equipped else ("sword" if game_view.sword_equipped else False)
                protocol.send_coordinates(
                    game_view.guy_sprite.center_x,
                    game_view.guy_sprite.center_y,
                    direction,
                    equipped
                )
                if protocol.mirror_protocol:
                    protocol.mirror_protocol.send_coordinates(
                        game_view.guy_sprite.center_x,
                        game_view.guy_sprite.center_y,
                        direction,
                        equipped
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