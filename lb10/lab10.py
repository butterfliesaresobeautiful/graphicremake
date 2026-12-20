"""Кривые и поверхности Безье. Вариант 12."""
import argparse
import json
from math import sin, cos, isfinite
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from PIL import Image, ImageDraw, ImageTk
import bezier as bz

MODES = ("quadratic", "cubic", "surface")
OCEAN, INK, ORANGE, PURPLE = "#006487", "#344e75", "#d75810", "#733baa"


def demo(mode):
    if mode == "surface":
        return [row.copy() for row in bz.GRID], [0.42, 0.6, 16, 12, 4, 3]
    if mode == "quadratic":
        return bz.QUADRATIC.copy(), [0.4, 10, 1, 1]
    return bz.CUBIC.copy(), [0.5, 16, 1, 3]


def project(p, azimuth, tilt):
    if len(p) == 2:
        return p[0], p[1], 0
    x, y, z = p
    a = x*cos(azimuth)-y*sin(azimuth)
    b = x*sin(azimuth)+y*cos(azimuth)
    return a, b*sin(tilt)+z*cos(tilt), z*sin(tilt)-b*cos(tilt)


def render(mode, data, params, size=(860, 590), original=True, refined=True,
           selected=0, view=(-0.52, 0.60), zoom=1, frame=None):
    w, h = size
    points = sum(data, []) if mode == "surface" else data
    projected = [project(p, *view) for p in points]
    if frame is None:
        xs, ys, _ = zip(*projected)
        mx, my = (max(xs)+min(xs))/2, (max(ys)+min(ys))/2
        scale = zoom*min((w-100)/max(1, max(xs)-min(xs)),
                         (h-100)/max(1, max(ys)-min(ys)))
        frame = mx, my, scale
    mx, my, scale = frame

    def xy(p):
        a, b, _ = project(p, *view)
        return round(w+2*(a-mx)*scale), round(h-2*(b-my)*scale)

    img = Image.new("RGB", (2*w, 2*h), "#fcfdff")
    draw = ImageDraw.Draw(img)

    def dot(p, color, radius=4):
        x, y = xy(p)
        r = 2*radius
        draw.ellipse((x-r, y-r, x+r, y+r), color, "white", 2)

    def poly(points, color, width=2):
        if len(points) > 1:
            draw.line([xy(p) for p in points], fill=color, width=width, joint="curve")

    def net(grid, color):
        for row in [*grid, *zip(*grid)]:
            poly(row, color)
        for row in grid:
            for p in row:
                dot(p, color, 3)

    if mode == "surface":
        u, v, nu, nv, cols, rows = params
        samples = bz.mesh(data, nu, nv)
        cells = []
        for j in range(nv):
            for i in range(nu):
                quad = [samples[j][i], samples[j][i+1],
                        samples[j+1][i+1], samples[j+1][i]]
                depth = sum(project(p, *view)[2] for p in quad)
                cells.append((depth, quad))
        for depth, quad in sorted(cells, key=lambda pair: pair[0]):
            z = sum(p[2] for p in quad)/4
            c = min(1, max(0, (z+1)/4))
            fill = (int(54+96*c), int(144+80*c), int(176+53*c))
            rim = [xy(p) for p in quad]
            draw.polygon(rim, fill=fill)
            draw.line(rim + [rim[0]], OCEAN, width=2)
        if original:
            net(data, INK)
        if refined:
            for patch in bz.patches(data, u, v):
                net(patch, ORANGE)
        at = bz.surface(data, u, v)
        dot(at, PURPLE, 7)
        info = dict(point=at, shape=[nu+1, nv+1], cells=nu*nv,
                    degree=[cols-1, rows-1])
    else:
        t, count, segment, step = params
        degree = 2 if mode == "quadratic" else 3
        parts = bz.segments(data, degree)
        control = parts[segment-1]
        levels = bz.levels(control, t)
        samples = bz.curve(parts, count)
        if original:
            poly(data, "#8197b6", 3)
        if refined:
            for side in bz.split(control, t):
                poly(side, ORANGE, 4)
                for p in side:
                    dot(p, ORANGE)
        poly(samples, OCEAN, 6)
        for p in samples:
            dot(p, OCEAN, 2)
        for row in levels[1:step+1]:
            poly(row, PURPLE, 3)
            for p in row:
                dot(p, PURPLE, 5)
        info = dict(segments=len(parts), samples=len(samples), levels=levels,
                    point=levels[-1][0])
    if original:
        for i, p in enumerate(points):
            dot(p, INK, 7 if i == selected else 5)
            if i == selected:
                dot(p, "white", 2)
    small = img.resize(size, Image.Resampling.LANCZOS)
    return small, info, frame, [(x/2, y/2) for x, y in map(xy, points)]


