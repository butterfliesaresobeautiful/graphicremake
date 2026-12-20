"""Ортографическая проекция, освещение граней и отображение контрольных сеток."""
from math import sin, cos, radians, hypot
from PIL import Image, ImageDraw, ImageFont

INK = "#243e62"
GREEN = "#007d73"
GOLD = "#de570b"
PURPLE = "#8145b5"
PAPER = "#fafcfe"
CAMERA = (32, 27, 1.0)


def project(camera, size, points):
    azimuth, altitude, zoom = camera
    ca, sa = cos(radians(azimuth)), sin(radians(azimuth))
    cb, sb = cos(radians(altitude)), sin(radians(altitude))

    def rotate(p):
        x, y, z = p
        horizontal, near = x * ca + y * sa, x * sa - y * ca
        return horizontal, near * sb - z * cb, near * cb + z * sb

    xs, ys, _ = zip(*(rotate(p) for p in points))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    w, h = size
    scale = 0.81 * zoom / max((max(xs) - min(xs)) / w, (max(ys) - min(ys)) / h, 1e-12)

    def screen(p):
        x, y, depth = rotate(p)
        return w / 2 + (x - cx) * scale, h / 2 + (y - cy) * scale, depth * scale

    return screen, rotate


def color(face, stage):
    # Нормаль в координатах экрана. Обе стороны поверхности видимы.
    a, b, c = face[0], face[1], face[-1]
    x, y, z = (q - p for p, q in zip(a, b))
    u, v, w = (q - p for p, q in zip(a, c))
    nx, ny, nz = y*w - z*v, z*u - x*w, x*v - y*u
    light = abs(-0.42 * nx - 0.72 * ny + 0.55 * nz) / max(hypot(nx, ny, nz), 1e-12)
    dark, bright = (32, 111, 158), (158, 228, 222)
    if stage == 1:
        dark, bright = (184, 202, 221), (235, 243, 250)
    return tuple(round(x + (y - x) * light) for x, y in zip(dark, bright))


def draw(scene, size, camera=CAMERA, original=True, refined=True, selected=None):
    """Вернуть изображение и экранные координаты исходных вершин для выбора мышью."""
    w, h = size
    scale = 2
    image = Image.new("RGB", (w * scale, h * scale), PAPER)
    pen = ImageDraw.Draw(image)
    screen, rotate = project(camera, image.size, scene.original.points)

    def line(points, fill, width=1):
        pen.line([p[:2] for p in points], fill, width=round(width * scale), joint="curve")

    def dot(p, fill, r=4):
        x, y = p[:2]
        r *= scale
        pen.ellipse((x-r, y-r, x+r, y+r), fill, outline="white", width=scale)

    def wire(points, faces, fill, radius):
        for f in faces:
            line([points[i] for i in (*f, f[0])], fill, 1.5)
        for p in points:
            dot(p, fill, radius)

    stage = scene.stage
    mesh = scene.surface
    vertices = [screen(p) for p in mesh.points]
    polygons = [[vertices[i] for i in f] for f in mesh.faces]
    polygons.sort(key=lambda f: sum(p[2] for p in f) / len(f))
    for face in polygons:
        pen.polygon([p[:2] for p in face], fill=color(face, stage))
        border = ("#51889e", "#9cacc4", "#136486", "#18688b")[stage]
        line(face + face[:1], border, 0.65 if stage == 0 else 1)
        if refined and stage in (2, 3):
            for p in face:
                dot(p, GREEN, 3 if len(vertices) > 250 else 4)

    if refined and stage in (0, 1):
        points = [screen(p) for p in scene.refined.points]
        if stage == 0:
            wire(points, scene.refined.faces, GREEN, 3.5)
        else:
            for p in points:
                dot(p, GREEN)

    source = [screen(p) for p in scene.original.points]
    if original:
        wire(source, scene.original.faces, INK, 4.5)
        if selected is not None:
            dot(source[selected], PURPLE, 6)

    if stage == 0:
        for guide in scene.guides:
            line([screen(p) for p in guide], GOLD, 2)
        dot(screen(scene.data["S"]), GOLD, 6)
    if stage in (1, 2):
        line([screen(p) for p in scene.guides[0]], GOLD, 2)
        p, a, b, c, q = map(screen, scene.data.values())
        if stage == 1:
            line([p, a, c, b, p], PURPLE, 1.5)
            for r in (p, a, b, c):
                dot(r, PURPLE, 5)
        dot(q, GOLD, 6)

    # Оси в левом нижнем углу вращаются вместе с поверхностью.
    font = ImageFont.load_default(size=13 * scale)
    origin = (52 * scale, (h - 50) * scale)
    for vector, name, fill in [((1, 0, 0), "X", "#b13a3a"), ((0, 1, 0), "Y", GREEN),
                               ((0, 0, 1), "Z", "#375bc2")]:
        x, y, z = rotate(vector)
        def end(length):
            return origin[0] + length * scale * x, origin[1] + length * scale * y
        line([origin, end(30)], fill, 2)
        pen.text(end(41), name, fill, font, anchor="mm")
    coords = [(x / scale, y / scale) for x, y, z in source]
    return image.resize(size, Image.Resampling.LANCZOS), coords
