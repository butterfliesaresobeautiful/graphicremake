"""ЛБ 14. Удаление невидимых линий и поверхностей с помощью Z-буфера."""
import argparse
import json
from math import isfinite
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, font, ttk

import numpy as np
from PIL import ImageTk

from zbuffer import START, pixels_per_unit, project, render
from views import INK, PAPER, background, magnify, view

SIZE = (720, 540)
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"
ACCENT = "#155f9a"


def example_pixel(size):
    """Точка в области перекрытия трёх проекций при начальном масштабе."""
    k = pixels_per_unit(size, 1)
    return int(size[0]/2 + 0.70*k), int(size[1]/2 - 0.55*k)


def export(folder):
    """Два положения цилиндра при неизменной проекции и одном выбранном пикселе."""
    folder.mkdir(exist_ok=True, parents=True)
    pixel = example_pixel(SIZE)
    bg = background(SIZE, 1)
    data = dict(size=SIZE, pixel=pixel, pixels_per_unit=pixels_per_unit(SIZE, 1))
    moved = (*START[:2], (START[2][0], START[2][1], -9.0))
    for name, positions in [("scene", START), ("moved", moved)]:
        faces = project(SIZE, positions)
        frame = render(faces, bg, pixel)
        view(frame, faces, bg).save(folder / (name + ".png"))
        if name == "scene":
            for mode in ("wire", "depth"):
                view(frame, faces, bg, mode).save(folder / (mode + ".png"))
            magnify(frame, bg, pixel, 3, 20, (340, 160)).save(folder / "step-3.png")
        steps = []
        for step in frame.steps:
            row = step._asdict()
            if not isfinite(step.before):
                row["before"] = "-inf"
            steps.append(row)
        counts = np.bincount(frame.body.ravel(), minlength=4)
        data[name] = dict(centers=positions, visible_pixels=counts.tolist(), steps=steps)
    (folder / "metrics.json").write_text(
        json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def coordinate(text):
    value = float(text.replace(",", "."))
    if not -100 <= value <= 100:
        raise ValueError
    return value


def style(root):
    # Размеры шрифтов в пикселях согласованы с шириной столбцов при любом DPI.
    s = ttk.Style(root)
    s.theme_use("clam")
    s.configure(".", background="white", foreground=INK, font=(FONT, -13))
    s.configure("Title.TLabel", font=(FONT, -17, "bold"))
    s.configure("Bold.TLabel", font=(FONT, -13, "bold"))
    s.configure("Hint.TLabel", font=(FONT, -12), foreground="#506883")
    s.configure("TButton", borderwidth=1, padding=(8, 5), relief="flat",
                background="#edf3f9", bordercolor="#cfdeed")
    s.map("TButton", background=[("pressed", "#c5d8ec"), ("active", "#e0ebf6")])
    s.configure("Active.TButton", background=ACCENT, bordercolor=ACCENT, foreground="white")
    s.map("Active.TButton", background=[("active", "#0a518e")])
    s.configure("TCheckbutton", padding=2)
    s.map("TCheckbutton", background=[("active", "white")])
    s.configure("TSeparator", background="#cfdeed")
    s.configure("Treeview", font=(FONT, -12), rowheight=25, foreground=INK,
                background="white", fieldbackground="white", borderwidth=0)
    s.configure("Treeview.Heading", font=(FONT, -12, "bold"), background="#edf3f9",
                relief="flat", padding=(2, 4))
    s.map("Treeview", background=[("selected", "#dbeaff")], foreground=[("selected", INK)])


class App:
    def __init__(self, root):
        self.root = root
        self.ru = font.Font(root=root, family=FONT, size=10).measure("Куб") > 0
        self.names = self.tr(("Фон", "Куб", "Усечённая пирамида", "Цилиндр"),
                             ("Background", "Cube", "Truncated pyramid", "Cylinder"))
        self.short = self.tr(("Фон", "Куб", "Усеч. пир.", "Цилиндр"),
                             ("Background", "Cube", "Pyramid", "Cylinder"))
        root.title(self.tr("ЛБ 14  •  Удаление невидимых линий и поверхностей",
                           "Lab 14 - Hidden lines and surfaces"))
        style(root)
        root.geometry(f"{min(1180, root.winfo_screenwidth()-30)}x{min(780, root.winfo_screenheight()-78)}")
        root.minsize(930, 620)
        self.frame = None
        self.pending = None
        self.drag = None
        self.grid = tk.BooleanVar(value=True)
        self.axes = tk.BooleanVar(value=True)
        self.zoom = tk.IntVar(value=100)
        self.header()
        main = ttk.Frame(root)
        main.pack(fill="both", expand=True)
        inspector = ttk.Frame(main, padding=(14, 8, 14, 12))
        inspector.pack(side="right", fill="y")
        ttk.Separator(main, orient="vertical").pack(side="right", fill="y")
        left = ttk.Frame(main)
        left.pack(fill="both", expand=True)
        self.controls(left)
        self.inspector(inspector)
        self.reset()

    def tr(self, ru, en):
        return ru if self.ru else en

    def header(self):
        bar = ttk.Frame(self.root, padding=(14, 10))
        bar.pack(fill="x")
        ttk.Label(bar, text=self.tr("ЛБ 14    Буфер глубины", "Lab 14    Depth buffer"),
                  style="Title.TLabel").pack(side="left", padx=(0, 18))
        self.modes = {}
        for mode, text in [("scene", self.tr("Сцена", "Scene")),
                           ("depth", self.tr("Глубина", "Depth")),
                           ("wire", self.tr("Каркас", "Wireframe"))]:
            button = ttk.Button(bar, text=text, width=9, command=lambda m=mode: self.set_mode(m))
            button.pack(side="left", padx=2)
            self.modes[mode] = button
        ttk.Button(bar, text=self.tr("Сохранить PNG…", "Save PNG..."),
                   command=self.save).pack(side="right")
        ttk.Button(bar, text=self.tr("Сброс", "Reset"), command=self.reset).pack(side="right", padx=5)
        ttk.Separator(self.root).pack(fill="x")

    def controls(self, parent):
        panel = ttk.Frame(parent, padding=(12, 8))
        panel.pack(side="bottom", fill="x")
        ttk.Separator(parent).pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(parent, bg=PAPER, width=360, height=300, highlightthickness=0,
                                cursor="crosshair")
        self.canvas.pack(fill="both", expand=True)
        self.picture = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Configure>", self.schedule)
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.move)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<MouseWheel>", lambda e: self.scale(10 if e.delta > 0 else -10))
        self.canvas.bind("<Button-4>", lambda e: self.scale(10))
        self.canvas.bind("<Button-5>", lambda e: self.scale(-10))

        self.hint = ttk.Label(panel, style="Hint.TLabel", anchor="center")
        self.hint.pack(fill="x", pady=(0, 7))
        row = ttk.Frame(panel)
        row.pack(fill="x")
        items = (self.names[1], self.tr("Усеч. пирамида", "Pyramid"), self.names[3])
        self.object = ttk.Combobox(row, width=13, values=items, font=(FONT, -13), state="readonly")
        self.object.pack(side="left", fill="x", expand=True)
        self.object.bind("<<ComboboxSelected>>", lambda e: self.select(self.object.current()))
        self.fields = []
        for axis in "XYZ":
            ttk.Label(row, text=axis).pack(side="left", padx=(7, 3))
            box = ttk.Spinbox(row, width=5, from_=-100, to=100, increment=0.25,
                              command=self.apply, font=(FONT, -13))
            box.bind("<Return>", lambda e: self.apply())
            box.pack(side="left", fill="x", expand=True)
            self.fields.append(box)
        ttk.Button(row, text=self.tr("Применить", "Apply"), style="Active.TButton",
                   command=self.apply).pack(side="left", padx=(8, 0))
        row = ttk.Frame(panel)
        row.pack(fill="x", pady=(8, 0))
        for var, label in [(self.axes, self.tr("Оси", "Axes")), (self.grid, self.tr("Сетка", "Grid"))]:
            ttk.Checkbutton(row, text=label, variable=var, command=self.schedule).pack(side="left", padx=(0, 7))
        self.zoom_label = ttk.Label(row, width=7, anchor="e")
        self.zoom_label.pack(side="right")
        ttk.Button(row, text="+", width=2, command=lambda: self.scale(10)).pack(side="right")
        ttk.Scale(row, variable=self.zoom, from_=40, to=220, orient="horizontal",
                  command=lambda value: self.schedule()).pack(side="right", expand=True, fill="x")
        ttk.Button(row, text="-", width=2, command=lambda: self.scale(-10)).pack(side="right")

    def inspector(self, panel):
        row = ttk.Frame(panel)
        row.pack(fill="x", pady=4)
        self.pixel_label = ttk.Label(row, style="Bold.TLabel")
        self.pixel_label.pack(side="left")
        self.factor = ttk.Combobox(row, values=["8x", "16x", "20x", "32x"],
                                   state="readonly", width=5, font=(FONT, -13))
        self.factor.current(2)
        self.factor.pack(side="right")
        self.factor.bind("<<ComboboxSelected>>", lambda e: self.show_step(self.step))
        self.detail = tk.Canvas(panel, width=320, height=105, highlightthickness=0, background=PAPER)
        self.detail.pack(fill="both", expand=True, pady=(2, 6))
        self.tile = self.detail.create_image(0, 0, anchor="nw")
        self.detail.bind("<Configure>", self.resize_detail)
        self.status = ttk.Label(panel, style="Bold.TLabel", anchor="center")
        self.status.pack(fill="x", pady=(4, 6))

        cols = ("step", "object", "z", "was", "test")
        self.table = ttk.Treeview(panel, columns=cols, show="headings", height=7, selectmode="browse")
        headers = self.tr(("#", "Тело / грань", "z грани", "Z до", "Запись"),
                          ("#", "Body / face", "z", "Before", "Write"))
        for col, title, width in zip(cols, headers, (29, 115, 76, 76, 66)):
            self.table.heading(col, text=title)
            self.table.column(col, width=width, minwidth=20, anchor="center")
        self.table.tag_configure("yes", foreground="#006957")
        self.table.tag_configure("no", foreground="#8b4d21")
        self.table.pack(fill="x")
        self.table.bind("<<TreeviewSelect>>", self.choose_step)
        row = ttk.Frame(panel)
        row.pack(fill="x", pady=(7, 6))
        self.back = ttk.Button(row, text=self.tr("Назад", "Back"), command=lambda: self.show_step(self.step-1))
        self.back.pack(side="left")
        self.next = ttk.Button(row, text=self.tr("Далее", "Next"), command=lambda: self.show_step(self.step+1))
        self.next.pack(side="right")
        self.counter = ttk.Label(row, anchor="center")
        self.counter.pack(fill="x", expand=True, pady=4)
        ttk.Separator(panel).pack(fill="x", pady=(2, 6))
        self.comparison = ttk.Label(panel, anchor="center", style="Bold.TLabel")
        self.comparison.pack(fill="x")
        self.result = ttk.Label(panel, anchor="center", padding=(0, 5))
        self.result.pack(fill="x")

    def reset(self):
        self.positions = list(START)
        self.probe = None
        self.zoom.set(100)
        self.axes.set(True)
        self.grid.set(True)
        self.factor.current(2)
        self.select(2)
        self.set_mode("scene")
        self.schedule()

    def select(self, index):
        self.object.current(index)
        for box, value in zip(self.fields, self.positions[index]):
            box.set(f"{value:g}")

    def apply(self):
        try:
            point = tuple(coordinate(field.get()) for field in self.fields)
        except ValueError:
            self.hint.configure(foreground="#ad3d2d", text=self.tr(
                "Введите X, Y и Z от −100 до 100.", "Enter X, Y and Z between -100 and 100."))
            return
        self.positions[self.object.current()] = point
        self.schedule()

    def scale(self, change):
        self.zoom.set(max(40, min(220, self.zoom.get()+change)))
        self.schedule()

    def press(self, event):
        if self.frame is None:
            return
        x, y = event.x, event.y
        if 0 <= y < self.frame.body.shape[0] and 0 <= x < self.frame.body.shape[1]:
            index = int(self.frame.body[y, x])-1
            self.drag = (x, y, index, self.positions[index] if index >= 0 else None)
            if index >= 0:
                self.select(index)

    def move(self, event):
        if self.drag is None:
            return
        x, y, index, center = self.drag
        if center is not None and abs(event.x-x) + abs(event.y-y) > 2:
            k = pixels_per_unit(self.size, self.zoom.get()/100)
            dx, dy = (event.x-x)/k, (y-event.y)/k
            x1 = min(100, max(-100, round(center[0]+dx, 3)))
            y1 = min(100, max(-100, round(center[1]+dy, 3)))
            self.positions[index] = (x1, y1, center[2])
            self.select(index)
            self.schedule()

    def release(self, event):
        if self.drag is None:
            return
        x, y = self.drag[:2]
        if abs(event.x-x) + abs(event.y-y) <= 2:
            self.probe = ((x+0.5)/self.size[0], (y+0.5)/self.size[1])
            self.schedule()
        self.drag = None

    def schedule(self, event=None):
        if self.pending is None:
            self.pending = self.root.after_idle(self.redraw)

    def redraw(self):
        self.pending = None
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        if min(w, h) < 2:
            return
        self.size = w, h
        if self.probe is None:
            self.pixel = example_pixel(self.size)
        else:
            self.pixel = int(w*self.probe[0]), int(h*self.probe[1])
        zoom = self.zoom.get()/100
        self.zoom_label.configure(text=f"{self.zoom.get()} %")
        self.bg = background(self.size, zoom, self.grid.get(), self.axes.get())
        self.faces = project(self.size, self.positions, zoom)
        self.frame = render(self.faces, self.bg, self.pixel)
        self.draw_view()
        self.fill_table()

    def set_mode(self, mode):
        self.mode = mode
        for key, button in self.modes.items():
            button.configure(style="Active.TButton" if key == mode else "TButton")
        if self.frame is not None:
            self.draw_view()

    def draw_view(self):
        self.image = view(self.frame, self.faces, self.bg, self.mode)
        self.photo = ImageTk.PhotoImage(self.image, master=self.root)
        self.canvas.itemconfigure(self.picture, image=self.photo)
        x, y = self.pixel
        self.canvas.delete("mark")
        for r, color in [(8, INK), (7, "white"), (6, INK)]:
            self.canvas.create_oval(x-r, y-r, x+r, y+r, outline=color, tags="mark")
        self.canvas.create_rectangle(x-1, y-1, x+1, y+1, outline=INK, fill="white", tags="mark")
        messages = {
            "scene": self.tr("Щелчок — пиксель    ·    Перетаскивание — сдвиг    ·    Колесо — масштаб",
                             "Click a pixel    |    Drag to move    |    Scroll to zoom"),
            "wire": self.tr("Каркас всех граней. Справа показан расчёт видимого пикселя.",
                            "All edges. The panel shows the depth test for the selected pixel."),
            "depth": self.tr("Чем светлее поверхность, тем ближе она к наблюдателю.",
                             "Lighter surfaces are closer to the viewer."),
        }
        self.hint.configure(text=messages[self.mode], foreground="#506883", wraplength=self.size[0]-34)

    def fill_table(self):
        x, y = self.pixel
        self.pixel_label.configure(text=f"{self.tr('Пиксель', 'Pixel')}  ({x}, {y})")
        self.table.delete(*self.table.get_children())
        self.table.insert("", "end", iid="0", values=(0, self.names[0], "-", "-inf", "-"))
        for i, s in enumerate(self.frame.steps, 1):
            body = f"{self.short[s.body]} / {s.face}"
            yes, no = self.tr(("да", "нет"), ("yes", "no"))
            values = (i, body, f"{s.z:.4f}", f"{s.before:.4f}", yes if s.accepted else no)
            self.table.insert("", "end", iid=str(i), values=values, tags=("yes" if s.accepted else "no",))
        self.show_step(len(self.frame.steps))

    def choose_step(self, event):
        rows = self.table.selection()
        if rows and self.step != int(rows[0]):
            self.show_step(int(rows[0]))

    def resize_detail(self, event):
        if self.frame is not None:
            self.show_step(self.step)

    def show_step(self, step):
        total = len(self.frame.steps)
        self.step = max(0, min(step, total))
        key = str(self.step)
        if self.table.selection() != (key,):
            self.table.selection_set(key)
            self.table.focus(key)
            self.table.see(key)
        self.back.configure(state="normal" if self.step else "disabled")
        self.next.configure(state="normal" if self.step < total else "disabled")
        self.counter.configure(text=f"{self.tr('Шаг', 'Step')}  {self.step} / {total}")
        self.status.configure(text=self.tr("Сравнение по глубине", "Depth comparison"))
        if self.step:
            s = self.frame.steps[self.step-1]
            op = ">=" if s.accepted else "<"
            action = (self.tr("запись", "write") if s.accepted else self.tr("пропуск", "skip"))
            message = f"{s.z:.4f}  {op}  {s.before:.4f}    {action}"
            winner, z = s.winner, s.after
        else:
            message = self.tr("Начальное заполнение", "Initial values")
            if not total:
                message = self.tr("Пиксель фона", "Background pixel")
            winner, z = 0, -np.inf
        self.comparison.configure(text=message)
        self.result.configure(text=f"{self.names[winner]}     Z = {z:.4f}")
        size = self.detail.winfo_width(), self.detail.winfo_height()
        factor = int(self.factor.get()[:-1])
        crop = magnify(self.frame, self.bg, self.pixel, self.step, factor, size)
        self.loupe = ImageTk.PhotoImage(crop, master=self.root)
        self.detail.itemconfigure(self.tile, image=self.loupe)

    def save(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".png",
                                           filetypes=[("PNG", "*.png")])
        if path:
            try:
                self.image.save(path, "PNG")
            except OSError as error:
                self.hint.configure(text=str(error), foreground="#ad3d2d")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Рассчитать примеры без открытия окна")
    args = parser.parse_args()
    if args.out:
        export(args.out)
    else:
        window = tk.Tk()
        App(window)
        window.mainloop()
