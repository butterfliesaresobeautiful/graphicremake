"""Сопоставить сохранённые растры опытов в порядке методов."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

for title, rows in {
    "scale": ["scale-up", "scale-down"],
    "rotation": ["rotate-positive", "rotate-negative"],
    "shear": ["shear-positive", "shear-negative"],
    "combined": ["identity", "combined"],
}.items():
    page = Image.new("RGB", (1440, 838), "#ebeff3")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(30)
    for i, name in enumerate(["nearest", "bilinear", "bicubic"]):
        draw.text((i*480+240, 24), name, "#192f46", font, anchor="mm")
        for j, row in enumerate(rows):
            with Image.open(Path("images")/row/(name+".png")) as im:
                im.thumbnail((468, 382))
                page.paste(im, (i*480+(480-im.width)//2,
                                48+395*j+(395-im.height)//2))
    page.save("report/comparison-"+title+".png")
