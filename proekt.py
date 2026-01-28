import json
import os
import tkinter as tk
import random
import math
import threading
import sys
import time

try:
    import arcade
except ImportError:
    print("Установите arcade: pip install arcade")
    sys.exit(1)

SCREEN_WIDTH = 1920
SCREEN_HEIGHT = 1080
TILE_SCALING = 1.0
PLAYER_MOVEMENT_SPEED = 5
GRAVITY = 1.0
CHARACTER_SCALING = 4.0

menu_music_playing = False
menu_music_thread = None
menu_stop_flag = threading.Event()


def stop_menu_music():
    global menu_music_playing, menu_stop_flag
    menu_music_playing = False
    menu_stop_flag.set()
    if sys.platform == "win32":
        try:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        except:
            pass


def start_menu_music(music_file):
    global menu_music_playing, menu_music_thread, menu_stop_flag
    stop_menu_music()
    menu_music_playing = True
    menu_stop_flag.clear()

    def music_loop():
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(music_file, winsound.SND_FILENAME | winsound.SND_LOOP | winsound.SND_ASYNC)
            while not menu_stop_flag.is_set():
                time.sleep(0.1)

    menu_music_thread = threading.Thread(target=music_loop, daemon=True)
    menu_music_thread.start()


class ClickEffect:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.radius = 20
        self.alpha = 200
        self.scale = 1.0
        self.color = arcade.color.YELLOW

    def update(self):
        self.alpha = max(0, self.alpha - 10)
        self.scale *= 0.95
        self.radius *= 0.95
        return self.alpha > 0

    def draw(self):
        if self.alpha > 0:
            arcade.draw_circle_filled(
                self.x, self.y,
                self.radius * self.scale,
                (self.color[0], self.color[1], self.color[2], int(self.alpha))
            )


