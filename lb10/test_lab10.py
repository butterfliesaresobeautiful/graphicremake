import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import bezier as bz
import lab10 as app


class Tests(TestCase):
    def same(self, p, q):
        self.assertLess(math.dist(p, q), 1e-9)

    def test_de_casteljau(self):
        for controls, degree in [(bz.QUADRATIC, 2), (bz.CUBIC, 3)]:
            for part in bz.segments(controls, degree):
                for t in [0, 0.25, 0.4, 0.5, 0.9, 1]:
                    rows = bz.levels(part, t)
                    self.assertEqual(list(map(len, rows)), list(range(degree+1, 0, -1)))
                    self.same(rows[-1][0], bz.blend(part, bz.weights(degree, t)))
                    left, right = bz.split(part, t)
                    self.same(left[-1], right[0])
                    for q in [0, 0.3, 1]:
                        self.same(bz.levels(left, q)[-1][0], bz.levels(part, t*q)[-1][0])
                        self.same(bz.levels(right, q)[-1][0],
                                  bz.levels(part, t+(1-t)*q)[-1][0])

    def test_arbitrary_vertices(self):
        for degree in [2, 3]:
            for n in [2, 3, 4, 5, 6, 8, 22, 128]:
                points = [(i, i*i) for i in range(n)]
                parts = bz.segments(points, degree)
                self.assertEqual(len(parts), math.ceil((n-1)/degree))
                self.assertTrue(all(len(part) == degree+1 for part in parts))
                pts = bz.curve(parts, 10)
                self.assertEqual(len(pts), len(parts)*10+1)
                self.assertEqual(pts[-1], points[-1])
                for i, part in enumerate(parts):
                    original = points[i*degree:i*degree+degree+1]
                    self.same(bz.levels(part, 0.35)[-1][0],
                              bz.levels(original, 0.35)[-1][0])

    def test_surface(self):
        grid = bz.GRID
        self.same(bz.surface(grid, 0.42, 0.6), (-0.64, 0.6, 1.870919968))
        for u in [0, 0.42, 1]:
            for v in [0, 0.6, 1]:
                rows = [bz.levels(row, u)[-1][0] for row in grid]
                self.same(bz.surface(grid, u, v), bz.levels(rows, v)[-1][0])
        mesh = bz.mesh(grid, 16, 12)
        self.assertEqual((len(mesh), len(mesh[0])), (13, 17))
        for j, row in enumerate(mesh):
            for i, p in enumerate(row):
                self.same(p, bz.surface(grid, i/16, j/12))

    def test_subdivision(self):
        for u, v in [(0, 0), (0.42, 0.6), (1, 0.7), (1, 1)]:
            parts = bz.patches(bz.GRID, u, v)
            self.assertEqual(len(parts), 4)
            for index, grid in enumerate(parts):
                for a in [0, 0.2, 1]:
                    for b in [0, 0.7, 1]:
                        x = u*a if index < 2 else u+(1-u)*a
                        y = v*b if index % 2 == 0 else v+(1-v)*b
                        self.same(bz.surface(grid, a, b), bz.surface(bz.GRID, x, y))

    def test_resize(self):
        grid = bz.resize(bz.GRID, 16, 16)
        self.assertEqual(bz.resize(grid, 4, 3), bz.GRID)
        self.same(bz.surface(grid, 1, 1), grid[-1][-1])
        self.assertEqual(len(bz.mesh(bz.resize(grid, 2, 2), 64, 64)), 65)


class Interface(TestCase):
    def setUp(self):
        self.root = app.tk.Tk()
        self.addCleanup(self.root.destroy)
        self.win = app.Window(self.root)
        self.root.update()

    def test_curve_controls(self):
        w = self.win
        w.canvas.event_generate("<ButtonPress-1>", x=52, y=51)
        self.assertEqual(len(w.data), 6)
        w.remove()
        self.assertEqual(len(w.data), 5)
        x, y = map(round, w.screen[0])
        w.canvas.event_generate("<ButtonPress-1>", x=x, y=y)
        w.canvas.event_generate("<B1-Motion>", x=x+10, y=y-20)
        self.assertNotEqual(w.data[0], bz.QUADRATIC[0])
        w.switch("cubic")
        w.step(2, 1)
        w.step(3, -1)
        self.assertEqual(w.params[2:], [2, 2])
        w.fields[0].set("1,2")
        w.apply()
        self.assertEqual(w.params[0], 0.5)
        w.fields[0].set("0,75")
        w.apply()
        self.assertEqual(w.params[0], 0.75)

    def test_surface_controls(self):
        w = self.win
        w.switch("surface")
        self.root.update()
        w.step(4, 1)
        w.step(5, 1)
        self.assertEqual((len(w.data), len(w.data[0])), (4, 5))
        w.coords[2].set("1.75")
        w.edit()
        self.assertEqual(w.data[0][0][2], 1.75)
        a = w.img.tobytes()
        w.refined.set(False)
        w.draw()
        self.assertNotEqual(w.img.tobytes(), a)
        b = w.img.tobytes()
        w.original.set(False)
        w.draw()
        self.assertNotEqual(w.img.tobytes(), b)
        angle = w.view
        w.canvas.event_generate("<ButtonPress-1>", x=10, y=10)
        w.canvas.event_generate("<B1-Motion>", x=20, y=18)
        self.assertNotEqual(w.view, angle)
        w.scale(1.2)
        w.fit()
        self.assertEqual(w.zoom, 1)
        with TemporaryDirectory() as folder:
            path = Path(folder)/"view.png"
            with patch.object(app.filedialog, "asksaveasfilename", return_value=path):
                w.save()
            with app.Image.open(path) as img:
                self.assertEqual(img.tobytes(), w.img.tobytes())


if __name__ == "__main__":
    main()
