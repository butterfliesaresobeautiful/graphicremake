"""Геометрия варианта 28, растеризация выпуклых граней и проверка глубины."""
from math import cos, sin, radians, pi, ceil
from typing import NamedTuple

import numpy as np


# Центры куба, усечённой пирамиды и цилиндра в системе наблюдателя.
START = ((-1.12, 0.55, 0.0), (1.15, 0.40, -4.5), (0.12, -1.08, 4.5))
COLORS = ((69, 140, 240), (249, 156, 60), (31, 185, 157))
SIDES = 48


class Face(NamedTuple):
    body: int          # 1, 2, 3. Ноль в буфере означает фон.
    number: int        # Номер грани внутри тела, начиная с 1.
    points: np.ndarray
    color: tuple


class Step(NamedTuple):
    body: int
    face: int
    z: float
    before: float
    accepted: bool
    after: float
    winner: int
    color: tuple


class Frame(NamedTuple):
    rgb: np.ndarray
    depth: np.ndarray
    body: np.ndarray
    face: np.ndarray
    steps: list


def solid(base, top, height):
    """Соединить соответствующие вершины нижнего и верхнего оснований."""
    n = len(base)
    points = [(x, -height / 2, z) for x, z in base]
    points.extend((x, height / 2, z) for x, z in top)
    faces = [list(range(n)), list(reversed(range(n, 2*n)))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, i+n, j+n, j])
    return np.array(points), faces


def square(side):
    a = side / 2
    return [(-a, -a), (a, -a), (a, a), (-a, a)]


def rotate(vertices, tilt, turn):
    x, y = radians(tilt), radians(turn)
    rx = np.array([[1, 0, 0], [0, cos(x), -sin(x)], [0, sin(x), cos(x)]])
    ry = np.array([[cos(y), 0, sin(y)], [0, 1, 0], [-sin(y), 0, cos(y)]])
    return vertices @ (rx @ ry).T


def models():
    circle = [(1.36 * cos(2*pi*i/SIDES), 1.36 * sin(2*pi*i/SIDES)) for i in range(SIDES)]
    return [
        (solid(square(2.7), square(2.7), 2.7), 23, -32),
        (solid(square(3.2), square(1.55), 3.0), 22, 27),
        (solid(circle, circle, 2.55), 24, 0),
    ]


def pixels_per_unit(size, zoom):
    return min(size[0] / 8, size[1] / 7.5) * zoom


def project(size, positions=START, zoom=1.0):
    """Ортографическая проекция вдоль −Z. Большая глубина ближе к наблюдателю."""
    width, height = size
    k = pixels_per_unit(size, zoom)
    result = []
    for body, ((mesh, tilt, turn), center, rgb) in enumerate(zip(models(), positions, COLORS), 1):
        vertices, faces = mesh
        xyz = rotate(vertices, tilt, turn) + center
        screen = xyz * [k, -k, 1] + [width / 2, height / 2, 0]
        for number, indices in enumerate(faces, 1):
            a, b, c = xyz[indices[:3]]
            normal = np.cross(b - a, c - a)
            light = np.dot(normal, [-0.48, 0.78, 0.4]) / np.linalg.norm(normal)
            color = np.clip(np.array(rgb) * (0.81 + 0.36 * light) + 6, 0, 255)
            result.append(Face(body, number, screen[indices], tuple(map(int, color))))
    return result


def rasterize(points, size):
    """Срез буфера, маска покрытия и значения z в центрах пикселей грани."""
    width, height = size
    x, y, z = points.T
    x0, x1 = max(0, ceil(min(x)-0.5)), min(width, ceil(max(x)-0.5))
    y0, y1 = max(0, ceil(min(y)-0.5)), min(height, ceil(max(y)-0.5))
    if x0 >= x1 or y0 >= y1:
        return None
    a, b, c = np.cross(points[1] - points[0], points[2] - points[0])
    if abs(c) < 1e-12:
        return None

    # На каждой строке ищем левую и правую точки пересечения с контуром.
    xs = np.arange(x0, x1) + 0.5
    ys = np.arange(y0, y1) + 0.5
    left = np.full(len(ys), np.inf)
    right = np.full(len(ys), -np.inf)
    for edge in range(len(points)):
        i, j = sorted((edge - 1, edge), key=lambda idx: y[idx])
        rows = (y[i] <= ys) & (ys < y[j])
        if rows.any():
            hit = x[i] + (ys[rows] - y[i]) * (x[j] - x[i]) / (y[j] - y[i])
            left[rows] = np.minimum(left[rows], hit)
            right[rows] = np.maximum(right[rows], hit)
    inside = (left[:, None] <= xs) & (xs < right[:, None])
    depth = z[0] - (a * (xs - x[0]) + b * (ys[:, None] - y[0])) / c
    return (slice(y0, y1), slice(x0, x1)), inside, depth


def render(faces, background, pixel):
    """Записать все грани без предварительной сортировки. Сохранить ход сравнения."""
    height, width = background.shape[:2]
    px, py = pixel
    if not (0 <= px < width and 0 <= py < height):
        raise ValueError("Пиксель вне кадра")
    rgb = background.copy()
    depth = np.full((height, width), -np.inf)
    body = np.zeros((height, width), dtype=np.uint8)
    number = np.zeros_like(body)
    steps = []
    for face in faces:
        part = rasterize(face.points, (width, height))
        if part is None:
            continue
        region, inside, z = part
        write = inside & (z >= depth[region])
        before = depth[py, px]
        depth[region][write] = z[write]
        rgb[region][write] = face.color
        body[region][write] = face.body
        number[region][write] = face.number

        # Используем ту же маску записи, что и при построении кадра.
        j, i = py - region[0].start, px - region[1].start
        if 0 <= j < inside.shape[0] and 0 <= i < inside.shape[1] and inside[j, i]:
            steps.append(Step(face.body, face.number, float(z[j, i]), float(before),
                              bool(write[j, i]), float(depth[py, px]), int(body[py, px]),
                              tuple(map(int, rgb[py, px]))))
    return Frame(rgb, depth, body, number, steps)