class GameView(arcade.Window):
    def __init__(self, player_name, menu_root):
        super().__init__(SCREEN_WIDTH, SCREEN_HEIGHT, "ClickBait Game", fullscreen=True)
        self.player_name = player_name
        self.menu_root = menu_root

        self.welcome_timer = 4.0
        self.welcome_alpha = 1.0
        self.welcome_fading = False

        self.total_clicks = 0
        self.last_button_press = 0
        self.button_active = False
        self.button_spawned = False

        self.click_sounds = []
        self.current_click_sound = 0
        self.button_texture = None
        self.click_effects = []

        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.background_layers = []
        self.music_player = None

        self.left_pressed = False
        self.right_pressed = False
        self.up_pressed = False

        self.welcome_text = arcade.Text(
            f"Приветствую, {self.player_name}!",
            SCREEN_WIDTH // 2,
            SCREEN_HEIGHT // 2,
            arcade.color.WHITE,
            48,
            anchor_x="center",
            anchor_y="center",
            bold=True
        )

        arcade.set_background_color(arcade.csscolor.SKY_BLUE)
        self.setup_backgrounds()
        self.setup_sounds()

    def setup_sounds(self):
        music_dir = os.path.join(self.base_dir, "assets", "music", "game")
        music_path = os.path.join(music_dir, "spawn.mp3")

        if os.path.exists(music_path):
            try:
                self.music_player = arcade.play_sound(arcade.load_sound(music_path), 0.3, True)
            except:
                pass

        sound_dir = os.path.join(self.base_dir, "assets", "sounds", "click")
        sound_files = ["click1.wav", "click2.wav", "click3.wav", "click_button.wav"]

        for sound_file in sound_files:
            path = os.path.join(sound_dir, sound_file)
            if os.path.exists(path):
                try:
                    sound = arcade.load_sound(path)
                    self.click_sounds.append(sound)
                except:
                    pass

        if not self.click_sounds:
            self.click_sounds.append(arcade.load_sound(":resources:sounds/coin1.wav"))

    def setup_backgrounds(self):
        bg_dir = os.path.join(self.base_dir, "assets", "backgrounds")
        background_files = [f"layer_{i}.png" for i in range(1, 13)]

        for i, filename in enumerate(background_files):
            path = os.path.join(bg_dir, filename)
            if os.path.exists(path):
                texture = arcade.load_texture(path)
                speed = 0.05 + i * 0.07

                scale_x = SCREEN_WIDTH / texture.width
                scale_y = SCREEN_HEIGHT / texture.height
                scale = max(scale_x, scale_y)

                self.background_layers.append({
                    'texture': texture,
                    'speed': speed,
                    'scale': scale,
                    'width': texture.width * scale,
                    'height': texture.height * scale
                })

    def setup(self):
        sprite_sheet_path = os.path.join(self.base_dir, "assets", "sprites", "characters.png")
        if not os.path.exists(sprite_sheet_path):
            full_texture = arcade.load_texture(
                ":resources:images/animated_characters/female_adventurer/femaleAdventurer_idle.png")
            texture_list = [full_texture]
        else:
            full_texture = arcade.load_texture(sprite_sheet_path)

            frame_width = 16
            frame_height = 16
            columns = full_texture.width // frame_width
            rows = full_texture.height // frame_height

            texture_list = []
            for row in range(rows):
                for col in range(columns):
                    x = col * frame_width
                    y = row * frame_height
                    try:
                        cropped = full_texture.crop(x, y, frame_width, frame_height)
                        texture_list.append(cropped)
                    except:
                        pass

            if not texture_list:
                full_texture = arcade.load_texture(
                    ":resources:images/animated_characters/female_adventurer/femaleAdventurer_idle.png")
                texture_list = [full_texture]

        self.animations = {
            "idle": [texture_list[0]],
            "walk": texture_list[0:min(4, len(texture_list))],
            "jump": texture_list[4:min(8, len(texture_list))] if len(texture_list) > 4 else [texture_list[0]],
        }

        self.player_list = arcade.SpriteList()
        self.ground_list = arcade.SpriteList(use_spatial_hash=True)
        self.button_list = arcade.SpriteList()

        dirt_path = os.path.join(self.base_dir, "assets", "tiles", "ground", "dirt.png")
        grass_path = os.path.join(self.base_dir, "assets", "tiles", "ground", "grass.png")

        if os.path.exists(dirt_path):
            dirt_texture = arcade.load_texture(dirt_path)
        else:
            dirt_texture = arcade.load_texture(":resources:images/tiles/dirt.png")

        if os.path.exists(grass_path):
            grass_texture = arcade.load_texture(grass_path)
        else:
            grass_texture = arcade.load_texture(":resources:images/tiles/grass.png")

        for x in range(-4000, 4000, 64):
            dirt = arcade.Sprite(dirt_texture, scale=TILE_SCALING)
            dirt.center_x = x
            dirt.center_y = 32
            self.ground_list.append(dirt)

        for x in range(-4000, 4000, 64):
            grass = arcade.Sprite(grass_texture, scale=TILE_SCALING)
            grass.center_x = x
            grass.center_y = 96
            self.ground_list.append(grass)

        self.player = arcade.Sprite(self.animations["idle"][0], scale=CHARACTER_SCALING)
        self.player.center_x = SCREEN_WIDTH // 2
        self.player.center_y = 200
        self.player_list.append(self.player)

        texture_path = os.path.join(self.base_dir, "assets", "textures", "buttons", "click_button.png")
        if os.path.exists(texture_path):
            try:
                self.button_texture = arcade.load_texture(texture_path)
            except:
                self.button_texture = None

        self.physics_engine = arcade.PhysicsEnginePlatformer(
            self.player,
            walls=self.ground_list,
            gravity_constant=GRAVITY
        )
        self.camera = arcade.camera.Camera2D()
        self.gui_camera = arcade.camera.Camera2D()
        self.current_animation = "idle"
        self.animation_frame = 0
        self.animation_timer = 0

    def spawn_click_button(self):
        if hasattr(self, 'click_button'):
            if self.click_button in self.button_list:
                self.button_list.remove(self.click_button)

        if self.button_texture:
            self.click_button = arcade.Sprite(self.button_texture, scale=0.7)
        else:
            self.click_button = arcade.SpriteSolidColor(80, 80, arcade.color.WHITE)

        self.click_button.center_x = self.player.center_x + 200
        self.click_button.center_y = 250
        self.button_list.append(self.click_button)

        self.button_spawned = True
        self.button_active = True

    def update_animation(self, delta_time):
        self.animation_timer += delta_time
        if self.animation_timer > 0.1:
            self.animation_timer = 0
            self.animation_frame += 1
            if self.animation_frame >= len(self.animations[self.current_animation]):
                if self.current_animation == "jump" and self.physics_engine.can_jump():
                    self.animation_frame = len(self.animations["jump"]) - 1
                else:
                    self.animation_frame = 0
            self.player.texture = self.animations[self.current_animation][self.animation_frame]

    def on_draw(self):
        self.clear()

        camera_x = self.player.center_x - SCREEN_WIDTH // 2

        for layer in self.background_layers:
            offset_x = -(camera_x * layer['speed']) % layer['width']

            for i in range(-1, 2):
                arcade.draw_texture_rect(
                    layer['texture'],
                    arcade.XYWH(
                        offset_x + i * layer['width'],
                        SCREEN_HEIGHT / 2 + 100,
                        layer['width'],
                        layer['height']
                    )
                )

        self.camera.use()
        self.ground_list.draw()

        if self.button_active:
            self.button_list.draw()

        self.player_list.draw()

        for effect in self.click_effects:
            effect.draw()

        self.ctx.projection_2d = 0, SCREEN_WIDTH, 0, SCREEN_HEIGHT

        if self.welcome_timer > 0 or self.welcome_fading:
            alpha = int(self.welcome_alpha * 255)
            self.welcome_text.color = (255, 255, 255, alpha)
            self.welcome_text.draw()

        if self.button_active:
            counter_x = self.click_button.center_x
            counter_y = self.click_button.center_y + 100

            arcade.draw_text(
                f"Клики: {self.total_clicks}",
                counter_x,
                counter_y,
                arcade.color.BLACK,
                24,
                anchor_x="center",
                anchor_y="center",
                bold=True
            )

    def on_update(self, delta_time):
        if self.left_pressed and not self.right_pressed:
            self.player.change_x = -PLAYER_MOVEMENT_SPEED
        elif self.right_pressed and not self.left_pressed:
            self.player.change_x = PLAYER_MOVEMENT_SPEED
        else:
            self.player.change_x = 0

        self.physics_engine.update()
        self.update_animation(delta_time)

        self.click_effects = [effect for effect in self.click_effects if effect.update()]

        if self.physics_engine.can_jump():
            self.current_animation = "walk" if abs(self.player.change_x) > 0.5 else "idle"
        else:
            self.current_animation = "jump"

        if self.welcome_timer > 0:
            self.welcome_timer -= delta_time
            if self.welcome_timer <= 0:
                self.welcome_fading = True

        if self.welcome_fading:
            self.welcome_alpha -= delta_time * 0.5
            if self.welcome_alpha <= 0:
                self.welcome_alpha = 0
                self.welcome_fading = False
                if not self.button_spawned:
                    self.spawn_click_button()

        camera_x = self.player.center_x - SCREEN_WIDTH / 2
        camera_y = self.player.center_y - SCREEN_HEIGHT / 2

        camera_x = max(-4000 + SCREEN_WIDTH / 2, min(camera_x, 4000 - SCREEN_WIDTH / 2))
        camera_y = max(0, min(camera_y, 500 - SCREEN_HEIGHT / 2))

        self.camera.position = (camera_x + SCREEN_WIDTH / 2, camera_y + SCREEN_HEIGHT / 2)
        self.gui_camera.position = (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)

    def on_key_press(self, key, modifiers):
        if key in (arcade.key.LEFT, arcade.key.A):
            self.left_pressed = True
        elif key in (arcade.key.RIGHT, arcade.key.D):
            self.right_pressed = True
        elif key in (arcade.key.UP, arcade.key.W, arcade.key.SPACE):
            if self.physics_engine.can_jump():
                self.player.change_y = 20
                self.up_pressed = True

    def on_key_release(self, key, modifiers):
        if key in (arcade.key.LEFT, arcade.key.A):
            self.left_pressed = False
        elif key in (arcade.key.RIGHT, arcade.key.D):
            self.right_pressed = False
        elif key in (arcade.key.UP, arcade.key.W, arcade.key.SPACE):
            self.up_pressed = False

    def create_click_effect(self, x, y):
        effect = ClickEffect(x, y)
        self.click_effects.append(effect)

    def on_mouse_press(self, x, y, button, modifiers):
        if not self.button_active:
            return

        camera_x = self.player.center_x - SCREEN_WIDTH // 2
        world_x = x + camera_x
        world_y = y

        button_left = self.click_button.center_x - 50
        button_right = self.click_button.center_x + 50
        button_bottom = self.click_button.center_y - 50
        button_top = self.click_button.center_y + 50

        if (button_left <= world_x <= button_right and
                button_bottom <= world_y <= button_top):

            current_time = time.time()
            if current_time - self.last_button_press > 0.1:
                self.total_clicks += 1
                self.last_button_press = current_time

                if self.click_sounds:
                    sound = self.click_sounds[self.current_click_sound]
                    arcade.play_sound(sound, volume=0.5)
                    self.current_click_sound = (self.current_click_sound + 1) % len(self.click_sounds)

                self.create_click_effect(world_x, world_y)

    def on_close(self):
        if self.music_player:
            arcade.stop_sound(self.music_player)
        super().on_close()
        self.menu_root.deiconify()


