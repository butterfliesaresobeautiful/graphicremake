"""Растеризация окружности и треугольника Рёло."""
import argparse
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
from PIL import Image, ImageDraw, ImageTk

METHODS = ("equation", "parametric", "bresenham", "native")
TITLES = ("Уравнение", "Параметрический метод", "Брезенхем", "ImageDraw.arc")
COLORS = ("#1962be", "#cb390c", "#07835e", "#7536a2")


def arcs(x, y, r, circle):
    if not 1 <= r <= 2048:
        raise ValueError("Ширина или радиус должны быть от 1 до 2048")
    if circle:
        return [(x, y, 0, 360)]
    a = r / math.sqrt(3)
    return [(x, y-a, 60, 120), (x-r/2, y+a/2, 300, 360),
            (x+r/2, y+a/2, 180, 240)]


def equation(r):
    for x in range(r+1):
        y = round(math.sqrt(r*r - x*x))
        if x > y:
            break
        yield x, y


def bresenham(r):
    x, y, delta = 0, r, 2-2*r
    while x <= y:
        yield x, y
        d1, d2 = 2*(delta+y)-1, 2*(delta-x)-1
        if delta < 0 and d1 <= 0:
            x += 1
            delta += 2*x+1
        elif delta > 0 and d2 > 0:
            y -= 1
            delta += 1-2*y
        else:
            x += 1
            y -= 1
            delta += 2*(x-y)


def reflect(octant, cx, cy, start, end):
    for x, y in octant:
        for a, b in ((x, y), (y, x)):
            for u in (a, -a):
                for v in (b, -b):
                    angle = math.degrees(math.atan2(v, u))
                    if (angle-start) % 360 <= end-start:
                        yield cx+u, cy+v


def parametric(cx, cy, r, start, end):
    t = math.radians(start)
    while t < math.radians(end):
        yield round(cx+r*math.cos(t)), round(cy+r*math.sin(t))
        t += 1/r
    t = math.radians(end)
    yield round(cx+r*math.cos(t)), round(cy+r*math.sin(t))


def masks(size, x, y, r, circle):
    layers = [Image.new("L", size) for _ in METHODS]
    parts = arcs(x, y, r, circle)
    for ax, ay, lo, hi in parts:
        cx, cy = round(ax), round(ay)
        box = (cx-r, cy-r, cx+r, cy+r)
        ImageDraw.Draw(layers[3]).arc(box, lo, hi, 255)
        for idx, points in [(0, reflect(equation(r), cx, cy, lo, hi)),
                            (1, parametric(ax, ay, r, lo, hi)),
                            (2, reflect(bresenham(r), cx, cy, lo, hi))]:
            for u, v in points:
                if 0 <= u < size[0] and 0 <= v < size[1]:
                    layers[idx].putpixel((u, v), 255)
    if not circle:
        for layer in layers:
            for a, b, _, _ in parts:
                ImageDraw.Draw(layer).point((round(a), round(b)), 255)
    return layers