def number(text):
    value = float(text.replace(",", "."))
    if not isfinite(value):
        raise ValueError("Введите конечное число")
    return value


def coordinates(point):
    return "   ".join(f"{x:.5f}".rstrip("0").rstrip(".") for x in point)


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
        root.title("ЛБ 10   •   Кривые и поверхности Безье   /   Вариант 12")
        root.geometry("1210x810")
        root.minsize(1010, 745)
        self.models = {mode: demo(mode) for mode in MODES}
        bar = ttk.Frame(root, padding=10)
        bar.pack(fill="x")
        for mode, title in zip(MODES, ("1   Квадратичная", "2   Кубическая",
                                      "4   Поверхность")):
            ttk.Button(bar, text=title, command=lambda m=mode: self.switch(m)
                       ).pack(side="left", padx=3)
        for title, func in [("Сохранить PNG…", self.save), ("Демо", self.reset),
                            ("Вписать", self.fit)]:
            ttk.Button(bar, text=title, command=func).pack(side="right", padx=3)
        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=9,
                  foreground="#14598b").pack(side="bottom", fill="x")
        self.panel = ttk.Frame(root, width=290, padding=8)
        self.panel.pack(fill="y", side="right")
        self.panel.pack_propagate(False)
        self.canvas = tk.Canvas(root, background="white", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.canvas.bind("<Configure>", lambda e: self.draw())
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", lambda e: self.draw())
        self.canvas.bind("<MouseWheel>", lambda e: self.scale(1.1 if e.delta>0 else 1/1.1))
        self.canvas.bind("<Button-4>", lambda e: self.scale(1.1))
        self.canvas.bind("<Button-5>", lambda e: self.scale(1/1.1))
        self.original = tk.BooleanVar(value=True)
        self.refined = tk.BooleanVar(value=True)
        self.switch("quadratic")

    def switch(self, mode):
        self.mode = mode
        self.data, self.params = self.models[mode]
        self.surface = mode == "surface"
        self.sel = 0
        self.zoom, self.view = 1, (-0.52, 0.60)
        self.drag = None
        for item in self.panel.winfo_children():
            item.destroy()
        title = {"quadratic": "Квадратичная кривая", "cubic": "Кубическая кривая",
                 "surface": "Поверхность Безье"}[mode]
        ttk.Label(self.panel, text=title, font=("DejaVu Sans", 13, "bold")
                  ).pack(anchor="w", pady=(0, 6))
        names = (["u", "v", "Интервалов u", "Интервалов v", "Столбцов", "Строк"]
                 if self.surface else ["t", "Интервалов", "Сегмент", "Этап"])
        self.fields = []
        for idx, name in enumerate(names):
            row = ttk.Frame(self.panel)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=name).pack(side="left")
            var = tk.StringVar(value=self.params[idx])
            self.fields.append(var)
            for delta, sign in ((1, "+"), (0, ""), (-1, "−")):
                if delta:
                    ttk.Button(row, text=sign, width=2,
                               command=lambda i=idx, d=delta: self.step(i, d)
                               ).pack(side="right")
                else:
                    entry = ttk.Entry(row, width=7, textvariable=var, justify="center")
                    entry.pack(side="right", padx=3)
                    entry.bind("<Return>", lambda e: self.apply())
        ttk.Button(self.panel, text="Применить параметры", command=self.apply
                   ).pack(fill="x", pady=6)
        self.vertex = tk.StringVar()
        row = ttk.Frame(self.panel)
        row.pack(fill="x", pady=5)
        ttk.Button(row, text="‹", width=2, command=lambda: self.select(-1)).pack(side="left")
        ttk.Button(row, text="›", width=2, command=lambda: self.select(1)).pack(side="right")
        ttk.Label(row, textvariable=self.vertex).pack(expand=True)
        self.coords = []
        row = ttk.Frame(self.panel)
        row.pack(fill="x")
        for name in ("XYZ" if self.surface else "XY"):
            ttk.Label(row, text=name).pack(side="left", padx=2)
            var = tk.StringVar()
            self.coords.append(var)
            field = ttk.Entry(row, width=6, textvariable=var)
            field.pack(side="left", fill="x", expand=True)
            field.bind("<Return>", lambda e: self.edit())
        ttk.Button(self.panel, text="Изменить вершину", command=self.edit
                   ).pack(fill="x", pady=5)
        if not self.surface:
            ttk.Button(self.panel, text="Удалить вершину", command=self.remove
                       ).pack(fill="x")
        for title, var in [("Исходные вершины", self.original),
                           ("Уточнённые вершины", self.refined)]:
            ttk.Checkbutton(self.panel, text=title, variable=var, command=self.draw
                            ).pack(anchor="w", pady=(6, 0))
        self.result = tk.StringVar()
        ttk.Label(self.panel, textvariable=self.result, foreground=PURPLE,
                  wraplength=265, justify="left").pack(fill="x", pady=9)
        self.select(0)

    def draw(self, frame=None):
        size = max(300, self.canvas.winfo_width()), max(300, self.canvas.winfo_height())
        self.img, info, self.frame, self.screen = render(
            self.mode, self.data, self.params, size, self.original.get(),
            self.refined.get(), self.sel, self.view, self.zoom, frame)
        self.photo = ImageTk.PhotoImage(self.img)
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        if self.surface:
            cols, rows = info["shape"]
            lines = ["S(u, v)", coordinates(info["point"]),
                     f"Отсчёты   {cols} × {rows}      Ячейки   {info['cells']}"]
            self.status.set("Щелчок выбирает вершину. Перетаскивание вращает сетку. "
                            "Колесо меняет масштаб.")
        else:
            step = self.params[3]
            lines = [f"Сегментов   {info['segments']}     Отсчётов   {info['samples']}",
                     f"Вершины этапа {step}"]
            lines.extend(coordinates(p) for p in info["levels"][step])
            lines.append("B(t)   " + coordinates(info["point"]))
            self.status.set("Щёлкните для добавления вершины или перетащите её. "
                            "Фиолетовым показаны этапы построения.")
        self.result.set("\n".join(lines))

    def select(self, delta):
        pts = sum(self.data, []) if self.surface else self.data
        self.sel = (self.sel + delta) % len(pts)
        if self.surface:
            j, i = divmod(self.sel, self.params[4])
            name = f"P[{i}, {j}]"
        else:
            name = f"P{self.sel}"
        self.vertex.set(f"{name}    ({self.sel+1} из {len(pts)})")
        for var, x in zip(self.coords, pts[self.sel]):
            var.set(f"{x:.12g}")
        self.draw()

    def step(self, i, delta):
        try:
            amount = 0.05 if i == 0 or (self.surface and i == 1) else 1
            value = round(number(self.fields[i].get())+delta*amount, 8)
            self.fields[i].set(f"{value:g}")
            self.apply()
        except ValueError as err:
            self.status.set(str(err))

    def apply(self):
        try:
            k = 2 if self.surface else 1
            args = [number(f.get()) for f in self.fields[:k]]
            args += [int(f.get()) for f in self.fields[k:]]
            if not all(0 <= t <= 1 for t in args[:k]):
                raise ValueError("Параметры разбиения должны быть от 0 до 1")
            if not all(1 <= n <= 64 for n in args[k:2*k]):
                raise ValueError("Допустимо от 1 до 64 интервалов")
            if self.surface:
                if not all(2 <= n <= 16 for n in args[4:]):
                    raise ValueError("От 2 до 16 строк и столбцов")
                if args[4:] != self.params[4:]:
                    self.data[:] = bz.resize(self.data, *args[4:])
                    self.sel = 0
            else:
                degree = 2 if self.mode == "quadratic" else 3
                if not 1 <= args[2] <= len(bz.segments(self.data, degree)):
                    raise ValueError("Сегмент с таким номером отсутствует")
                if not 1 <= args[3] <= degree:
                    raise ValueError(f"Укажите этап от 1 до {degree}")
            self.params[:] = args
            self.select(0)
        except ValueError as err:
            for f, value in zip(self.fields, self.params):
                f.set(value)
            self.status.set(str(err))

    def edit(self):
        try:
            p = tuple(number(f.get()) for f in self.coords)
            if max(map(abs, p)) > 10000:
                raise ValueError("Допустимы координаты от −10000 до 10000")
            if self.surface:
                j, i = divmod(self.sel, self.params[4])
                self.data[j][i] = p
            else:
                self.data[self.sel] = p
            self.draw()
        except ValueError as err:
            self.status.set(str(err))

    def remove(self):
        if len(self.data) <= 2:
            self.status.set("Оставьте хотя бы две вершины")
            return
        self.data.pop(self.sel)
        self.params[2] = 1
        self.fields[2].set(1)
        self.select(0)

    def position(self, e):
        x, y, scale = self.frame
        w, h = self.img.size
        coords = x+(e.x-w/2)/scale, y-(e.y-h/2)/scale
        return tuple(min(10000, max(-10000, v)) for v in coords)

    def press(self, e):
        self.drag = None
        distances = [(x-e.x)**2+(y-e.y)**2 for x, y in self.screen]
        if self.original.get() and min(distances) < 121:
            self.sel = distances.index(min(distances))
            self.select(0)
        elif not self.surface:
            if len(self.data) >= 128:
                self.status.set("Можно ввести до 128 вершин")
                return
            self.data.append(self.position(e))
            self.sel = len(self.data)-1
            self.select(0)
            return
        self.drag = (e.x, e.y)

    def move(self, e):
        if self.drag is None:
            return
        if self.surface:
            a, b = self.view
            self.view = a+(e.x-self.drag[0])/150, b+(e.y-self.drag[1])/150
            self.drag = (e.x, e.y)
            self.draw()
        else:
            point = self.position(e)
            self.data[self.sel] = point
            for var, value in zip(self.coords, point):
                var.set(f"{value:.5f}")
            self.draw(self.frame)

    def scale(self, factor):
        self.zoom = max(0.2, min(6, self.zoom*factor))
        self.draw()

    def fit(self):
        self.zoom = 1
        self.draw()

    def reset(self):
        self.models[self.mode] = demo(self.mode)
        self.original.set(True)
        self.refined.set(True)
        self.switch(self.mode)

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            filetypes=[("PNG", "*.png")])
        if path:
            try:
                self.img.save(path, format="PNG")
                self.status.set("Сохранено  •  " + Path(path).name)
            except OSError as err:
                self.status.set(str(err))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(exist_ok=True, parents=True)
        results = {}
        for mode in MODES:
            data, params = demo(mode)
            im, info, _, _ = render(mode, data, params)
            im.save(args.out/(mode+".png"))
            results[mode] = dict(control=data, parameters=params, **info)
        (args.out/"metrics.json").write_text(json.dumps(results, indent=2))
    else:
        root = tk.Tk()
        Window(root)
        root.mainloop()
