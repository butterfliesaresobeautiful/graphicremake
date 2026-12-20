import math
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import lab4 as lab


class Tests(TestCase):
    def test_width(self):
        for w in (51, 280, 315):
            arcs = lab.arcs(320, 240, w, False)
            points = []
            for i, (x, y, lo, hi) in enumerate(arcs):
                self.assertAlmostEqual(math.dist((x, y), arcs[i-1][:2]), w)
                for t in range(lo, hi+1):
                    points.append((x+w*math.cos(math.radians(t)),
                                   y+w*math.sin(math.radians(t))))
            for angle in range(180):
                c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
                p = [x*c+y*s for x, y in points]
                self.assertAlmostEqual(max(p)-min(p), w)

    def test_bresenham_steps(self):
        self.assertEqual(list(lab.bresenham(5)), [(0, 5), (1, 5), (2, 5), (3, 4)])
        for r in range(1, 301):
            for x, y in lab.bresenham(r):
                self.assertLessEqual(x, y)
                self.assertLess(abs(math.hypot(x, y)-r), 1)

    def test_circle(self):
        for mask in lab.masks((137, 120), 50, 51, 35, True):
            for p in [(50, 16), (50, 86), (15, 51), (85, 51)]:
                self.assertEqual(mask.getpixel(p), 255)
            self.assertEqual(mask.getpixel((50, 51)), 0)

    def test_connected_and_counts(self):
        layers = lab.masks((640, 480), 320, 240, 280, False)
        sets = []
        for im in layers:
            points = {(i%640, i//640) for i, b in enumerate(im.tobytes()) if b}
            sets.append(points.copy())
            stack = [points.pop()]
            while stack:
                x, y = stack.pop()
                for i in range(x-1, x+2):
                    for j in range(y-1, y+2):
                        if (i, j) in points:
                            points.remove((i, j))
                            stack.append((i, j))
            self.assertFalse(points)
        _, s = lab.render(lab.background(None))
        self.assertEqual(s["common"], len(set.intersection(*sets)))
        self.assertEqual(s["different"], len(set.union(*sets))-s["common"])

    def test_gui(self):
        root = lab.tk.Tk()
        self.addCleanup(root.destroy)
        w = lab.Window(root)
        root.update()
        with TemporaryDirectory() as d:
            p = lab.Path(d)/"bg.png"
            lab.Image.new("RGB", (300, 270), "gold").save(p)
            w.values[2].set(135)
            with patch.object(lab.filedialog, "askopenfilename", return_value=p):
                w.open()
            w.compare.set(True)
            w.show()
            root.update()
            self.assertEqual(w.stats["r"], 135)
            w.circle.set(True)
            w.values[3].set(75)
            w.build()
            with patch.object(lab.filedialog, "askdirectory", return_value=d):
                w.export()
            self.assertTrue(w.stats["circle"])
            with lab.Image.open(lab.Path(d)/"native.png") as im:
                self.assertEqual(im.getpixel((0, 0)), (255, 215, 0))
                self.assertEqual(im.size, (300, 270))
            w.values[3].set(-1)
            w.build()
            self.assertEqual(w.stats["r"], 75)


if __name__ == "__main__":
    main()
