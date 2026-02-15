import arcade
import asyncio
from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived
import time
import tkinter as tk

TITLE_FONT = ("Arial",24,"bold")
player_id = "7"
existing_users = {'ADAM1' : '2009', 'ADAM2' : '22/3'}#dict for now, instead of database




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
    # got_in = None
    # ## all under should be a server check on the db
    # for user in existing_users:
    #
    #     if username == user and password == existing_users[user]:#means user exists and password is right
    #         got_in = True
    # ## until here
    # if got_in:
    #     clear_window(root)
    #     #padding
    #     root.grid_columnconfigure(0, weight=1)
    #     root.grid_columnconfigure(1, weight=1)
    #     root.grid_columnconfigure(2, weight=1)
    #     tk.Label(root).grid(row=1,column=1,pady=15)
    #
    #     tk.Label(root, text="LOGGED IN SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(row=0, column=1, pady=10)
    #
    #     to_game = tk.Button(root, text="to game", command=to_game_pressed, padx=20, pady=20)
    #     to_game.grid(row=2, column=1)
    #
    # else:
    #     tk.Label(root, text="username or password incorrect", fg="red").grid(row=5, column=2, columnspan=2)


def sign_up_submit(self):
    result = tk.Label(root)
    result.grid(row=7,column=2,columnspan=5)
    username =username_box.get()
    password = password_box.get()
    confirm_password = confirm_password_box.get()
    self.send_signup(username,password,confirm_password)
    # confirmed = True
    # # should be a server check for existing usernames
    # for user in existing_users:
    #     if username == user:
    #         confirmed = False
    #         break
    # if password != confirm_password or password == '' or username == '':
    #     confirmed = False
    # if confirmed:
    #     clear_window(root)
    #     root.grid_columnconfigure(0, weight=1)
    #     root.grid_columnconfigure(1, weight=1)
    #     root.grid_columnconfigure(2, weight=1)
    #     tk.Label(root).grid(row=1, column=1, pady=15)
    #
    #     tk.Label(root, text="SIGNED UP SUCCESSFULLY", font=TITLE_FONT, fg="green").grid(row=0, column=1, pady=10)
    #
    #     to_login = tk.Button(root, text="to log in", command=lambda :log_in_screen(self), padx=20, pady=20)
    #     to_login.grid(row=2, column=1)
    # else:
    #     result.destroy()
    #     result = tk.Label(root, text="username unavailable or password and confirmation do not match", fg="red")
    #     result.grid(row=7, column=2, columnspan=2)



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
            print(msg)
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
                try:
                    # example server message: "1 10 20;2 15 30"
                    self.players = event.data.decode().split(";")
                    for p in self.players:
                        pid, x, y = p.split()
                        self.players_positions[int(pid)] = (float(x), float(y))
                except Exception as e:
                    print("Error parsing server broadcast:", e)

    def send_coordinates(self, x, y):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"{player_id} {x} {y}".encode()  # 2 is this client’s ID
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

        dFrame1 = arcade.TextureKeyframe(texture_list[0])
        dFrame2 = arcade.TextureKeyframe(texture_list[1])
        dFrame3 = arcade.TextureKeyframe(texture_list[2])
        dFrame4 = arcade.TextureKeyframe(texture_list[3])
        dFrames = [dFrame1, dFrame2, dFrame3, dFrame4]

        lFrame1 = arcade.TextureKeyframe(texture_list[4])
        lFrame2 = arcade.TextureKeyframe(texture_list[5])
        lFrame3 = arcade.TextureKeyframe(texture_list[6])
        lFrame4 = arcade.TextureKeyframe(texture_list[7])
        lFrames = [lFrame1, lFrame2, lFrame3, lFrame4]

        rFrame1 = arcade.TextureKeyframe(texture_list[8])
        rFrame2 = arcade.TextureKeyframe(texture_list[9])
        rFrame3 = arcade.TextureKeyframe(texture_list[10])
        rFrame4 = arcade.TextureKeyframe(texture_list[11])
        rFrames = [rFrame1, rFrame2, rFrame3, rFrame4]

        uFrame1 = arcade.TextureKeyframe(texture_list[12])
        uFrame2 = arcade.TextureKeyframe(texture_list[13])
        uFrame3 = arcade.TextureKeyframe(texture_list[14])
        uFrame4 = arcade.TextureKeyframe(texture_list[15])
        uFrames = [uFrame1, uFrame2, uFrame3, uFrame4]

        self.dAnimation = arcade.TextureAnimation(dFrames)
        self.lAnimation = arcade.TextureAnimation(lFrames)
        self.rAnimation = arcade.TextureAnimation(rFrames)
        self.uAnimation = arcade.TextureAnimation(uFrames)

        self.guy_sprite = arcade.TextureAnimationSprite(animation=self.dAnimation, scale=1)
        self.guy_sprite.position = self.guy_x, self.guy_y
        self.player_list.append(self.guy_sprite)

        self.overworld_map = arcade.load_tilemap("graphics/map/world.tmx", scaling=1)
        objects = self.overworld_map.sprite_lists["Objects"]

        self.collision_ig = arcade.PhysicsEngineSimple(self.guy_sprite,walls=objects)

        self.camera = arcade.camera.Camera2D()

    def on_draw(self) -> None:
        self.camera.use()
        self.clear((255, 255, 255))

        # Draw the map layers first
        self.overworld_map.sprite_lists["Ground"].draw()
        self.overworld_map.sprite_lists["Objects"].draw()

        # Initialize storage for other player sprites if it doesn't exist
        if not hasattr(self, "other_sprites"):
            self.other_sprites = {}  # {player_id: {"sprite": Sprite, "animation": Animation}}

        # Update other players
        for p in self.other_players_positions:
            data = p.split()
            pid = data[0]
            if pid == player_id:
                continue  # skip yourself

            x, y = float(data[1]), float(data[2])
            # optional: read direction if server sends it
            direction = data[3] if len(data) > 3 else "down"

            # choose animation based on direction
            if direction == "left":
                anim = self.lAnimation
            elif direction == "right":
                anim = self.rAnimation
            elif direction == "up":
                anim = self.uAnimation
            else:
                anim = self.dAnimation

            # create sprite if not exists
            if pid not in self.other_sprites:
                sprite = arcade.TextureAnimationSprite(animation=anim, scale=1)
                self.other_sprites[pid] = {"sprite": sprite, "animation": anim}
                self.player_list.append(sprite)

            # update sprite position and animation
            sprite_info = self.other_sprites[pid]
            sprite_info["sprite"].position = x, y
            if sprite_info["animation"] != anim:
                sprite_info["sprite"].animation = anim
                sprite_info["animation"] = anim

        # Draw all players including yourself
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


async def heartbeat():
    while True:
        print("ASYNCIO BEATING")
        await asyncio.sleep(1)

async def main():
    config = QuicConfiguration(is_client=True)
    config.verify_mode = False
    async with connect("127.0.0.1", 9999, configuration=config, create_protocol=GameClient) as protocol:

        asyncio.create_task(heartbeat())
        global root
        root = tk.Tk()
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
        game_view = GameView()
        window.show_view(game_view)
        last_time = time.perf_counter()
        net_timer = 0.0

        while True:
            current_time = time.perf_counter()
            dt = current_time - last_time
            last_time = current_time

            window.dispatch_events()
            game_view.on_update(dt)
            window.clear()
            game_view.other_players_positions = protocol.get_players()
            game_view.on_draw()
            window.flip()
            net_timer += dt
            if net_timer >= 0.05:
                protocol.send_coordinates(game_view.guy_sprite.center_x, game_view.guy_sprite.center_y)
                fps = 1.0 / dt if dt > 0 else 0.0
                print(fps)
                net_timer = 0.0

            await asyncio.sleep(0.05)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass