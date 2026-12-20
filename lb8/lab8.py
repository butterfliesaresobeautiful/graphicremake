"""Интерполяция изображений. Общее задание."""
import argparse
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
import numpy as np
from PIL import Image, ImageTk

DEMO = Path(__file__).parent / "images/source.png"
PRESETS = {
    "identity": (1, 1, 0, 0, 0),
    "scale-up": (1.7, 1.4, 0, 0, 0),
    "scale-down": (0.55, 0.65, 0, 0, 0),
    "rotate-positive": (1, 1, 28, 0, 0),
    "rotate-negative": (1, 1, -17, 0, 0),
    "shear-positive": (1, 1, 0, 0.45, 0.15),
    "shear-negative": (1, 1, 0, -0.35, 0.10),
    "combined": (1.25, 0.9, 28, 0.25, -0.1),
}
NAMES = ("nearest", "bilinear", "bicubic")


def read_rgb(path):
    with Image.open(path) as im:
        rgba = im.convert("RGBA")
        rgb = Image.new("RGB", im.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
        return rgb


def save(folder, images, metrics):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    for name, img in images.items():
        img.save(folder / (name + ".png"))
    (folder / "metrics.json").write_text(json.dumps(metrics, indent=2))


def geometry(w, h, sx, sy, angle, hx, hy):
    if not (0.05 <= sx <= 8 and 0.05 <= sy <= 8):
        raise ValueError("Масштаб должен быть от 0,05 до 8")
    if not (abs(angle) <= 360 and abs(hx) <= 3 and abs(hy) <= 3):
        raise ValueError("Проверьте угол (±360°) и скосы (±3)")
    if abs(1-hx*hy) < 0.01:
        raise ValueError("Скос вырожден или близок к вырожденному")
    t = math.radians(angle)
    c, s = math.cos(t), math.sin(t)
    a, b = sx*(c-hy*s), sy*(hx*c-s)
    d, e = sx*(s+hy*c), sy*(hx*s+c)
    det = a*e-b*d
    dx, dy = abs(a)*w + abs(b)*h, abs(d)*w + abs(e)*h
    width, height = math.ceil(dx-1e-9), math.ceil(dy-1e-9)
    if width*height > 16_000_000 or max(width, height) > 8192:
        raise ValueError("Уменьшите изображение или масштаб")
    return width, height, dx, dy, (e/det, -b/det, -d/det, a/det)


def cubic_terms(x, y, a, b):
    # Коэффициенты c1…c16 и смещения узлов из раздела 3.
    yield 0, 0, (a-1)*(a-2)*(a+1)*(b-1)*(b-2)*(b+1)/4
    yield 0, 1, -a*(a-2)*(a+1)*(b-1)*(b-2)*(b+1)/4
    yield 1, 0, b*(a-1)*(a-2)*(a+1)*(b-2)*(b+1)/4
    yield 1, 1, a*b*(a-2)*(a+1)*(b-2)*(b+1)/4
    yield 0, -1, -a*(a-1)*(a-2)*(b-1)*(b-2)*(b+1)/12
    yield -1, 0, -b*(a-1)*(a-2)*(a+1)*(b-1)*(b-2)/12
    yield 1, -1, a*b*(a-1)*(a-2)*(b-2)*(b+1)/12
    yield -1, 1, a*b*(a-2)*(a+1)*(b-1)*(b-2)/12
    yield 0, 2, a*(a-1)*(a+1)*(b-1)*(b-2)*(b+1)/12
    yield 2, 0, b*(a-1)*(a-2)*(a+1)*(b-1)*(b+1)/12
    yield -1, -1, a*b*(a-1)*(a-2)*(b-1)*(b-2)/36
    yield 1, 2, -a*b*(a-1)*(a+1)*(b-2)*(b+1)/12
    yield 2, 1, -a*b*(a-2)*(a+1)*(b-1)*(b+1)/12
    yield -1, 2, -x*y*(a-1)*(a+1)*(b-1)*(b-2)/36
    yield 2, -1, -a*b*(a-1)*(a-2)*(b-1)*(b+1)/36
    yield 2, 2, a*b*(a-1)*(a+1)*(b-1)*(b+1)/36


def interpolate(rgb, x, y):
    h, w = rgb.shape[:2]
    l = np.floor(x).astype(int)
    k = np.floor(y).astype(int)
    a, b = x-l, y-k

    def pixel(i, j):
        return rgb[np.clip(k+j, 0, h-1), np.clip(l+i, 0, w-1)]

    nearest = pixel(a >= 0.5, b >= 0.5)
    linear = (((1-a)*(1-b))[:, None]*pixel(0, 0)
              + (a*(1-b))[:, None]*pixel(1, 0)
              + ((1-a)*b)[:, None]*pixel(0, 1)
              + (a*b)[:, None]*pixel(1, 1))
    cubic = np.zeros_like(linear)
    for i, j, weight in cubic_terms(x, y, a, b):
        cubic += weight[:, None]*pixel(i, j)
    return nearest, linear, cubic


def transform(src, params):
    rgb = np.asarray(src)
    w, h = src.size
    width, height, dx, dy, inv = geometry(w, h, *params)
    a, b, d, e = inv
    outputs = [np.full((height, width, 3), 255, np.uint8) for _ in NAMES]
    covered = clipped = 0
    errors = np.zeros(3)
    for top in range(0, height, 32):
        j, i = np.mgrid[top:min(top+32, height), :width]
        u, v = i+0.5-dx/2, j+0.5-dy/2
        x, y = a*u+b*v+w/2-0.5, d*u+e*v+h/2-0.5
        inside = (x >= -0.5) & (x < w-0.5) & (y >= -0.5) & (y < h-0.5)
        covered += int(inside.sum())
        values = interpolate(rgb, x[inside], y[inside])
        clipped += int(((values[2] < 0) | (values[2] > 255)).sum())
        colors = [np.rint(np.clip(z, 0, 255)).astype(int) for z in values]
        for out, color in zip(outputs, colors):
            out[j[inside], i[inside]] = color
        for n, (p, q) in enumerate(((0, 1), (0, 2), (1, 2))):
            errors[n] += np.abs(colors[p]-colors[q]).sum()
    if not covered:
        raise ValueError("Нет пикселей внутри изображения")
    stats = dict(size=[width, height], parameters=params, covered=covered,
                 clipped=clipped, mae=(errors/(3*covered)).tolist())
    return {k: Image.fromarray(im) for k, im in zip(NAMES, outputs)}, stats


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
        root.title("ЛБ 8   •   Интерполяция изображений")
        root.geometry("1120x830")
        root.minsize(950, 610)
        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        self.fields = []
        for name in ("Sx", "Sy", "Угол, °", "hx", "hy"):
            ttk.Label(bar, text=name).pack(side="left", padx=4)
            var = tk.StringVar()
            ttk.Entry(bar, width=6, textvariable=var).pack(side="left")
            self.fields.append(var)
        for title, func in (("Открыть…", self.open), ("Демо", lambda: self.open(DEMO)),
                            ("Преобразовать", self.build), ("Сохранить…", self.export)):
            ttk.Button(bar, text=title, width=0, command=func).pack(
                side="left", expand=True, fill="x", padx=3)
        row = ttk.Frame(root, padding=(12, 2))
        row.pack(fill="x")
        self.menu = ttk.Combobox(row, width=23, state="readonly",
                                 values=["1. Без преобразования", "2. Увеличение",
                                         "3. Уменьшение", "4. Поворот +28°",
                                         "5. Поворот −17°", "6. Скос вправо",
                                         "7. Скос влево", "8. Композиция"])
        self.menu.pack(side="left")
        self.menu.current(7)
        self.menu.bind("<<ComboboxSelected>>", self.preset)
        self.zoom = tk.BooleanVar()
        ttk.Checkbutton(row, text="Пиксели ×6", variable=self.zoom,
                        command=self.show).pack(side="left", padx=10)
        self.status = tk.StringVar()
        ttk.Label(row, textvariable=self.status).pack(side="left")
        grid = ttk.Frame(root)
        grid.pack(fill="both", expand=True, padx=8, pady=6)
        self.labels = {}
        for i, title in enumerate(("Источник", "Ближайший сосед",
                                   "Билинейная", "Бикубическая   •   c1…c16")):
            box = ttk.LabelFrame(grid, text=" "+title+" ")
            box.grid(row=i//2, column=i%2, sticky="nsew", padx=5, pady=5)
            grid.columnconfigure(i%2, weight=1, uniform="col")
            grid.rowconfigure(i//2, weight=1, uniform="row")
            label = ttk.Label(box, anchor="center")
            label.pack(expand=True, fill="both")
            self.labels[("source", *NAMES)[i]] = label
            label.bind("<Configure>", self.show)
        self.src = read_rgb(DEMO)
        self.images = {}
        self.preset()

    def preset(self, event=None):
        params = list(PRESETS.values())[self.menu.current()]
        for var, x in zip(self.fields, params):
            var.set(x)
        self.build()

    def open(self, path=None):
        name = path or filedialog.askopenfilename()
        if name:
            try:
                self.src = read_rgb(name)
                self.images = {}
                self.show()
                self.build()
            except OSError as err:
                self.status.set(str(err))

    def build(self):
        try:
            params = [float(v.get().replace(",", ".")) for v in self.fields]
            self.images, self.stats = transform(self.src, params)
            w, h = self.stats["size"]
            e1, e2, _ = self.stats["mae"]
            self.status.set(f'{w} × {h}    •    MAE к соседу   {e1:.2f}  /  {e2:.2f}'
                            f'    •    Каналов вне диапазона   {self.stats["clipped"]}')
            self.show()
        except ValueError as err:
            self.status.set(str(err))

    def show(self, event=None):
        for key, label in self.labels.items():
            if key != "source" and key not in self.images:
                label.configure(image="")
                continue
            im = (self.src if key == "source" else self.images[key]).copy()
            w, h = max(1, label.winfo_width()-4), max(1, label.winfo_height()-4)
            if self.zoom.get():
                x, y = im.width//2, im.height//2
                dx, dy = max(1, w//12), max(1, h//12)
                im = im.crop((max(0, x-dx), max(0, y-dy), min(im.width, x+dx),
                              min(im.height, y+dy)))
                im = im.resize((im.width*6, im.height*6), Image.Resampling.NEAREST)
            else:
                im.thumbnail((w, h))
            label.photo = ImageTk.PhotoImage(im)
            label.configure(image=label.photo)

    def export(self):
        if self.images:
            path = filedialog.askdirectory()
            if path:
                try:
                    save(path, self.images, self.stats)
                    self.status.set("Результаты сохранены")
                except OSError as err:
                    self.status.set(str(err))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--source", default=DEMO)
    parser.add_argument("--suite", action="store_true")
    parser.add_argument("--params", nargs=5, type=float, default=PRESETS["combined"])
    args = parser.parse_args()
    if args.out:
        src = read_rgb(args.source)
        if args.suite:
            for name, params in PRESETS.items():
                save(args.out/name, *transform(src, params))
        else:
            save(args.out, *transform(src, args.params))
    else:
        root = tk.Tk()
        Window(root)
        root.mainloop()
