"""Лабораторная работа № 12. Построение поверхностей Безье и Ду–Сабина."""
import argparse
import json
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, font, ttk

from PIL import ImageTk

from render import draw, CAMERA, INK, GREEN, GOLD, PAPER
from surfaces import (Mesh, bezier_scene, cube, doo_scene, doo_sabin, elbow,
                      example_grid, resize)

STAGES = ("Точки граней", "Соединение на гранях", "Соединение у вершин")
FONT = "Segoe UI" if sys.platform == "win32" else "DejaVu Sans"


def counts(mesh):
    edges = {tuple(sorted((a, b))) for f in mesh.faces for a, b in zip(f, f[1:] + f[:1])}
    return dict(vertices=len(mesh.points), edges=len(edges), faces=len(mesh.faces))


def export(folder):
    folder.mkdir(exist_ok=True, parents=True)
    grid = example_grid()
    scene = bezier_scene(grid)
    metrics = {"bezier": {"grid": grid, "u": 0.4, "v": 0.6, "intervals": [20, 20],
                          **scene.data, "surface": counts(scene.surface),
                          "refined": counts(scene.refined)}}
    for name, source in [("original", True), ("refined", False)]:
        draw(scene, (960, 700), original=source, refined=not source)[0].save(
            folder / f"bezier-{name}.png")
    for name, mesh in [("cube", cube()), ("elbow", elbow())]:
        series = [counts(mesh)]
        for level in range(1, 4):
            scene = doo_scene(mesh, level)
            series.append(counts(scene.refined))
            draw(scene, (760, 600), (42, 39, 1), False, False)[0].save(
                folder / f"{name}-{level}.png")
        metrics[name] = {"points": mesh.points, "faces_zero_based": mesh.faces,
                         "first_corner": doo_scene(mesh).data, "levels": series}
    (folder / "metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def number(text, low, high, name, integer=False):
    try:
        value = int(text) if integer else float(text.replace(",", "."))
        if low <= value <= high:
            return value
    except ValueError:
        pass
    kind = "целое " if integer else ""
    raise ValueError(f"{name} — {kind}число от {low} до {high}.")


def xyz(values):
    if len(values) != 3:
        raise ValueError("Для вершины нужны три координаты X Y Z.")
    return tuple(number(v, -1000000, 1000000, axis) for axis, v in zip("XYZ", values))


def parse_mesh(vertices, polygons):
    points = [xyz(row.split()) for row in vertices.splitlines() if row.strip()]
    try:
        faces = [tuple(int(t) - 1 for t in row.split())
                 for row in polygons.splitlines() if row.strip()]
    except ValueError:
        raise ValueError("Грань задаётся целыми номерами вершин.") from None
    if not points or not faces:
        raise ValueError("Введите вершины и грани.")
    mesh = Mesh(points, faces)
    if max_level(mesh) == 0:
        raise ValueError("Слишком большая сетка. Уменьшите число углов граней до 20 000.")
    doo_sabin(mesh)
    return mesh


def max_level(mesh):
    # После первого шага каждая вершина имеет четыре инцидентные грани.
    count = sum(map(len, mesh.faces))
    level = 0
    while 0 < count <= 20000:
        level += 1
        count *= 4
    return level


def configure(root):
    width, height = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"{min(1150, width - 32)}x{min(785, height - 86)}")
    root.minsize(840, 585)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=(FONT, 10), foreground=INK, background="white")
    style.configure("TLabel", padding=0)
    style.configure("Heading.TLabel", font=(FONT, 11, "bold"))
    style.configure("Title.TLabel", font=(FONT, 13, "bold"))
    style.configure("Small.TLabel", font=(FONT, 9), foreground="#516782")
    style.configure("TButton", padding=(7, 5), borderwidth=1, relief="flat",
                    background="#eef3f8", bordercolor="#d4dfea")
    style.map("TButton", background=[("pressed", "#d6e6f5"), ("active", "#e0ecf5")])
    style.configure("Action.TButton", background="#106b72", foreground="white",
                    bordercolor="#106b72")
    style.map("Action.TButton", background=[("active", "#09555c")])
    style.configure("TCheckbutton", padding=2)
    style.map("TCheckbutton", background=[("active", "white")])
    style.configure("TCombobox", arrowsize=14)
    style.configure("TSpinbox", arrowsize=14)
    style.configure("TSeparator", background="#dce4ed")


