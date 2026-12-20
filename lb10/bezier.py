"""Составные кривые и тензорная поверхность Безье."""
from math import comb

QUADRATIC = [(-5, -2), (-4, 4), (-1, 1), (1, -4), (5, 1)]
CUBIC = [(-5, -2), (-4, 3), (-2, 3), (0, -1),
         (2, -4), (3, -3), (4, 1), (5.5, 2.4)]
HEIGHTS = [(-1.1, 0.5, 2.2, 0.4), (0, 5, 3.8, -1.2), (0.9, 2.7, -2.2, -0.3)]
GRID = [[(-4+8*i/3, -3+3*j, z) for i, z in enumerate(row)]
        for j, row in enumerate(HEIGHTS)]


def mix(p, q, t):
    return tuple((1-t)*a + t*b for a, b in zip(p, q))


def levels(points, t):
    rows = [points]
    while len(rows[-1]) > 1:
        prev = rows[-1]
        rows.append([mix(a, b, t) for a, b in zip(prev, prev[1:])])
    return rows


def split(points, t):
    rows = levels(points, t)
    return [row[0] for row in rows], [row[-1] for row in reversed(rows)]


def segments(points, degree):
    if len(points) < 2 or degree not in (2, 3):
        raise ValueError("Выберите степень 2 или 3 и задайте хотя бы две вершины")
    result = []
    for start in range(0, len(points)-1, degree):
        part = points[start:start+degree+1]
        while len(part) < degree+1:
            n = len(part)
            inner = [mix(part[i], part[i-1], i/n) for i in range(1, n)]
            part = [part[0], *inner, part[-1]]
        result.append(part)
    return result


def curve(parts, count):
    samples = [parts[0][0]]
    for part in parts:
        for k in range(1, count+1):
            samples.append(levels(part, k/count)[-1][0])
    return samples


def weights(n, t):
    return [comb(n, i)*t**i*(1-t)**(n-i) for i in range(n+1)]


def blend(points, coeff):
    return tuple(sum(a*w for a, w in zip(axis, coeff)) for axis in zip(*points))


def surface(grid, u, v):
    wu = weights(len(grid[0])-1, u)
    rows = [blend(row, wu) for row in grid]
    return blend(rows, weights(len(grid)-1, v))


def mesh(grid, nu, nv):
    along_u = []
    for i in range(nu+1):
        coeff = weights(len(grid[0])-1, i/nu)
        along_u.append([blend(row, coeff) for row in grid])
    return [[blend(col, weights(len(grid)-1, j/nv)) for col in along_u]
            for j in range(nv+1)]


def patches(grid, u, v):
    halves = zip(*(split(row, u) for row in grid))
    result = []
    for half in halves:
        columns = zip(*half)
        for side in zip(*(split(col, v) for col in columns)):
            result.append([list(row) for row in zip(*side)])
    return result


def resize(grid, cols, rows):
    new = []
    for j in range(rows):
        row = []
        for i in range(cols):
            r, c = min(j, len(grid)-1), min(i, len(grid[0])-1)
            x, y, z = grid[r][c]
            row.append((min(10000, x+(i-c)), min(10000, y+(j-r)), z))
        new.append(row)
    return new
