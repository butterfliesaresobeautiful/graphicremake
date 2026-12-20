"""Геометрические преобразования. Вариант 8."""
import argparse
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageChops, ImageStat, ImageTk

DEMO = Path(__file__).parent / "images/source.png"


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


def matrix(size, angle, axis):
    if not math.isfinite(angle):
        raise ValueError("Укажите конечный угол поворота")
    if axis not in ("vertical", "horizontal"):
        raise ValueError("Неизвестная ось")
    w, h = size
    x, y = (w-1)/2, (h-1)/2
    t = math.radians(angle % 360)
    c, s = math.cos(t), math.sin(t)
    a, b, d, e = (-c, s, s, c) if axis == "vertical" else (c, -s, -s, -c)
    return a, b, x-a*x-b*y, d, e, y-d*x-e*y


def inverse(m):
    a, b, c, d, e, f = m
    det = a*e - b*d
    if abs(det) < 1e-12:
        raise ValueError("Вырожденная матрица")
    return (e/det, -b/det, (b*f-e*c)/det,
            -d/det, a/det, (c*d-a*f)/det)


def sample(src, back):
    w, h = src.size
    result = Image.new("RGB", (w, h), "white")
    pixels, dest = src.load(), result.load()
    outside = 0
    for j in range(h):
        for i in range(w):
            x, y = back(i, j)
            u, v = round(x), round(y)
            if 0 <= u < w and 0 <= v < h:
                dest[i, j] = pixels[u, v]
            else:
                outside += 1
    return result, outside


def affine(src, forward):
    a, b, c, d, e, f = inverse(forward)
    return sample(src, lambda i, j: (a*i+b*j+c, d*i+e*j+f))


def nonlinear(src):
    columns = [i**(3/5) for i in range(src.width)]
    return sample(src, lambda i, j: (columns[i], j))


def mae(src, restored):
    means = ImageStat.Stat(ImageChops.difference(src, restored)).mean
    return sum(means)/3


def process(src, angle, axis):
    m = matrix(src.size, angle, axis)
    first, n1 = affine(src, m)
    restored, n2 = affine(first, inverse(m))
    power, n3 = nonlinear(src)
    return (dict(affine=first, restored=restored, nonlinear=power),
            dict(size=src.size, angle=angle, axis=axis, matrix=m,
                 outside=[n1, n2, n3], mae=mae(src, restored)))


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
        root.title("ЛБ 6   •   Геометрические преобразования   /   Вариант 8")
        root.geometry("1140x830")
        root.minsize(1010, 710)
        self.angle = tk.StringVar(value="30")
        self.axis = tk.StringVar(value="Вертикаль")
        bar = ttk.Frame(root, padding=10)
        bar.pack(fill="x")
        ttk.Label(bar, text="Угол, ° ").pack(side="left")
        ttk.Entry(bar, width=6, textvariable=self.angle).pack(side="left")
        ttk.Combobox(bar, values=["Вертикаль", "Горизонталь"], state="readonly",
                     width=13, textvariable=self.axis).pack(side="left", padx=5)
        actions = [("Открыть…", self.open), ("Демо", lambda: self.open(DEMO)),
                   ("Поворот и отражение", self.turn), ("Восстановить", self.restore),
                   ("Степень 5/3", self.power), ("Выполнить всё", self.all_steps),
                   ("Сохранить всё…", self.export)]
        for title, func in actions:
            ttk.Button(bar, text=title, width=0, command=lambda f=func: self.run(f)
                       ).pack(side="left", expand=True, fill="x", padx=2)
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=(12, 2)).pack(fill="x")
        grid = ttk.Frame(root)
        grid.pack(expand=True, fill="both", padx=7, pady=7)
        self.labels = {}
        for i, (key, title) in enumerate([("source", "Исходное изображение"),
                                          ("affine", "Поворот и отражение"),
                                          ("restored", "Восстановление"),
                                          ("nonlinear", "i = x′^(5/3),  j = y′")]):
            box = ttk.LabelFrame(grid, text=" "+title+" ")
            box.grid(row=i//2, column=i%2, sticky="nsew", padx=5, pady=5)
            grid.columnconfigure(i%2, weight=1, uniform="col")
            grid.rowconfigure(i//2, weight=1, uniform="row")
            if i:
                ttk.Button(box, text="Сохранить PNG…", command=lambda k=key:
                           self.run(lambda: self.single(k))).pack(side="bottom")
            label = ttk.Label(box, anchor="center")
            label.pack(expand=True, fill="both")
            label.bind("<Configure>", lambda e, k=key: self.show(k))
            self.labels[key] = label
        self.open(DEMO)
        self.run(self.all_steps)

    def show(self, key):
        label = self.labels[key]
        if key not in self.images:
            label.configure(image="", text="Этап не выполнен")
            return
        im = self.images[key].copy()
        im.thumbnail((max(1, label.winfo_width()-4), max(1, label.winfo_height()-4)))
        label.photo = ImageTk.PhotoImage(im)
        label.configure(image=label.photo, text="")

    def run(self, action):
        try:
            action()
            for key in self.labels:
                self.show(key)
        except (OSError, ValueError) as err:
            self.status.set(str(err))

    def open(self, path=None):
        path = path or filedialog.askopenfilename()
        if path:
            self.images = {"source": read_rgb(path)}
            self.status.set(Path(path).name)

    def turn(self):
        angle = float(self.angle.get().replace(",", "."))
        axis = "vertical" if self.axis.get() == "Вертикаль" else "horizontal"
        src = self.images["source"]
        self.m = matrix(src.size, angle, axis)
        self.images["affine"], n = affine(src, self.m)
        self.images.pop("restored", None)
        self.info = f"{angle:g}°   •   {self.axis.get()}   •   Вне кадра {n}"
        self.status.set(self.info)

    def restore(self):
        if "affine" not in self.images:
            raise ValueError("Сначала выполните поворот и отражение")
        result, _ = affine(self.images["affine"], inverse(self.m))
        self.images["restored"] = result
        error = mae(self.images["source"], result)
        self.status.set(f"{self.info}   •   MAE = {error:.6f}")

    def power(self):
        self.images["nonlinear"], _ = nonlinear(self.images["source"])
        self.status.set("Нелинейное преобразование выполнено")

    def all_steps(self):
        self.turn()
        self.power()
        self.restore()

    def single(self, key):
        if key not in self.images:
            raise ValueError("Сначала выполните преобразование")
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG", "*.png")])
        if path:
            self.images[key].save(path, format="PNG")
            self.status.set("Сохранено  •  " + Path(path).name)

    def export(self):
        if len(self.images) != 4:
            raise ValueError("Выполните все три преобразования")
        folder = filedialog.askdirectory()
        if folder:
            for key in ("affine", "restored", "nonlinear"):
                self.images[key].save(Path(folder)/(key+".png"))
            self.status.set("Сохранено три изображения")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out")
    parser.add_argument("--source", default=DEMO)
    parser.add_argument("--angle", type=float, default=30)
    parser.add_argument("--axis", choices=["vertical", "horizontal"], default="vertical")
    args = parser.parse_args()
    if args.out:
        save(args.out, *process(read_rgb(args.source), args.angle, args.axis))
    else:
        root = tk.Tk()
        Window(root)
        root.mainloop()