def render(bg, x=320, y=240, r=280, circle=False):
    if not (0 <= x < bg.width and 0 <= y < bg.height):
        raise ValueError("Укажите центр внутри фона")
    layers = masks(bg.size, x, y, r, circle)
    result = {}
    stats = {}
    coverage = Image.new("L", bg.size)
    from PIL import ImageChops
    overlay = bg.copy()
    for key, color, mask in zip(METHODS, COLORS, layers):
        stats[key] = mask.histogram()[255]
        coverage = ImageChops.add(coverage, mask.point(lambda p: p//255))
        result[key] = bg.copy()
        result[key].paste(color, mask=mask)
        overlay.paste(color, mask=mask)
    counts = coverage.histogram()
    stats["common"] = counts[4]
    stats["different"] = sum(counts[1:4])
    if not stats["common"] + stats["different"]:
        raise ValueError("Контур вне фона. Уменьшите размер фигуры")
    common = coverage.point(lambda p: 255 if p == 4 else 0)
    overlay.paste("black", mask=common)
    diff = Image.new("RGB", bg.size, "white")
    diff.paste("#d62229", mask=coverage.point(lambda p: 255 if p else 0))
    diff.paste("#8392a1", mask=common)
    zoom = Image.new("RGB", (512, 512), "white")
    u, v = x+round(r*(0.7 if circle else 0.366)), y+round(
        r*(0.71 if circle else -0.211))
    if not (0 <= u < bg.width and 0 <= v < bg.height):
        u, v = next((j, i) for i in range(bg.height) for j in range(bg.width)
                    if coverage.getpixel((j, i)))
    for i, img in enumerate(result.values()):
        tile = img.crop((u-16, v-16, u+16, v+16))
        zoom.paste(tile.resize((256, 256), Image.Resampling.NEAREST),
                   (256*(i%2), 256*(i//2)))
    draw = ImageDraw.Draw(zoom)
    draw.line((256, 0, 256, 511), "#a0aaba")
    draw.line((0, 256, 511, 256), "#a0aaba")
    result.update(overlay=overlay, difference=diff, zoom=zoom)
    stats.update(x=x, y=y, r=r, circle=circle, zoom=[u, v])
    return result, stats


def save(folder, images, stats):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    for name, img in images.items():
        img.save(folder/(name+".png"))
    (folder/"metrics.json").write_text(json.dumps(stats, indent=2))


def background(path):
    if path:
        with Image.open(path) as im:
            return im.convert("RGB")
    return Image.new("RGB", (640, 480), "white")


class Window:
    def __init__(self, root):
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", font=("DejaVu Sans", 10), background="#f1f5fa",
                        foreground="#163251")
        style.configure("TButton", padding=(6, 7), background="#225b94",
                        foreground="white", borderwidth=0)
        style.map("TButton", background=[("pressed", "#123861"),
                                         ("active", "#1a4879")])
        style.configure("TNotebook.Tab", padding=(14, 6))
        style.map("TNotebook.Tab", background=[("selected", "white")])
        root.title("ЛБ 4   •   Растеризация окружностей   /   Вариант 8")
        root.geometry("1080x840")
        root.minsize(940, 680)
        self.bg = background(None)
        bar = ttk.Frame(root, padding=10)
        bar.pack(fill="x")
        self.circle = tk.BooleanVar()
        ttk.Checkbutton(bar, text="Окружность", variable=self.circle,
                        command=self.build).pack(side="left")
        self.values = []
        for name, val in zip(("X", "Y", "Ширина", "Радиус"), (320, 240, 280, 140)):
            ttk.Label(bar, text=name).pack(side="left", padx=5)
            var = tk.StringVar(value=val)
            ttk.Entry(bar, textvariable=var, width=5).pack(side="left")
            self.values.append(var)
        for name, func in (("Построить", self.build), ("Фон…", self.open),
                           ("Белый фон", lambda: self.load(None)),
                           ("Сохранить…", self.export)):
            ttk.Button(bar, text=name, width=0, command=func).pack(
                side="left", padx=3, expand=True, fill="x")
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=(12, 4)).pack(fill="x")
        self.compare = tk.BooleanVar()
        ttk.Checkbutton(root, text="Наложение, различия и фрагменты ×8",
                        variable=self.compare, command=self.show).pack(pady=5)
        self.grid = ttk.Frame(root)
        self.grid.pack(fill="both", expand=True)
        self.grid.bind("<Configure>", self.show)
        self.build()

    def load(self, path):
        try:
            self.bg = background(path)
            self.values[0].set(self.bg.width//2)
            self.values[1].set(self.bg.height//2)
            self.build()
        except OSError as err:
            self.status.set(str(err))

    def open(self):
        path = filedialog.askopenfilename()
        if path:
            self.load(path)

    def build(self):
        try:
            circle = self.circle.get()
            x, y, r = (int(self.values[i].get()) for i in (0, 1, 3 if circle else 2))
            self.images, self.stats = render(self.bg, x, y, r, circle)
            self.current = self.bg
            title = "Окружность" if circle else "Треугольник Рёло"
            self.status.set(f'{title}   •   R = {r}   •   Центр ({x}, {y})'
                            f'   •   Общих пикселей {self.stats["common"]}'
                            f'   •   Различий {self.stats["different"]}')
            self.show()
        except ValueError as err:
            self.status.set(str(err))

    def show(self, event=None):
        for child in self.grid.winfo_children():
            child.destroy()
        items = [(f"{t}    ·    {self.stats[k]} пикс.", self.images[k])
                 for t, k in zip(TITLES, METHODS)]
        if self.compare.get():
            items = [("Наложение", self.images["overlay"]),
                     ("Различия выделены красным", self.images["difference"]),
                     ("Фрагменты ×8", self.images["zoom"]), ("Фон", self.current)]
        w = max(1, self.grid.winfo_width()//2-30)
        h = max(1, self.grid.winfo_height()//2-44)
        for i, (title, im) in enumerate(items):
            box = ttk.LabelFrame(self.grid, text=" "+title+" ")
            box.grid(row=i//2, column=i%2, sticky="nsew", padx=9, pady=5)
            self.grid.columnconfigure(i%2, weight=1, uniform="col")
            self.grid.rowconfigure(i//2, weight=1, uniform="row")
            thumb = im.copy()
            thumb.thumbnail((w, h), Image.Resampling.LANCZOS)
            lab = ttk.Label(box)
            lab.photo = ImageTk.PhotoImage(thumb)
            lab.configure(image=lab.photo)
            lab.pack(expand=True)

    def export(self):
        folder = filedialog.askdirectory()
        if folder:
            try:
                save(folder, self.images, self.stats)
                self.status.set("Результаты записаны в " + folder)
            except OSError as err:
                self.status.set(str(err))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out")
    parser.add_argument("--source")
    parser.add_argument("--center", type=int, nargs=2, default=(320, 240))
    parser.add_argument("--radius", type=int)
    parser.add_argument("--circle", action="store_true")
    args = parser.parse_args()
    if args.out:
        r = args.radius
        if r is None:
            r = 140 if args.circle else 280
        save(args.out, *render(background(args.source), *args.center, r, args.circle))
    else:
        root = tk.Tk()
        Window(root)
        root.mainloop()
