from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
import numpy as np
import lab8 as lab


class Tests(TestCase):
    def test_sixteen_nodes(self):
        offsets = [(0, 0), (0, 1), (1, 0), (1, 1), (0, -1), (-1, 0), (1, -1),
                   (-1, 1), (0, 2), (2, 0), (-1, -1), (1, 2), (2, 1),
                   (-1, 2), (2, -1), (2, 2)]
        expected = [945, 315, -945, 315, -63, -105, -63, -35, -45, -105,
                    7, -45, -35, 315, 7, 5]
        for (i, j), value in zip(offsets, expected):
            rgb = np.zeros((7, 7, 3))
            rgb[3+j, 2+i, 0] = 1
            _, _, c = lab.interpolate(rgb, np.array([2.25]), np.array([3.5]))
            self.assertAlmostEqual(c[0, 0], value/2048)

    def test_integer_c14(self):
        src = lab.Image.new("RGB", (6, 6), (18, 36, 54))
        out, _ = lab.transform(src, lab.PRESETS["identity"])
        for name in ("nearest", "bilinear"):
            self.assertEqual(out[name].tobytes(), src.tobytes())
        self.assertEqual(out["bicubic"].getpixel((3, 2)), (24, 48, 72))

    def test_samples(self):
        a = np.arange(16).reshape(4, 4, 1)*20
        p, q, _ = lab.interpolate(a, np.array([1.25, -0.2]), np.array([2.5, 0.0]))
        np.testing.assert_array_equal(p[:, 0], [260, 0])
        np.testing.assert_allclose(q[:, 0], [225, 0])

    def test_quarter_turn(self):
        a = np.arange(60, dtype=np.uint8).reshape(4, 5, 3)
        out, _ = lab.transform(lab.Image.fromarray(a), (1, 1, 90, 0, 0))
        np.testing.assert_array_equal(np.asarray(out["nearest"]), np.rot90(a, -1))

    def test_sizes(self):
        expected = [(480, 360), (816, 504), (264, 234), (593, 544),
                    (565, 485), (642, 432), (606, 408), (639, 553)]
        for params, size in zip(lab.PRESETS.values(), expected):
            self.assertEqual(lab.geometry(480, 360, *params)[:2], size)
        with self.assertRaises(ValueError):
            lab.geometry(50, 60, 1, 1, 0, 1, 1)

    def test_window(self):
        root = lab.tk.Tk()
        self.addCleanup(root.destroy)
        w = lab.Window(root)
        root.update()
        with TemporaryDirectory() as folder:
            path = lab.Path(folder)/"src.png"
            lab.Image.new("RGB", (64, 55), "teal").save(path)
            with patch.object(lab.filedialog, "askopenfilename", return_value=path):
                w.open()
            for i, params in enumerate(lab.PRESETS.values()):
                w.menu.current(i)
                w.preset()
                root.update()
                self.assertEqual(tuple(w.stats["parameters"]), params)
            w.zoom.set(True)
            w.show()
            w.fields[0].set("1,5")
            w.build()
            self.assertEqual(w.stats["parameters"][0], 1.5)
            w.fields[0].set("-5")
            w.build()
            self.assertEqual(w.stats["parameters"][0], 1.5)
            with patch.object(lab.filedialog, "askdirectory", return_value=folder):
                w.export()
            for name in lab.NAMES:
                got = lab.read_rgb(lab.Path(folder)/(name+".png"))
                self.assertEqual(got.tobytes(), w.images[name].tobytes())


if __name__ == "__main__":
    main()