class App:
    def __init__(self, root):
        self.root = root
        # Некоторые сборки Tk для X11 не видят шрифты с кириллицей.
        self.russian = font.Font(root=root, family=FONT, size=10).measure("Безье") > 0
        self.stages = self.tr(STAGES, ("Face points", "Face polygons", "Vertex polygons"))
        root.title(self.tr("ЛБ 12  •  Построение поверхностей", "Lab 12 - Surfaces"))
        configure(root)
        self.grid = example_grid()
        self.mesh = cube()
        self.bezier_params = (0.4, 0.6, 20, 20)
        self.doo_params = (1, 1, 0, 0)
        self.original = tk.BooleanVar()
        self.refined = tk.BooleanVar()
        self.drag = None
        self.pending = None
        self.fields = {}
        self.header()
        frame = ttk.Frame(root)
        frame.pack(fill="both", expand=True)
        self.panel = ttk.Frame(frame, padding=(16, 6, 16, 8))
        self.panel.pack(side="left", fill="y")
        ttk.Separator(frame, orient="vertical").pack(side="left", fill="y")
        self.view(frame)
        self.switch(False)
        root.bind("<Return>", lambda e: self.apply() if e.widget.winfo_toplevel() == root else None)

    def tr(self, ru, en):
        return ru if self.russian else en

    def header(self):
        bar = ttk.Frame(self.root, padding=(16, 10))
        bar.pack(fill="x")
        ttk.Label(bar, text=self.tr("ЛБ 12    Поверхности", "Lab 12  Surfaces"), style="Title.TLabel").pack(side="left", padx=(0, 24))
        self.modes = []
        for i, name in enumerate((self.tr("Безье", "Bezier"), self.tr("Ду–Сабин", "Doo-Sabin"))):
            btn = ttk.Button(bar, text=name, width=11, command=lambda k=i: self.switch(bool(k)))
            btn.pack(side="left", padx=2)
            self.modes.append(btn)
        ttk.Button(bar, text=self.tr("Сохранить PNG…", "Save PNG..."), command=self.save).pack(side="right")
        ttk.Button(bar, text=self.tr("Вписать", "Fit"), command=self.fit).pack(side="right", padx=6)
        ttk.Separator(self.root).pack(fill="x")

    def view(self, frame):
        right = ttk.Frame(frame)
        right.pack(side="left", fill="both", expand=True)
        self.summary = ttk.Label(right, style="Heading.TLabel", anchor="center", padding=10)
        self.summary.pack(fill="x")
        self.hint = ttk.Label(right, style="Small.TLabel", padding=8, anchor="center")
        self.hint.pack(side="bottom", fill="x")
        self.values = ttk.Label(right, anchor="center", justify="center", padding=(8, 6))
        self.values.pack(side="bottom", fill="x")
        self.canvas = tk.Canvas(right, width=360, height=245, bg=PAPER,
                                highlightthickness=0, cursor="hand2")
        self.canvas.pack(fill="both", expand=True)
        self.item = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Configure>", self.schedule)
        self.canvas.bind("<Button-1>", lambda e: self.begin(e.x, e.y))
        self.canvas.bind("<B1-Motion>", self.rotate)
        self.canvas.bind("<ButtonRelease-1>", self.select)
        self.canvas.bind("<MouseWheel>", lambda e: self.zoom(1.1 if e.delta > 0 else 1/1.1))
        self.canvas.bind("<Button-4>", lambda e: self.zoom(1.1))
        self.canvas.bind("<Button-5>", lambda e: self.zoom(1/1.1))

    def row(self, pad=3):
        row = ttk.Frame(self.panel)
        row.pack(fill="x", pady=pad)
        return row

    def section(self, title):
        ttk.Label(self.row((10, 4)), text=title, style="Heading.TLabel").pack(side="left")

    def spin(self, row, name, value, lo, hi, step=1):
        box = ttk.Spinbox(row, from_=lo, to=hi, increment=step, width=5, font=(FONT, 10))
        box.set(value)
        box.pack(side="left", fill="x", expand=True, padx=(4, 0))
        self.fields[name] = box

    def switch(self, doo):
        self.doo = doo
        for i, btn in enumerate(self.modes):
            btn.configure(style="Action.TButton" if i == doo else "TButton")
        for widget in self.panel.winfo_children():
            widget.destroy()
        self.fields.clear()
        self.section(self.tr("Исходная сетка", "Control mesh"))
        buttons = self.row()
        if doo:
            for title, make in [(self.tr("Куб", "Cube"), cube), (self.tr("Г-форма", "L shape"), elbow)]:
                ttk.Button(buttons, text=title, width=8,
                           command=lambda f=make: self.set_mesh(f())).pack(side="left", expand=True, fill="x")
            ttk.Button(buttons, text=self.tr("Ввод сетки…", "Edit mesh..."), command=self.edit_mesh).pack(side="left", padx=(4, 0))
        else:
            ttk.Label(buttons, text=self.tr("Столбцы", "Columns")).pack(side="left")
            self.spin(buttons, "cols", len(self.grid[0]), 2, 64)
            ttk.Label(buttons, text=self.tr("  Строки", "  Rows")).pack(side="left")
            self.spin(buttons, "rows", len(self.grid), 2, 64)
        row = self.row()
        ttk.Label(row, text=self.tr("Вершина", "Vertex")).pack(side="left")
        self.vertex = ttk.Combobox(row, state="readonly", width=14, font=(FONT, 10))
        self.vertex.pack(side="left", expand=True, fill="x", padx=(8, 0))
        self.vertex.bind("<<ComboboxSelected>>", lambda e: self.set_vertex(self.vertex.current()))
        self.coords = []
        row = self.row()
        for axis in "XYZ":
            ttk.Label(row, text=axis).pack(side="left")
            field = ttk.Entry(row, width=6, font=(FONT, 10))
            field.pack(side="left", expand=True, fill="x", padx=(3, 4))
            self.coords.append(field)
        self.section(self.tr("Параметры разбиения", "Subdivision"))
        if doo:
            level, self.stage, face, k = self.doo_params
            row = self.row()
            ttk.Label(row, text=self.tr("Номер разбиения", "Level")).pack(side="left")
            self.spin(row, "level", level, 1, max_level(self.mesh))
            row = self.row()
            ttk.Label(row, text=self.tr("Грань", "Face")).pack(side="left")
            self.spin(row, "face", face + 1, 1, 20000)
            ttk.Label(row, text=self.tr("  Угол", "  Corner")).pack(side="left")
            self.spin(row, "corner", k + 1, 1, 20000)
        else:
            u, v, nu, nv = self.bezier_params
            for name, a, b, lo, hi, step in [(self.tr("Параметр", "Parameter"), u, v, 0, 1, 0.05),
                                              (self.tr("Интервалы", "Intervals"), nu, nv, 1, 96, 1)]:
                row = self.row()
                ttk.Label(row, text=name, width=10).pack(side="left")
                for axis, value in [("u", a), ("v", b)]:
                    ttk.Label(row, text="  " + axis).pack(side="left")
                    self.spin(row, axis if lo == 0 else "n"+axis, value, lo, hi, step)
        row = self.row((7, 2))
        ttk.Button(row, text=self.tr("Применить", "Apply"), style="Action.TButton",
                   command=self.apply).pack(side="left", expand=True, fill="x")
        if not doo:
            ttk.Button(row, text=self.tr("Пример", "Example"), command=self.reset).pack(side="left", padx=(6, 0))
        else:
            self.section(self.tr("Этап построения", "Stage"))
            row = self.row()
            self.steps = ttk.Combobox(row, state="readonly", font=(FONT, 10), width=24,
                                      values=[f"{i}. {s}" for i, s in enumerate(self.stages, 1)])
            self.steps.current(self.stage - 1)
            self.steps.pack(fill="x")
            self.steps.bind("<<ComboboxSelected>>", lambda e: self.apply(self.steps.current() + 1))
            row = self.row()
            for title, delta in [(self.tr("‹  Назад", "< Back"), -1), (self.tr("Далее  ›", "Next >"), 1)]:
                ttk.Button(row, text=title, command=lambda d=delta: self.step(d)).pack(
                    side="left", fill="x", expand=True)
        self.section(self.tr("Отображение", "Show"))
        self.original.set(True)
        self.refined.set(doo)
        for var, title, color in [(self.original, self.tr("Исходные вершины", "Original vertices"), INK),
                                  (self.refined, self.tr("Уточнённые вершины", "Refined vertices"), GREEN)]:
            row = self.row(0)
            ttk.Label(row, text=self.tr("●", "*"), foreground=color).pack(side="left", padx=(0, 5))
            ttk.Checkbutton(row, text=title, variable=var, command=self.schedule).pack(side="left")
        self.error = ttk.Label(self.row(), foreground="#b33828", wraplength=288, font=(FONT, 9))
        self.error.pack(anchor="w")
        self.camera = CAMERA
        self.index = 0
        self.rebuild()

    def reset(self):
        self.grid = example_grid()
        self.bezier_params = (0.4, 0.6, 20, 20)
        self.switch(False)

    def set_mesh(self, mesh):
        self.mesh = mesh
        self.doo_params = (1, 1, 0, 0)
        self.switch(True)

    def edit_mesh(self):
        top = tk.Toplevel(self.root)
        top.title(self.tr("Ввод сетки Ду–Сабина", "Doo-Sabin mesh"))
        top.transient(self.root)
        top.columnconfigure((0, 1), weight=1)
        top.rowconfigure(1, weight=1)
        boxes = []
        for col, (title, rows) in enumerate([(self.tr("Вершины   X Y Z", "Vertices   X Y Z"), self.mesh.points),
                                             (self.tr("Грани   Номера вершин с 1", "Faces   Indices start at 1"), self.mesh.faces)]):
            ttk.Label(top, text=title, padding=8).grid(row=0, column=col, sticky="ew")
            box = tk.Text(top, width=32, height=16, wrap="none", undo=True)
            box.grid(row=1, column=col, sticky="nsew", padx=4)
            for row in rows:
                box.insert("end", " ".join(str(x + 1 if col else x) for x in row) + "\n")
            boxes.append(box)
        message = ttk.Label(top, text=self.tr("Одна строка — одна вершина или грань. Обход граней согласованный.", "One vertex or face per line. Use consistent winding."),
                            wraplength=480, padding=8)
        message.grid(row=2, column=0, columnspan=2, sticky="ew")

        def accept():
            try:
                mesh = parse_mesh(*(box.get("1.0", "end") for box in boxes))
            except ValueError as exc:
                message.configure(text=self.tr(str(exc), "Check the coordinates, indices and winding of the closed mesh."),
                                  foreground="#b33828")
                return
            top.destroy()
            self.set_mesh(mesh)

        ttk.Button(top, text=self.tr("Построить", "Build"), command=accept, style="Action.TButton").grid(
            row=3, column=0, columnspan=2, pady=6)
        top.update_idletasks()
        top.grab_set()
        boxes[0].focus_set()

    def set_vertex(self, index):
        self.index = index
        self.vertex.current(index)
        for entry, x in zip(self.coords, self.scene.original.points[index]):
            entry.delete(0, "end")
            entry.insert(0, str(x))
        self.schedule()

    def step(self, direction):
        stage = self.stage + direction
        if stage in (0, 4):
            level = self.doo_params[0] + direction
            if not 1 <= level <= max_level(self.mesh):
                return
            self.fields["level"].set(level)
            self.fields["face"].set(1)
            self.fields["corner"].set(1)
            stage = 1 if direction == 1 else 3
        self.apply(stage)

    def apply(self, stage=None):
        def read(key, label):
            field = self.fields[key]
            return number(field.get(), int(field.cget("from")), int(field.cget("to")),
                          label, key not in ("u", "v"))

        try:
            p = xyz([e.get() for e in self.coords])
            if self.doo:
                level = read("level", "Разбиение")
                face = read("face", "Грань") - 1
                index = read("corner", "Угол") - 1
                mesh = Mesh(self.mesh.points.copy(), self.mesh.faces)
                mesh.points[self.index] = p
                params = (level, stage or self.stage, face, index)
                scene = doo_scene(mesh, *params)
                self.mesh, self.doo_params = mesh, params
                self.stage = params[1]
                self.steps.current(self.stage - 1)
            else:
                cols, rows = read("cols", "Столбцы"), read("rows", "Строки")
                params = (read("u", "u"), read("v", "v"), read("nu", "Интервалы u"),
                          read("nv", "Интервалы v"))
                j, i = divmod(self.index, len(self.grid[0]))
                grid = [row.copy() for row in self.grid]
                grid[j][i] = p
                grid = resize(grid, cols, rows)
                if any(abs(x) > 1000000 for row in grid for pt in row for x in pt):
                    raise ValueError("Координата новой вершины превышает 1 000 000.")
                scene = bezier_scene(grid, *params)
                self.grid, self.bezier_params = grid, params
                self.index = min(j, rows - 1) * cols + min(i, cols - 1)
        except ValueError as exc:
            self.error.configure(text=self.tr(str(exc), "Check coordinates, parameters and indices."))
            if self.doo:
                self.steps.current(self.stage - 1)
            return
        self.rebuild(scene)

    def rebuild(self, scene=None):
        if scene is None:
            scene = (doo_scene(self.mesh, *self.doo_params) if self.doo
                     else bezier_scene(self.grid, *self.bezier_params))
        self.scene = scene
        self.error.configure(text="")
        n = len(scene.original.points)
        if self.doo:
            prefix = self.tr("№ {} из {}", "# {} of {}")
            self.vertex.configure(values=[prefix.format(i + 1, n) for i in range(n)])
            level, stage, _, _ = self.doo_params
            result = counts(scene.refined)
            title = self.tr("Разбиение", "Level") + f" {level}   /   {self.stages[stage - 1]}"
            hint = self.tr("Итог шага    ·    Вершины {vertices}    ·    Рёбра {edges}    ·    Грани {faces}",
                           "Result   |   Vertices {vertices}   |   Edges {edges}   |   Faces {faces}").format(**result)
        else:
            self.vertex.configure(values=[f"P({i}, {j})" for j, row in enumerate(self.grid)
                                          for i in range(len(row))])
            u, v, nu, nv = self.bezier_params
            title = self.tr("Поверхность Безье    /    Сетка {} × {}", "Bezier surface    /    Grid {} x {}")
            title = title.format(len(self.grid[0]), len(self.grid))
            hint = self.tr("Узлы поверхности  {}    ·    Вершины после разбиения  {}",
                           "Samples  {}   |   Refined vertices  {}")
            hint = hint.format((nu+1)*(nv+1), len(scene.refined.points))
        self.summary.configure(text=title)
        text = [f"{name} = (" + ", ".join(f"{x:.6g}" for x in p) + ")"
                for name, p in scene.data.items()]
        if self.doo:
            result_text = "    ".join(text[:3]) + "\n" + "    ".join(text[3:])
        else:
            result_text = text[0].replace("S =", f"S({u:g}, {v:g}) =")
        self.values.configure(text=result_text, foreground=INK if self.doo else GOLD)
        controls = self.tr("Перетаскивание — поворот    ·    Колесо — масштаб", "Drag to rotate   |   Scroll to zoom")
        self.hint.configure(text=hint + "\n" + controls)
        self.set_vertex(self.index)

    def schedule(self, event=None):
        if self.pending is None:
            self.pending = self.root.after_idle(self.paint)

    def paint(self):
        self.pending = None
        size = self.canvas.winfo_width(), self.canvas.winfo_height()
        if min(size) < 2:
            return
        self.image, self.screen = draw(self.scene, size, self.camera, self.original.get(),
                                       self.refined.get(), self.index)
        self.photo = ImageTk.PhotoImage(self.image, master=self.root)
        self.canvas.itemconfigure(self.item, image=self.photo)
        self.hint.configure(wraplength=max(250, size[0] - 30))
        self.values.configure(wraplength=max(250, size[0] - 30))
        self.summary.configure(wraplength=max(250, size[0] - 30))

    def begin(self, x, y):
        self.drag = x, y, self.camera

    def rotate(self, event):
        if self.drag is not None:
            x, y, (az, el, zoom) = self.drag
            self.camera = az + (event.x - x) * 0.55, el + (event.y - y) * 0.55, zoom
            self.schedule()

    def select(self, event):
        if self.drag is None:
            return
        x, y, _ = self.drag
        self.drag = None
        if self.original.get() and abs(event.x - x) + abs(event.y - y) < 4:
            distance, index = min(((a - x)**2 + (b - y)**2, i)
                                  for i, (a, b) in enumerate(self.screen))
            if distance <= 100:
                self.set_vertex(index)

    def zoom(self, factor):
        az, el, zoom = self.camera
        self.camera = az, el, min(5, max(0.2, zoom * factor))
        self.schedule()

    def fit(self):
        self.camera = CAMERA
        self.schedule()

    def save(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".png",
                                           filetypes=[("PNG", "*.png")])
        if path:
            try:
                self.image.save(path, format="PNG")
                self.error.configure(text="")
            except OSError as exc:
                self.error.configure(text=self.tr(f"Не удалось записать PNG. {exc}", f"PNG save failed. {exc}"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Выполнить примеры без открытия окна")
    args = parser.parse_args()
    if args.out:
        export(args.out)
    else:
        window = tk.Tk()
        App(window)
        window.mainloop()
