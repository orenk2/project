import arcade
import asyncio
from aioquic.asyncio import connect, QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import StreamDataReceived


window = arcade.Window(title="hapoel zona", fullscreen = False)

class GameView(arcade.View):
    def __init__(self) -> None:
        super().__init__()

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

        # house1_addr = "/Users/jonathanlevy/project/graphics/objects/housetest1.png"
        # self.house1 = arcade.Sprite(house1_addr, 1)
        # self.house1.position = 180, 540
        # self.house_list.append(self.house1)
        #
        # house2_addr = "/Users/jonathanlevy/project/graphics/objects/housetest2.png"
        # self.house2 = arcade.Sprite(house2_addr, 1)
        # self.house2.position = 540, 540
        # self.house_list.append(self.house2)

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
        self.overworld_map.sprite_lists["Ground"].draw()
        self.overworld_map.sprite_lists["Objects"].draw()
        self.player_list.draw()
        # self.house_list.draw()


        # if self.colliding:
        #     arcade.Text(text="Collision",x=1000,y=630,color=arcade.color.RED,font_size=16).draw()

        # if self.colliding:
        #     self.player_list.draw_hit_boxes(self.hit_box_coll_color, 3)
        #     self.house_list.draw_hit_boxes(self.hit_box_coll_color, 3)
        #
        # else:
        #     self.player_list.draw_hit_boxes(self.hit_box_base_color, 3)
        #     self.house_list.draw_hit_boxes(self.hit_box_base_color, 3)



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
        #
        # collide_rightnow = arcade.check_for_collision_with_list(self.guy_sprite, self.house_list)
        #
        # if collide_rightnow:
        #     self.collides_withplayer = collide_rightnow[0]
        #     self.colliding = True
        #
        # else:
        #     if self.collides_withplayer:
        #         self.collides_withplayer = None
        #     self.colliding = False

game = GameView()
window.show_view(game)
arcade.run()

class GameClient(QuicConnectionProtocol):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.players_positions = {}

    def quic_event_received(self, event):
        if isinstance(event, StreamDataReceived):
            try:
                # example server message: "1 10 20;2 15 30"
                players = event.data.decode().split(";")
                for p in players:
                    pid, x, y = p.split()
                    self.players_positions[int(pid)] = (float(x), float(y))
                print(self.players_positions)
            except Exception as e:
                print("Error parsing server broadcast:", e)

    def send_coordinates(self, x, y):
        stream_id = self._quic.get_next_available_stream_id()
        msg = f"2 {x} {y}".encode()  # 2 is this client’s ID
        self._quic.send_stream_data(stream_id, msg, end_stream=True)
        self.transmit()

async def game_loop(protocol):
    x, y = 0, 0
    while True:
        x+=1
        y-=1
        protocol.send_coordinates(x, y)
        await asyncio.sleep(0.05)  # 20 updates/sec

async def main():
    config = QuicConfiguration(is_client=True)
    config.verify_mode = False
    async with connect(
        "127.0.0.1",
        8080,
        configuration=config,
        create_protocol=GameClient,
    ) as protocol:
        await game_loop(protocol)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass