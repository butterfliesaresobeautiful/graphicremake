"""Снимки работающего окна с тем же размером кадра, что в пакетном опыте."""
from pathlib import Path
import sys
import tkinter as tk

from PIL import ImageGrab

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from lab14 import App, SIZE, example_pixel, export


def capture(name):
    root.update()
    root.after(120)
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    if x < 0 or y < 0 or x+w > root.winfo_screenwidth() or y+h > root.winfo_screenheight():
        raise RuntimeError("Окно должно целиком помещаться на экране.")
    if app.size != SIZE or app.pixel != example_pixel(SIZE):
        raise RuntimeError("Проверьте размер области построения и положение пикселя.")
    ImageGrab.grab((x, y, x+w, y+h)).save(BASE / "report" / f"interface-{name}.png")


if __name__ == "__main__":
    export(BASE / "images")
    (BASE / "report").mkdir(exist_ok=True)
    root = tk.Tk()
    app = App(root)
    root.update()
    w = root.winfo_width() - app.size[0] + SIZE[0]
    h = root.winfo_height() - app.size[1] + SIZE[1]
    root.geometry(f"{w}x{h}")
    capture("scene")
    app.modes["wire"].invoke()
    capture("wire")
    app.modes["scene"].invoke()
    app.table.selection_set("3")
    capture("step")
    app.fields[2].set(-9)
    app.apply()
    capture("moved")
    app.modes["depth"].invoke()
    capture("depth")
    root.destroy()
