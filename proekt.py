import json, os, tkinter as tk, random, math
from tkinter import messagebox
import threading
import sys
import time


class ClickBait:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("ClickBait")
        self.root.attributes('-fullscreen', True)

        self.music_playing = True
        self.music_thread = None
        self.stop_flag = threading.Event()

        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.music_dir = os.path.join(self.base_dir, "assets", "music")
        os.makedirs(self.music_dir, exist_ok=True)

        self.canvas = tk.Canvas(self.root, bg='black')
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.users_file = "users.json"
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
        for name in ["bg_music.wav", "music.wav", "bg_music.mp3"]:
            path = os.path.join(self.music_dir, name)
            if os.path.exists(path):
                self.music_file = path
                self.start_music()
                return
        print("Добавьте bg_music.wav в assets/music/")

    def start_music(self):
        if self.music_thread and self.music_thread.is_alive():
            self.stop_flag.set()
            time.sleep(0.1)

        self.stop_flag.clear()
        if self.music_playing:
            self.music_thread = threading.Thread(target=self.music_loop, daemon=True)
            self.music_thread.start()

    def music_loop(self):
        if not self.music_file or not self.music_playing:
            return

        try:
            if sys.platform == "win32":
                import winsound
                winsound.PlaySound(self.music_file,
                                   winsound.SND_FILENAME | winsound.SND_LOOP | winsound.SND_ASYNC)
                while not self.stop_flag.is_set():
                    time.sleep(0.1)
        except:
            pass

    def toggle_music(self):
        self.music_playing = not self.music_playing
        if self.music_playing:
            self.start_music()
        else:
            self.stop_flag.set()
            if sys.platform == "win32":
                try:
                    import winsound
                    winsound.PlaySound(None, winsound.SND_PURGE)
                except:
                    pass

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
        """Взрыв звезды с частицами"""
        # Создаём частицы при взрыве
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

        # Удаляем звезду
        self.canvas.delete(star['id'])
        self.canvas.delete(star['trail'])
        self.stars.remove(star)

        # Создаём новую звезду сверху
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

        # Взрыв когда звезда близко к низу экрана
        if star['y'] > self.root.winfo_screenheight() - 30:  # Ближе к низу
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
        if nick := self.nick_entry.get().strip():
            try:
                users = json.load(open(self.users_file)) if os.path.exists(self.users_file) else {}
                users[nick] = users.get(nick, {'score': 0, 'games': 0})
                json.dump(users, open(self.users_file, 'w'), indent=2)
                self.current_user = nick

                # УДАЛЯЕМ поле ввода и кнопку "Войти"
                self.nick_entry.destroy()
                self.show_menu()

            except:
                json.dump({nick: {'score': 0, 'games': 0}}, open(self.users_file, 'w'), indent=2)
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
                        command=self.show_game_info, width=15, height=2)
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

    def show_game_info(self):
        messagebox.showinfo('Игра', 'Игра в разработке!')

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