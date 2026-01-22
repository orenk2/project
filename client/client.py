import arcade


window = arcade.Window(title="Im trying son😭😭😭", resizable = True)


class GameView(arcade.View):
    def __init__(self) -> None:
        super().__init__()

        self.sprite_list = arcade.SpriteList()

        self.guy_x = 640
        self.guy_y = 360
        self.guy_speed = 200
        self.directions = {"left": False, "right": False, "up": False, "down": False}

        sheet1 = arcade.load_spritesheet("/Users/jonathanlevy/project/client/guysheet1.png")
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

        self.guy_sprite = arcade.TextureAnimationSprite(animation=self.dAnimation)
        self.guy_sprite.position = self.guy_x, self.guy_y
        self.sprite_list.append(self.guy_sprite)


    def on_draw(self) -> None:
        self.clear((255, 255, 255))
        self.sprite_list.draw()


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


    def on_key_release(self, symbol: int, modifiers: int) -> None:
        if symbol == arcade.key.LEFT:
            self.directions["left"] = False
            self.guy_sprite.current_texture_index = 0

        if symbol == arcade.key.RIGHT:
            self.directions["right"] = False
            self.guy_sprite.current_texture_index = 0

        if symbol == arcade.key.UP:
            self.directions["up"] = False
            self.guy_sprite.current_texture_index = 0

        if symbol == arcade.key.DOWN:
            self.directions["down"] = False
            self.guy_sprite.current_texture_index = 0


    def on_update(self, delta_time: float) -> None:
        self.guy_sprite.position = self.guy_x, self.guy_y

        if self.directions['left']:
            self.guy_x -= self.guy_speed * delta_time
            self.sprite_list.update_animation(delta_time)

        if self.directions['right']:
            self.guy_x += self.guy_speed * delta_time
            self.sprite_list.update_animation(delta_time)

        if self.directions['up']:
            self.guy_y += self.guy_speed * delta_time
            self.sprite_list.update_animation(delta_time)

        if self.directions['down']:
            self.guy_y -= self.guy_speed * delta_time
            self.sprite_list.update_animation(delta_time)







game = GameView()
window.show_view(game)
arcade.run()