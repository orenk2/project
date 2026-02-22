from unittest import skip

import arcade
import asyncio
from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
import time
import tkinter as tk

TITLE_FONT = ("Arial",24,"bold")


def on_close():
    pass

def clear_window(window):
    for widget in window.winfo_children():
        widget.destroy()

def to_game_pressed():
    root.quit()     # exits the UI loop
    root.destroy()


def log_in_submit(self):
    #getting input from boxes
    username = username_box.get()
    password = password_box.get()
    self.send_login(username, password)

def sign_up_submit(self):
    result = tk.Label(root)
    result.grid(row=7,column=2,columnspan=5)
    username =username_box.get()
    password = password_box.get()
    confirm_password = confirm_password_box.get()
    self.send_signup(username,password,confirm_password)

def sign_up_screen(self):
    global username_box, password_box,confirm_password_box
    clear_window(root)
    tk.Label(root, ).grid(row=0, column=0, padx=30, pady=20)  # padding
    # creating labels  input boxes and submit button
    tk.Label(root, text="SIGN UP", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="pick a Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="pick a password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="confirm password:").grid(row=6,column=1,padx=10,pady=10)
    username_box = tk.Entry(root)
    username_box.grid(row=2, column=2)
    password_box = tk.Entry(root)
    password_box.grid(row=4, column=2)
    confirm_password_box = tk.Entry(root)
    confirm_password_box.grid(row=6,column=2)
    submit_button = tk.Button(root, text="submit", command=lambda :sign_up_submit(self))
    submit_button.grid(row=8, column=2, padx=15, pady=15)
    log_in_button = tk.Button(root,text="to log in", command=lambda :log_in_screen(self))
    log_in_button.grid(row=9,column=2,padx=30,pady=15)



def log_in_screen(self):
    clear_window(root)
    tk.Label(root, ).grid(row=0, column=0, padx=30, pady=20)  # padding
    # creating labels  input boxes and submit button
    global username_box, password_box
    tk.Label(root, text="LOG IN", font=TITLE_FONT).grid(row=0, column=2, padx=50, pady=20)
    tk.Label(root, text="Username:").grid(row=2, column=1, padx=10, pady=10)
    tk.Label(root, text="password:").grid(row=4, column=1, padx=10, pady=10)
    tk.Label(root, text="no account yet?").grid(row=7, column=1, padx=15, pady=15)
    sign_up_button = tk.Button(root, text="SIGN UP", command=lambda :sign_up_screen(self))
    sign_up_button.grid(row=7, column=2, columnspan=2, padx=30, pady=15)
    username_box = tk.Entry(root)
    username_box.grid(row=2, column=2)
    password_box = tk.Entry(root)
    password_box.grid(row=4, column=2)
    submit_button = tk.Button(root, text="submit", command=lambda :log_in_submit(self))
    submit_button.grid(row=6, column=2, padx=15, pady=15)

class GameClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.players_positions = {}
        self.players = []

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            msg = event.data.decode().split(" ")
            if msg[0] == "login":
                got_in = msg[1]

                if got_in == "True":
                    clear_window(root)
                    # padding
                    root.grid_columnconfigure(0, weight=1)
                    root.grid_columnconfigure(1, weight=1)
                    root.grid_columnconfigure(2, weight=1)
                    tk.Label(root).grid(row=1, column=1, pady=15)

                    tk.Label(root, text="LOGGED IN SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(row=0, column=1,
                                                                                                    pady=10)

                    to_game = tk.Button(root, text="to game", command=to_game_pressed, padx=20, pady=20)
                    to_game.grid(row=2, column=1)

                else:
                    tk.Label(root, text="username or password incorrect", fg="red").grid(row=5, column=2, columnspan=2)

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
                else:
                    result = tk.Label(root)
                    result.grid(row=7, column=2, columnspan=5)
                    result.destroy()
                    result = tk.Label(root, text="username unavailable or password and confirmation do not match",
                                      fg="red")
                    result.grid(row=7, column=2, columnspan=2)

            else:
                # example server message: "10 20 left;15 30 right"
                raw_players = event.data.decode().split(";")
                # build a fresh list of current players
                new_players_positions = {}
                for p in raw_players:
                    if not p.strip():
                        continue
                    x, y, direction = p.split()    # use a tuple of (x,y,direction) as value, key can be index
                    new_players_positions[p] = (float(x), float(y), direction)# replace old players with the new snapshot
                    self.players_positions = new_players_positions
                    self.players = list(new_players_positions.keys())

    def send_coordinates(self, x, y, direction):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"move {x} {y} {direction}".encode()  # 2 is this client’s ID
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_login(self,username,password):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"login {username} {password}".encode()  # 2 is this client’s ID
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

    def send_signup(self,username,password,confirm_password):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"signup {username} {password} {confirm_password}".encode()  # 2 is this client’s ID
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()


    def get_players(self):
        return self.players

class GameView(arcade.View):
    def __init__(self) -> None:
        super().__init__()
        self.other_players_positions = []
        self.other_sprites = {}

        self.player_list = arcade.SpriteList()
        # self.house_list = arcade.SpriteList()

        self.guy_x = 1700
        self.guy_y = 2100
        self.guy_speed = 275
        self.directions = {"left": False, "right": False, "up": False, "down": False}

        self.hit_box_base_color = (0, 0, 0, 255)
        self.hit_box_coll_color = (255, 0, 0, 255)
        self.colliding = False
        self.collides_withplayer: arcade.Sprite | None = None

        sheet1 = arcade.load_spritesheet("graphics/guysheet1.png")
        texture_list = sheet1.get_texture_grid(size=(128, 128), columns=4, count=16)

        dFrames = [
            arcade.TextureKeyframe(texture_list[0]),
            arcade.TextureKeyframe(texture_list[1]),
            arcade.TextureKeyframe(texture_list[2]),
            arcade.TextureKeyframe(texture_list[3])
        ]

        lFrames = [
            arcade.TextureKeyframe(texture_list[4]),
            arcade.TextureKeyframe(texture_list[5]),
            arcade.TextureKeyframe(texture_list[6]),
            arcade.TextureKeyframe(texture_list[7])
        ]

        rFrames = [
            arcade.TextureKeyframe(texture_list[8]),
            arcade.TextureKeyframe(texture_list[9]),
            arcade.TextureKeyframe(texture_list[10]),
            arcade.TextureKeyframe(texture_list[11])
        ]

        uFrames = [
            arcade.TextureKeyframe(texture_list[12]),
            arcade.TextureKeyframe(texture_list[13]),
            arcade.TextureKeyframe(texture_list[14]),
            arcade.TextureKeyframe(texture_list[15])
        ]


        self.dAnimation = arcade.TextureAnimation(dFrames)
        self.lAnimation = arcade.TextureAnimation(lFrames)
        self.rAnimation = arcade.TextureAnimation(rFrames)
        self.uAnimation = arcade.TextureAnimation(uFrames)

        self.guy_sprite = arcade.TextureAnimationSprite(animation=self.dAnimation, scale=1)
        self.guy_sprite.position = self.guy_x, self.guy_y

        self.overworld_map = arcade.load_tilemap("graphics/map/world.tmx", scaling=1)
        objects = self.overworld_map.sprite_lists["Objects"]

        self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite,walls=objects)

        self.camera = arcade.camera.Camera2D()

    def on_draw(self):
        self.camera.use()
        self.clear((255, 255, 255))
        self.overworld_map.sprite_lists["Ground"].draw()
        self.overworld_map.sprite_lists["Objects"].draw()

        # Update other players
        for index, p in enumerate(self.other_players_positions):
            data = p.split()
            if len(data) < 3:
                continue
            x, y = float(data[0]), float(data[1])
            direction = data[2]

            # choose animation based on direction
            if direction == "left":
                anim = self.lAnimation
            elif direction == "right":
                anim = self.rAnimation
            elif direction == "up":
                anim = self.uAnimation
            else:
                anim = self.dAnimation

            # create sprite only if it doesn't exist
            if index not in self.other_sprites:
                sprite = arcade.TextureAnimationSprite(animation=anim, scale=1)
                self.other_sprites[index] = {"sprite": sprite, "animation": anim}
                self.player_list.append(sprite)

            # update sprite position and animation
            sprite_info = self.other_sprites[index]
            sprite_info["sprite"].position = x, y
            if sprite_info["animation"] != anim:
                sprite_info["sprite"].animation = anim
                sprite_info["animation"] = anim

        # Draw all sprites
        self.player_list.draw()

    def on_key_press(self, symbol: int, modifiers: int) -> None:
        if symbol == arcade.key.LEFT:
            self.directions["left"] = True
            self.guy_sprite.animation = self.lAnimation

        if symbol == arcade.key.RIGHT:
            self.directions["right"] = True
            self.guy_sprite.animation = self.rAnimation

        if symbol == arcade.key.UP:
            self.directions["up"] = True
            self.guy_sprite.animation = self.uAnimation

        if symbol == arcade.key.DOWN:
            self.directions["down"] = True
            self.guy_sprite.animation = self.dAnimation

        if symbol == arcade.key.A:
            self.directions["left"] = True
            self.guy_sprite.animation = self.lAnimation

        if symbol == arcade.key.D:
            self.directions["right"] = True
            self.guy_sprite.animation = self.rAnimation

        if symbol == arcade.key.W:
            self.directions["up"] = True
            self.guy_sprite.animation = self.uAnimation

        if symbol == arcade.key.S:
            self.directions["down"] = True
            self.guy_sprite.animation = self.dAnimation

    def on_key_release(self, symbol: int, modifiers: int) -> None:
        if symbol == arcade.key.LEFT:
            self.directions["left"] = False

        if symbol == arcade.key.RIGHT:
            self.directions["right"] = False

        if symbol == arcade.key.UP:
            self.directions["up"] = False

        if symbol == arcade.key.DOWN:
            self.directions["down"] = False

        if symbol == arcade.key.A:
            self.directions["left"] = False

        if symbol == arcade.key.D:
            self.directions["right"] = False

        if symbol == arcade.key.W:
            self.directions["up"] = False

        if symbol == arcade.key.S:
            self.directions["down"] = False

    def get_direction(self):
        if self.directions["left"]:
            return "left"
        if self.directions["right"]:
            return "right"
        if self.directions["up"]:
            return "up"
        if self.directions["down"]:
            return "down"
        return "down"

    def on_update(self, delta_time: float) -> None:
        self.collision_ig.update()

        if self.directions['left']:
            self.guy_x -= self.guy_speed * delta_time
            self.player_list.update_animation(delta_time)

        if self.directions['right']:
            self.guy_x += self.guy_speed * delta_time
            self.player_list.update_animation(delta_time)

        if self.directions['up']:
            self.guy_y += self.guy_speed * delta_time
            self.player_list.update_animation(delta_time)

        if self.directions['down']:
            self.guy_y -= self.guy_speed * delta_time
            self.player_list.update_animation(delta_time)

        self.guy_sprite.position = self.guy_x, self.guy_y
        self.camera.position = self.guy_x, self.guy_y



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
            # After login (Tkinter closed)
            # Fullscreen
            window = arcade.Window(title="hapoel zona",width=1600, height=900)
            game_view = GameView()
            window.show_view(game_view)

            last_time = time.perf_counter()
            net_timer = 0.0

            while not window.has_exit:
                target_dt = 1 / 120
                current_time = time.perf_counter()
                dt = current_time - last_time
                last_time = current_time

                # Dispatch Arcade events
                window.dispatch_events()

                # Update game logic
                game_view.on_update(dt)

                # Update network positions
                game_view.other_players_positions = protocol.get_players()

                # Draw
                window.clear()
                game_view.on_draw()
                window.flip()

                # Send player coordinates every 50ms
                net_timer += dt
                if net_timer >= 0.05:
                    protocol.send_coordinates(
                        game_view.guy_sprite.center_x,
                        game_view.guy_sprite.center_y,
                        game_view.get_direction()
                    )
                    net_timer = 0.0

                # Frame timing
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