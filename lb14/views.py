"""Отображение сцены, карты глубины и увеличенного фрагмента."""
from math import ceil
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from zbuffer import COLORS, pixels_per_unit

PAPER = "#f7f9fc"
INK = "#18304c"


def background(size, zoom, grid=True, axes=True):
    width, height = size
    cx, cy = width // 2, height // 2
    k = pixels_per_unit(size, zoom)
    image = Image.new("RGB", size, PAPER)
    pen = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=12)

    def label(x, y, text, color="#526981"):
        pen.text((x, y), text, color, font, anchor="mm", stroke_width=1, stroke_fill=PAPER)

    if grid:
        for size_axis, center in [(0, cx), (1, cy)]:
            limit = ceil(center / k)
            for i in range(-limit, limit+1):
                p = round(center + i*k)
                if size_axis == 0:
                    pen.line((p, 0, p, height), "#dee6ee")
                else:
                    pen.line((0, p, width, p), "#dee6ee")
    if axes:
        line = "#758ca5"
        pen.line((0, cy, width-9, cy), line)
        pen.line((cx, height, cx, 9), line)
        pen.polygon([(width-6, cy), (width-16, cy-4), (width-16, cy+4)], line)
        pen.polygon([(cx, 6), (cx-4, 16), (cx+4, 16)], line)
        label(width-16, cy-15, "X", INK)
        label(cx+15, 15, "Y", INK)
        if grid:
            for i in range(-int(cx/k), int(cx/k)+1):
                p = round(cx+i*k)
                pen.line((p, cy-3, p, cy+3), line)
                if i and 10 < p < width-23:
                    label(p, cy+14, str(i))
            for i in range(-int(cy/k), int(cy/k)+1):
                p = round(cy-i*k)
                pen.line((cx-3, p, cx+3, p), line)
                if i and 24 < p < height-10:
                    label(cx-16, p, str(i))
        # Z направлена из плоскости экрана к наблюдателю.
        x, y = 24, height-23
        pen.ellipse((x-7, y-7, x+7, y+7), PAPER, INK)
        pen.ellipse((x-2, y-2, x+2, y+2), INK)
        label(x+22, y, "+Z", INK)
    return np.asarray(image)


def visible_edges(frame):
    """Выделить границы видимых граней, объединив боковые грани цилиндра."""
    groups = frame.face.astype(np.uint16)
    groups[(frame.body == 3) & (groups > 2)] = 3
    groups += 100 * frame.body.astype(np.uint16)
    edges = np.zeros_like(frame.body, dtype=bool)
    for axis in [0, 1]:
        a, b = np.moveaxis(groups, axis, 0), np.moveaxis(edges, axis, 0)
        d = np.moveaxis(frame.depth, axis, 0)
        different = a[1:] != a[:-1]
        b[1:] |= different & (d[1:] >= d[:-1])
        b[:-1] |= different & (d[1:] < d[:-1])
    return edges


def view(frame, faces, bg, mode="scene"):
    if mode == "wire":
        image = Image.fromarray(bg.copy())
        pen = ImageDraw.Draw(image)
        for face in faces:
            poly = [tuple(p[:2]) for p in face.points]
            color = tuple(int(c * 0.8) for c in COLORS[face.body-1])
            pen.line(poly + poly[:1], color, width=1)
        return image
    rgb = frame.rgb.copy()
    if mode == "depth":
        filled = np.isfinite(frame.depth)
        z = frame.depth[filled]
        if z.size:
            t = (z-z.min()) / max(float(np.ptp(z)), 1e-12)
            low = np.array([31, 51, 93])
            high = np.array([136, 239, 219])
            rgb[filled] = low + (high-low) * t[:, None]
    edges = visible_edges(frame)
    rgb[edges] = rgb[edges] * 0.55
    return Image.fromarray(rgb)


def magnify(frame, bg, pixel, step, factor, size):
    """Увеличить соседние пиксели без сглаживания. В центре — запись шага."""
    px, py = pixel
    width, height = size
    nx, ny = width // (2*factor) + 1, height // (2*factor) + 1
    image = Image.fromarray(frame.rgb)
    crop = image.crop((px-nx, py-ny, px+nx+1, py+ny+1))
    color = frame.steps[step-1].color if step else tuple(map(int, bg[py, px]))
    crop.putpixel((nx, ny), color)
    w, h = crop.width * factor, crop.height * factor
    enlarged = crop.resize((w, h), Image.Resampling.NEAREST)
    pen = ImageDraw.Draw(enlarged, "RGBA")
    for x in range(0, w, factor):
        pen.line((x, 0, x, h), (15, 34, 56, 64))
    for y in range(0, h, factor):
        pen.line((0, y, w, y), (15, 34, 56, 64))
    x, y = nx*factor, ny*factor
    for pad, border in [(2, INK), (1, "white"), (0, INK)]:
        pen.rectangle((x-pad, y-pad, x+factor-1+pad, y+factor-1+pad), outline=border)
    x, y = (w-width)//2, (h-height)//2
    return enlarged.crop((x, y, x+width, y+height))
