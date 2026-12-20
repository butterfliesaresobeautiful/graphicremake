"""Формирование изображения. Вариант 8."""
import argparse
import json
import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageDraw, ImageFont, ImageTk

DEMO = Path(__file__).parent / "images/source.png"
BLUE = "#1262bf"


def read_rgb(path):
    with Image.open(path) as im:
        rgba = im.convert("RGBA")
        rgb = Image.new("RGB", im.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
        return rgb, im.mode


def blank(w, h):
    if not (1 <= w <= 4096 and 1 <= h <= 4096):
        raise ValueError("Допустимые размеры холста от 1 до 4096 пикселей")
    return Image.new("RGB", (w, h), "white")


def transfer(src, canvas, radius, centers=None):
    r = radius
    w, h = canvas.size
    if not 1 <= r <= 2048:
        raise ValueError("Радиус должен быть от 1 до 2048")
    if centers is None:
        if 2*r + 1 > min(src.width//2, src.height//2, w, h):
            raise ValueError("Круг не помещается. Уменьшите радиус")
        centers = r, src.height - 1 - r, w//2, r
    sx, sy, cx, cy = centers
    marked, out = src.copy(), canvas.copy()
    pixels, dest, preview = src.load(), out.load(), marked.load()
    copied = black = border = 0
    for y in range(max(0, cy-r), min(h, cy+r+1)):
        for x in range(max(0, cx-r), min(w, cx+r+1)):
            d = round(math.hypot(x-cx, y-cy))
            if d > r:
                continue
            u, v = sx + x-cx, sy + y-cy
            valid = 0 <= u < src.width and 0 <= v < src.height
            if d == r:
                dest[x, y] = (127, 255, 127)
                if valid:
                    preview[u, v] = (255, 127, 127)
                border += 1
            elif valid:
                dest[x, y] = pixels[u, v]
                copied += 1
            else:
                dest[x, y] = (0, 0, 0)
                black += 1
    if copied + black == 0:
        raise ValueError("Внутренняя область за пределами холста")
    stats = dict(centers=centers, radius=r, copied=copied,
                 black=black, border=border)
    return marked, out, stats


def plot(img, bottom, curve):
    w, h = img.size
    top = max(h//3, bottom + 50)
    if w < 280 or h-top < 200:
        raise ValueError("Для графика нужно больше места под кругом")
    ox, oy = w//2, (top + h-40)//2
    kx, ky = (w-96)/4, (h-40-top)/16

    def point(x, y):
        return round(ox + kx*x), round(oy - ky*y)

    out = img.copy()
    draw = ImageDraw.Draw(out)
    if curve:
        steps = w-96
        xs = [-2 + 4*i/steps for i in range(steps+1)]
        draw.line([point(x, x**3) for x in xs], BLUE, 3)
        return out

    ink = "#253957"
    font = ImageFont.load_default(16)
    for x in range(-2, 3):
        u, v = point(x, 0)
        draw.line((u, top, u, h-40), "#dce4ed")
        draw.line((u, v-4, u, v+4), ink)
        draw.text((u, v+14), str(x), ink, font, anchor="mm")
    for y in range(-8, 9, 2):
        if y:
            u, v = point(0, y)
            draw.line((48, v, w-48, v), "#dce4ed")
            draw.line((u-4, v, u+4, v), ink)
            draw.text((u-8, v), str(y), ink, font, anchor="rm")
    draw.line((48, oy, w-26, oy), ink, 2)
    draw.line((ox, h-40, ox, top-18), ink, 2)
    draw.polygon([(w-26, oy), (w-36, oy-5), (w-36, oy+5)], ink)
    draw.polygon([(ox, top-18), (ox-5, top-8), (ox+5, top-8)], ink)
    draw.text((w-20, oy), "x", ink, font)
    draw.text((ox+10, top-25), "y", ink, font)
    draw.text((48, top-30), "y = x^3", BLUE, ImageFont.load_default(21))
    return out


def stages(src, canvas, radius, centers=None):
    marked, circle, stats = transfer(src, canvas, radius, centers)
    bottom = stats["centers"][3] + radius
    yield marked, circle, stats
    axes = plot(circle, bottom, False)
    yield marked, axes, stats
    yield marked, plot(axes, bottom, True), stats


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
        root.title("ЛБ 2   •   Формирование изображений   /   Вариант 8")
        root.geometry("1120x690")
        root.minsize(980, 600)
        self.path = DEMO
        self.src, _ = read_rgb(DEMO)
        self.fields = []
        row = ttk.Frame(root, padding=10)
        row.pack(fill="x")
        for name, value in zip(("Ширина", "Высота", "R", "X исх.", "Y исх.",
                                "X нов.", "Y нов."), (1000, 720, 70, 70, 529, 500, 70)):
            ttk.Label(row, text=name).pack(side="left", padx=4)
            var = tk.StringVar(value=value)
            ttk.Entry(row, width=6, textvariable=var).pack(side="left")
            self.fields.append(var)
        self.auto = tk.BooleanVar(value=True)
        ttk.Checkbutton(row, text="Центры по варианту", variable=self.auto,
                        command=self.toggle).pack(side="right")
        self.inputs = row.winfo_children()[7:14:2]
        self.toggle()
        bar = ttk.Frame(root, padding=(10, 2))
        bar.pack(fill="x")
        for i, title in enumerate(("1  Создать", "2  Открыть…", "3  Перенос",
                                   "4  Оси", "5  График", "6  Сохранить…",
                                   "Выполнить всё", "Демо")):
            ttk.Button(bar, text=title, width=0, command=lambda n=i: self.act(n)
                       ).pack(side="left", expand=True, fill="x", padx=2)
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=12,
                  foreground="#154c89").pack(fill="x")
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.frames = []
        for title in ("Источник и результат", "Этапы"):
            frame = ttk.Frame(self.tabs)
            self.tabs.add(frame, text=title)
            self.frames.append(frame)
        self.tabs.bind("<Configure>", lambda e: self.show())
        self.act(0)

    def toggle(self):
        for field in self.inputs:
            field.configure(state="readonly" if self.auto.get() else "normal")

    def act(self, step):
        try:
            if step == 5:
                name = filedialog.asksaveasfilename(defaultextension=".png",
                                                     filetypes=[("PNG", "*.png")])
                if name:
                    if Path(name).exists() and Path(name).samefile(self.path):
                        raise ValueError("Выберите файл, отличный от исходного")
                    self.images[-1].save(name, format="PNG")
                    self.status.set("Сохранено  •  " + Path(name).name)
                return
            if step in (1, 7):
                path = DEMO if step == 7 else filedialog.askopenfilename()
                if not path:
                    return
                src, mode = read_rgb(path)
                self.src, self.path = src, Path(path)
                self.status.set(f"{self.path.name}   •   {src.size}   •   {mode} → RGB")
                self.images = self.images[:1]
                self.marked = src
            elif step in (0, 6):
                w, h = [int(x.get()) for x in self.fields[:2]]
                self.images = [blank(w, h)]
                self.marked = self.src
                self.status.set(f"Белый холст   •   {w} × {h}   •   RGB")
            if step in (2, 6):
                r = int(self.fields[2].get())
                coords = None if self.auto.get() else tuple(
                    int(x.get()) for x in self.fields[3:])
                self.steps = stages(self.src, self.images[0], r, coords)
                self.images = self.images[:1]
            if step in (2, 3, 4, 6):
                if step != 6 and len(self.images) != step-1:
                    raise ValueError("Выполните этапы с переноса по порядку")
                for _ in range(3 if step == 6 else 1):
                    self.marked, result, s = next(self.steps)
                    self.images.append(result)
                    for field, x in zip(self.fields[3:], s["centers"]):
                        field.set(x)
                    self.status.set(f'Скопировано RGB   {s["copied"]}     •     '
                                    f'Контур   {s["border"]}     •     '
                                    f'Вне источника   {s["black"]}')
        except (ValueError, OSError, StopIteration) as err:
            self.status.set(str(err) or "Повторите перенос")
        self.show()

    def show(self):
        names = ["Белый холст", "Круг", "Оси", "График y = x³"]
        pair = [(self.path.name, self.marked),
                (names[len(self.images)-1], self.images[-1])]
        for frame, items in zip(self.frames, (pair, zip(names, self.images))):
            for child in frame.winfo_children():
                child.destroy()
            rows = 1 if frame == self.frames[0] else 2
            w = max(1, self.tabs.winfo_width()//2 - 26)
            h = max(1, (self.tabs.winfo_height()-35)//rows - 48)
            for i, (name, img) in enumerate(items):
                box = ttk.LabelFrame(frame, text=f" {name}   {img.width} × {img.height} ")
                box.grid(row=i//2, column=i%2, padx=6, pady=4, sticky="nsew")
                preview = img.copy()
                preview.thumbnail((w, h))
                label = ttk.Label(box)
                label.photo = ImageTk.PhotoImage(preview)
                label.configure(image=label.photo)
                label.pack(expand=True, padx=3, pady=3)
                frame.columnconfigure(i%2, weight=1, uniform="pair")
                frame.rowconfigure(i//2, weight=1, uniform="row")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--source", type=Path, default=DEMO)
    parser.add_argument("--size", type=int, nargs=2, default=(1000, 720))
    parser.add_argument("--radius", type=int, default=70)
    parser.add_argument("--centers", type=int, nargs=4)
    args = parser.parse_args()
    if args.out:
        src, _ = read_rgb(args.source)
        canvas = blank(*args.size)
        results = list(stages(src, canvas, args.radius, args.centers))
        marked, _, stats = results[0]
        args.out.mkdir(exist_ok=True, parents=True)
        files = dict(blank=canvas, marked=marked, transferred=results[0][1],
                     axes=results[1][1], result=results[2][1])
        for name, im in files.items():
            path = args.out / (name + ".png")
            if path.exists() and path.samefile(args.source):
                parser.error("Нельзя заменить исходный файл")
            im.save(path)
        (args.out / "metrics.json").write_text(json.dumps(stats, indent=2))
    else:
        root = tk.Tk()
        Window(root)
        root.mainloop()
