"""Снять примеры для отчёта в отдельном графическом сеансе."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tkinter as tk

from PIL import Image, ImageGrab

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from lab12 import App, export

REPORT = BASE / "report"


def capture(name):
    root.update()
    root.after(150)
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    rect = x, y, x + root.winfo_width(), y + root.winfo_height()
    if x < 0 or y < 0 or rect[2] > root.winfo_screenwidth() or rect[3] > root.winfo_screenheight():
        raise RuntimeError("Окно должно целиком помещаться на экране.")
    ImageGrab.grab(rect).save(REPORT / f"interface-{name}.png")


if __name__ == "__main__":
    REPORT.mkdir(exist_ok=True)
    root = tk.Tk()
    root.geometry("1010x635")
    app = App(root)
    capture("bezier")
    app.original.set(False)
    app.refined.set(True)
    app.schedule()
    capture("refined")
    app.switch(True)
    capture("points")
    app.step(1)
    capture("polygons")
    app.original.set(False)
    app.step(1)
    capture("cube")
    app.modes[0].invoke()
    app.reset()
    for k, value in dict(rows=3, cols=5, u=0.25, v=0.75, nu=12, nv=8).items():
        app.fields[k].set(value)
    app.apply()
    capture("rectangle")
    root.destroy()

    with TemporaryDirectory() as temp:
        folder = Path(temp)
        export(folder)
        (REPORT / "metrics.json").write_bytes((folder / "metrics.json").read_bytes())
        strip = Image.new("RGB", (3 * 760, 600))
        for i in range(3):
            with Image.open(folder / f"elbow-{i+1}.png") as image:
                strip.paste(image, (760 * i, 0))
        strip.save(REPORT / "elbow.png")