class ClickBait:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("ClickBait")
        self.root.attributes('-fullscreen', True)

        self.music_playing = True
        self.music_thread = None
        self.stop_flag = threading.Event()

        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.music_dir = os.path.join(self.base_dir, "assets", "music", "menu")
        os.makedirs(self.music_dir, exist_ok=True)

        self.canvas = tk.Canvas(self.root, bg='black')
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.users_file = os.path.join(self.base_dir, "users.json")
        self.stars, self.particles = [], []
        self.current_user = None
        self.buttons = []

        self.load_music()
        self.create_stars()
        self.show_register()
        self.animate()
        self.root.mainloop()

    def load_music(self):
        self.music_file = None
        for name in ["menu_music.mp3", "bg_music.mp3", "music.mp3"]:
            path = os.path.join(self.music_dir, name)
            if os.path.exists(path):
                self.music_file = path
                start_menu_music(self.music_file)
                return

    def toggle_music(self):
        self.music_playing = not self.music_playing
        if self.music_playing:
            if self.music_file:
                start_menu_music(self.music_file)
        else:
            stop_menu_music()

    def create_stars(self):
        w, h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        for _ in range(35):
            x = random.randint(0, w)
            y = random.randint(-h, h)
            self.add_star(x, y)

    def add_star(self, x=None, y=None):
        w, h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x = x or random.randint(0, w)
        y = y or random.randint(-h, h)
        size = random.randint(8, 15)
        speed = random.uniform(2, 4)
        rotation = random.uniform(0, 2 * math.pi)

        points = []
        for i in range(5):
            angle = rotation + math.pi / 2 + i * 2 * math.pi / 5
            points.extend([x + size * math.cos(angle), y + size * math.sin(angle)])
            angle += math.pi / 5
            points.extend([x + size / 2 * math.cos(angle), y + size / 2 * math.sin(angle)])

        star_id = self.canvas.create_polygon(points, fill='white', outline='', tags='star')
        trail_len = random.randint(10, 20)
        trail_id = self.canvas.create_line(x, y, x, y - trail_len, fill='white', width=5, tags='star', stipple='gray50')

        self.stars.append({
            'id': star_id, 'trail': trail_id, 'x': x, 'y': y, 'size': size, 'speed': speed,
            'trail_length': trail_len, 'rotation': rotation, 'rotation_speed': random.uniform(-0.05, 0.05)
        })

    def explode_star(self, star):
        for _ in range(12):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(1, 3)
            size = random.randint(2, 5)
            dx, dy = math.cos(angle) * speed, math.sin(angle) * speed

            particle = self.canvas.create_oval(
                star['x'], star['y'], star['x'] + size, star['y'] + size,
                fill=random.choice(['white', '#ffffaa', '#ffaaaa']), outline='', tags='particle'
            )
            self.particles.append({
                'id': particle, 'x': star['x'], 'y': star['y'],
                'dx': dx, 'dy': dy, 'life': random.randint(20, 40), 'size': size
            })

        self.canvas.delete(star['id'])
        self.canvas.delete(star['trail'])
        self.stars.remove(star)

        w = self.root.winfo_screenwidth()
        self.add_star(random.randint(0, w), random.randint(-100, -30))

    def update_star(self, star):
        star['y'] += star['speed']
        star['rotation'] += star['rotation_speed']

        self.canvas.coords(star['trail'], star['x'], star['y'], star['x'], star['y'] - star['trail_length'])

        points = []
        for i in range(5):
            angle = star['rotation'] + math.pi / 2 + i * 2 * math.pi / 5
            points.extend([star['x'] + star['size'] * math.cos(angle), star['y'] + star['size'] * math.sin(angle)])
            angle += math.pi / 5
            points.extend(
                [star['x'] + star['size'] / 2 * math.cos(angle), star['y'] + star['size'] / 2 * math.sin(angle)])

        self.canvas.coords(star['id'], *points)

        if star['y'] > self.root.winfo_screenheight() - 30:
            self.explode_star(star)

    def animate(self):
        for star in self.stars[:]:
            self.update_star(star)

        for p in self.particles[:]:
            p['x'] += p['dx']
            p['y'] += p['dy']
            p['life'] -= 1
            self.canvas.move(p['id'], p['dx'], p['dy'])

            if p['life'] % 5 == 0:
                p['size'] = max(1, p['size'] - 1)
                self.canvas.coords(p['id'], p['x'], p['y'], p['x'] + p['size'], p['y'] + p['size'])

            if p['life'] <= 0:
                self.canvas.delete(p['id'])
                self.particles.remove(p)

        self.root.after(30, self.animate)

    def clear_ui(self):
        for item in self.canvas.find_withtag('ui'):
            self.canvas.delete(item)

    def clear_buttons(self):
        for btn in self.buttons:
            try:
                btn.destroy()
            except:
                pass
        self.buttons = []

    def show_register(self):
        self.clear_ui()
        self.clear_buttons()

        w, h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        cy = h // 2

        self.canvas.create_text(w // 2 - 70, cy - 100, text='Click', font=('Arial', 48, 'bold'), fill='white',
                                tags='ui')
        self.canvas.create_text(w // 2 + 50, cy - 100, text='Bait', font=('Arial', 48, 'bold'), fill='red', tags='ui')
        self.canvas.create_text(w // 2, cy - 20, text='Введите ник:', font=('Arial', 20), fill='white', tags='ui')

        self.nick_entry = tk.Entry(self.root, font=('Arial', 16), justify='center', bg='#222', fg='white', bd=0)
        self.nick_entry.place(relx=0.5, y=cy + 20, anchor='center', width=300, height=40)
        self.nick_entry.focus()

        btn = tk.Button(self.root, text='Войти', font=('Arial', 14, 'bold'), bg='#666', fg='white', bd=2,
                        command=self.enter_game)
        btn.place(relx=0.5, y=cy + 90, anchor='center', width=200, height=50)
        self.buttons.append(btn)

        self.nick_entry.bind('<Return>', lambda e: self.enter_game())

    def enter_game(self):
        nick = self.nick_entry.get().strip()
        if nick:
            try:
                users = {}
                if os.path.exists(self.users_file):
                    with open(self.users_file, 'r', encoding='utf-8') as f:
                        users = json.load(f)
                users[nick] = users.get(nick, {'score': 0, 'games': 0, 'total_clicks': 0})
                with open(self.users_file, 'w', encoding='utf-8') as f:
                    json.dump(users, f, indent=2, ensure_ascii=False)
                self.current_user = nick
                self.nick_entry.destroy()
                self.show_menu()
            except:
                with open(self.users_file, 'w', encoding='utf-8') as f:
                    json.dump({nick: {'score': 0, 'games': 0, 'total_clicks': 0}}, f, indent=2, ensure_ascii=False)
                self.current_user = nick
                self.nick_entry.destroy()
                self.show_menu()

    def show_menu(self):
        self.clear_ui()
        self.clear_buttons()

        w, h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        cy = h // 2

        self.canvas.create_text(w // 2 - 70, cy - 150, text='Click', font=('Arial', 48, 'bold'), fill='white',
                                tags='ui')
        self.canvas.create_text(w // 2 + 50, cy - 150, text='Bait', font=('Arial', 48, 'bold'), fill='red', tags='ui')
        self.canvas.create_text(w // 2, cy - 70, text=f'Игрок: {self.current_user}', font=('Arial', 20), fill='yellow',
                                tags='ui')

        btn_y = cy + 10

        btn = tk.Button(self.root, text='🎮 Играть', bg='#666', fg='white', bd=2, font=('Arial', 16),
                        command=self.start_game, width=15, height=2)
        btn.place(relx=0.35, y=btn_y, anchor='center')
        self.buttons.append(btn)

        btn = tk.Button(self.root, text='🎵 Музыка', bg='#666', fg='white', bd=2, font=('Arial', 16),
                        command=self.open_music_settings, width=15, height=2)
        btn.place(relx=0.65, y=btn_y, anchor='center')
        self.buttons.append(btn)

        btn = tk.Button(self.root, text='Выход', bg='#666', fg='white', bd=2, font=('Arial', 12),
                        command=self.root.destroy, width=10, height=1)
        btn.place(relx=0.5, y=cy + 100, anchor='center')
        self.buttons.append(btn)

    def start_game(self):
        user = self.current_user
        stop_menu_music()
        self.root.withdraw()

        game = GameView(player_name=user, menu_root=self.root)
        game.setup()
        arcade.run()

    def open_music_settings(self):
        self.clear_ui()
        self.clear_buttons()

        w, h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        cy = h // 2

        self.canvas.create_text(w // 2, cy - 150, text='Музыка', font=('Arial', 36, 'bold'), fill='white', tags='ui')

        music_text = '🔇 Выключить музыку' if self.music_playing else '🔈 Включить музыку'
        btn = tk.Button(self.root, text=music_text, bg='#666', fg='white', bd=2,
                        font=('Arial', 16), command=self.toggle_music_and_refresh, width=25, height=2)
        btn.place(relx=0.5, y=cy - 70, anchor='center')
        self.buttons.append(btn)

        btn = tk.Button(self.root, text='← Назад', bg='#666', fg='white', bd=2,
                        font=('Arial', 12), command=self.show_menu, width=10, height=1)
        btn.place(relx=0.5, y=cy + 120, anchor='center')
        self.buttons.append(btn)

    def toggle_music_and_refresh(self):
        self.toggle_music()
        self.open_music_settings()


if __name__ == "__main__":
    ClickBait()