from PIL import ImageGrab
from pathlib import Path
def capture(name="interface"):
    root.update()
    root.after(100)
    root.update()
    x,y=root.winfo_rootx(),root.winfo_rooty()
    assert root.winfo_width()+x<=root.winfo_screenwidth()
    assert root.winfo_height()+y<=root.winfo_screenheight()
    ImageGrab.grab((x,y,x+root.winfo_width(),y+root.winfo_height())).save("report/"+name+".png")

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab10 import tk, Window
root = tk.Tk()
win = Window(root)
root.update()
capture("interface-quadratic")
win.switch("cubic")
capture("interface-cubic")
win.switch("surface")
capture("interface-surface")
win.refined.set(False)
win.draw()
capture("interface-surface-original")
root.destroy()
