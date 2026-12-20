from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import lab6 as lab


class Tests(TestCase):
    def test_matrix_inverse(self):
        for axis in ("horizontal", "vertical"):
            for angle in (0, 30, 45.5, -90, 180):
                m = lab.matrix((112, 79), angle, axis)
                a, b, c, d, e, f = m
                u, v = a*10+b*3+c, d*10+e*3+f
                a, b, c, d, e, f = lab.inverse(m)
                self.assertAlmostEqual(a*u+b*v+c, 10)
                self.assertAlmostEqual(d*u+e*v+f, 3)
        with self.assertRaises(ValueError):
            lab.inverse((1, 2, 0, 2, 4, 0))
        with self.assertRaises(ValueError):
            lab.matrix((3, 3), float("nan"), "vertical")

    def test_order(self):
        src = lab.Image.new("RGB", (7, 7))
        src.putpixel((4, 1), (1, 2, 3))
        for axis, point in (("vertical", (1, 4)), ("horizontal", (5, 2))):
            out, stats = lab.process(src, 90, axis)
            self.assertEqual(out["affine"].getpixel(point), (1, 2, 3))
            self.assertEqual(stats["mae"], 0)

    def test_all_columns(self):
        src = lab.read_rgb(lab.DEMO)
        im, n = lab.nonlinear(src)
        self.assertEqual(n, 0)
        for i in range(im.width):
            x = round((i**3)**0.2)
            self.assertEqual(im.crop((i, 0, i+1, im.height)).tobytes(),
                             src.crop((x, 0, x+1, im.height)).tobytes())

    def test_restoration(self):
        src = lab.read_rgb(lab.DEMO)
        out, stats = lab.process(src, 30, "vertical")
        self.assertEqual(stats["outside"], [49070, 49070, 0])
        error = sum(abs(a-b) for a, b in zip(src.tobytes(), out["restored"].tobytes()))
        self.assertAlmostEqual(stats["mae"], error/(640*420*3))

    def test_window(self):
        root = lab.tk.Tk()
        self.addCleanup(root.destroy)
        w = lab.Window(root)
        root.update()
        with TemporaryDirectory() as d:
            path = lab.Path(d)/"test.png"
            lab.Image.new("RGB", (11, 17), "red").save(path)
            with patch.object(lab.filedialog, "askopenfilename", return_value=path):
                w.open()
            w.run(w.restore)
            self.assertNotIn("restored", w.images)
            w.axis.set("Горизонталь")
            w.angle.set("0")
            w.turn()
            w.images["affine"].putpixel((0, 2), (2, 5, 1))
            w.angle.set("45")
            w.restore()
            self.assertEqual(w.images["restored"].getpixel((0, 14)), (2, 5, 1))
            w.run(w.power)
            root.update()
            with patch.object(lab.filedialog, "askdirectory", return_value=d):
                w.export()
            with patch.object(lab.filedialog, "asksaveasfilename", return_value=path):
                w.single("restored")
            for key in ("affine", "restored", "nonlinear"):
                im = lab.read_rgb(lab.Path(d)/(key+".png"))
                self.assertEqual(im.tobytes(), w.images[key].tobytes())
            self.assertEqual(lab.read_rgb(path).tobytes(), w.images["restored"].tobytes())


if __name__ == "__main__":
    main()
