"""Геометрия поверхностей. Номера вершин внутри программы начинаются с нуля."""
from math import comb
from typing import NamedTuple


class Mesh(NamedTuple):
    points: list
    faces: list


def grid_mesh(rows):
    """Соседние строки и столбцы образуют четырёхугольники."""
    w = len(rows[0])
    faces = []
    for j in range(len(rows) - 1):
        for i in range(w - 1):
            a = j * w + i
            faces.append((a, a + 1, a + w + 1, a + w))
    return Mesh([p for row in rows for p in row], faces)


def bernstein(n, t):
    return [comb(n, i) * t**i * (1 - t)**(n - i) for i in range(n + 1)]


def weighted(points, weights):
    return tuple(sum(x * b for x, b in zip(axis, weights)) for axis in zip(*points))


def bezier(grid, us, vs):
    """Вычислить S(u, v) на декартовом произведении двух наборов параметров."""
    columns = []
    for u in us:
        bu = bernstein(len(grid[0]) - 1, u)
        columns.append([weighted(row, bu) for row in grid])
    result = []
    for v in vs:
        bv = bernstein(len(grid) - 1, v)
        result.append([weighted(column, bv) for column in columns])
    return result


def split_line(points, t):
    """Крайние точки уровней де Кастельжо в порядке обхода двух частей."""
    left, right = [points[0]], [points[-1]]
    while len(points) > 1:
        points = [tuple((1 - t) * x + t * y for x, y in zip(p, q))
                  for p, q in zip(points, points[1:])]
        left.append(points[0])
        right.append(points[-1])
    return left + right[-2::-1]


def split_grid(grid, u, v):
    """Объединить контрольные сетки четырёх участков без повторения общих рядов."""
    rows = [split_line(row, u) for row in grid]
    columns = [split_line(col, v) for col in zip(*rows)]
    return list(zip(*columns))


def cube():
    top = [(1, -1, 1), (1, 1, 1), (-1, 1, 1), (-1, -1, 1)]
    points = top + [(x, y, -1) for x, y, z in top]
    faces = [(0, 1, 2, 3), (7, 6, 5, 4)]
    for i in range(4):
        j = (i + 1) % 4
        faces.append((i, i + 4, j + 4, j))
    return Mesh(points, faces)


def elbow():
    """Г-образный пример из трёх ячеек с общими рёбрами и без внутренних стенок."""
    block = cube()
    points = []
    boundary = {}
    for dx, dy in [(-1, -1), (-1, 1), (1, 1)]:
        indices = []
        for x, y, z in block.points:
            p = (x + dx, y + dy, z)
            if p not in points:
                points.append(p)
            indices.append(points.index(p))
        for face in block.faces:
            new = tuple(indices[i] for i in face)
            key = frozenset(new)
            if key in boundary:
                del boundary[key]
            else:
                boundary[key] = new
    return Mesh(points, list(boundary.values()))


def mean(points):
    return tuple(sum(axis) / len(points) for axis in zip(*points))


def corner(polygon, k, center=None):
    """P, середины двух рёбер, центр грани и новая точка у k-й вершины."""
    p = polygon[k]
    a = mean([polygon[k - 1], p])
    b = mean([p, polygon[(k + 1) % len(polygon)]])
    if center is None:
        center = mean(polygon)
    return p, a, b, center, mean([p, a, b, center])


def doo_sabin(mesh):
    """Один шаг для замкнутой сетки с согласованным обходом граней."""
    points, faces = mesh
    new = []
    inner = []
    sides = {}
    around = [{} for p in points]

    # Угол каждой грани получает собственную точку, даже у общей вершины.
    for face in faces:
        if len(face) < 3 or len(set(face)) != len(face):
            raise ValueError("Для грани нужны разные вершины, не менее трёх.")
        if min(face) < 0 or max(face) >= len(points):
            raise ValueError("Номер вершины в грани выходит за пределы списка.")
        polygon = [points[i] for i in face]
        center = mean(polygon)
        ids = tuple(range(len(new), len(new) + len(face)))
        inner.append(ids)
        for k, v in enumerate(face):
            new.append(corner(polygon, k, center)[-1])
            edge = (face[k - 1], v)
            if edge in sides:
                raise ValueError("Ребро повторено. Проверьте порядок обхода граней.")
            sides[edge] = (ids[k - 1], ids[k])

    # Каждому ребру соответствуют две противоположно направленные стороны.
    bridges = []
    for (u, v), (a, b) in sides.items():
        if (v, u) not in sides:
            raise ValueError(f"Ребро {u+1}–{v+1} принадлежит только одной грани.")
        if u < v:
            c, d = sides[v, u]
            bridges.append((b, a, d, c))
            around[u][d] = a
            around[v][b] = c

    # У исходной вершины обходим соседние грани циклически, без сортировки в 3D.
    caps = []
    for i, following in enumerate(around):
        if len(following) < 3:
            raise ValueError(f"У вершины {i+1} должно сходиться не менее трёх граней.")
        ring = []
        start = current = next(iter(following))
        while current in following:
            ring.append(current)
            current = following.pop(current)
        if following or current != start:
            raise ValueError(f"Грани у вершины {i+1} не образуют единого кольца.")
        caps.append(tuple(ring))
    return Mesh(new, inner + bridges + caps)


def refine(mesh, level):
    """Сетки до и после выбранного шага."""
    for _ in range(level):
        previous = mesh
        mesh = doo_sabin(mesh)
    return previous, mesh


def example_grid():
    heights = [[0, 0.5, 1.0, 0], [1.5, 2.5, -1.0, -1.5],
               [0.5, 1.5, -2.0, 0.5], [-1, 0, 1.0, 1.5]]
    return [[(i - 1.5, j - 1.5, z) for i, z in enumerate(row)]
            for j, row in enumerate(heights)]


def resize(grid, width, height):
    result = []
    for j in range(height):
        row = []
        for i in range(width):
            r, c = min(j, len(grid) - 1), min(i, len(grid[0]) - 1)
            x, y, z = grid[r][c]
            row.append((x + i - c, y + j - r, z))
        result.append(row)
    return result


class Scene(NamedTuple):
    original: Mesh
    surface: Mesh
    refined: Mesh
    guides: list
    data: dict
    stage: int = 0


def bezier_scene(grid, u=0.4, v=0.6, nu=20, nv=20):
    us = [i / nu for i in range(nu + 1)]
    vs = [j / nv for j in range(nv + 1)]
    surface = grid_mesh(bezier(grid, us, vs))
    net = grid_mesh(split_grid(grid, u, v))
    guides = [bezier(grid, us, [v])[0], [row[0] for row in bezier(grid, [u], vs)]]
    return Scene(grid_mesh(grid), surface, net, guides, {"S": bezier(grid, [u], [v])[0][0]})


def doo_scene(mesh, level=1, stage=3, face=0, index=0):
    before, after = refine(mesh, level)
    if not 0 <= face < len(before.faces):
        raise ValueError(f"Номер грани от 1 до {len(before.faces)}.")
    indices = before.faces[face]
    if not 0 <= index < len(indices):
        raise ValueError(f"Номер угла от 1 до {len(indices)}.")
    polygon = [before.points[i] for i in indices]
    data = dict(zip(("P", "A", "B", "C", "Q"), corner(polygon, index)))
    if stage == 1:
        surface = before
    elif stage == 2:
        surface = Mesh(after.points, after.faces[:len(before.faces)])
    else:
        surface = after
    return Scene(mesh, surface, after, [polygon + [polygon[0]]], data, stage)
