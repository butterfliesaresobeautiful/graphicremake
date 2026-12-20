from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch
from PIL import ImageChops
import lab2 as lab


class Tests(TestCase):
    def test_all_pixels(self):
        src, _ = lab.read_rgb(lab.DEMO)
        pixels = src.load()
        marked, out, s = lab.transfer(src, lab.blank(1000, 720), 70)
        self.assertEqual(s["centers"], (70, 529, 500, 70))
        dest = out.load()
        counts = [0, 0]
        for y in range(out.height):
            for x in range(out.width):
                d2 = (x-500)**2 + (y-70)**2
                if d2 < 69.5**2:
                    counts[0] += 1
                    expected = pixels[x-430, y+459]
                elif d2 < 70.5**2:
                    counts[1] += 1
                    expected = (127, 255, 127)
                    self.assertEqual(marked.getpixel((x-430, y+459)), (255, 127, 127))
                else:
                    expected = (255, 255, 255)
                self.assertEqual(dest[x, y], expected)
        self.assertEqual(counts, [s["copied"], s["border"]])

    def test_edges(self):
        a = lab.blank(12, 12)
        a.putpixel((0, 0), (1, 2, 3))
        _, b, s = lab.transfer(a, lab.blank(8, 9), 3, (0, 0, 1, 1))
        self.assertEqual(b.getpixel((1, 1)), (1, 2, 3))
        self.assertEqual(b.getpixel((0, 0)), (0, 0, 0))
        self.assertGreater(s["black"], 0)
        with self.assertRaises(ValueError):
            lab.transfer(a, a, 3)
        with self.assertRaises(ValueError):
            lab.blank(-5, 0)

    def test_curve(self):
        src, _ = lab.read_rgb(lab.DEMO)
        stages = list(lab.stages(src, lab.blank(1000, 720), 70))
        self.assertEqual(stages[1][1].getpixel((500, 460)), (37, 57, 87))
        for x in range(-2, 3):
            self.assertEqual(stages[-1][1].getpixel((500+226*x, round(460-27.5*x**3))),
                             (18, 98, 191))

    def test_transparency(self):
        with TemporaryDirectory() as folder:
            p = lab.Path(folder) / "alpha.png"
            lab.Image.new("RGBA", (5, 5)).save(p)
            self.assertEqual(lab.read_rgb(p)[0].getpixel((0, 0)), (255,)*3)

    def test_window(self):
        root = lab.tk.Tk()
        self.addCleanup(root.destroy)
        win = lab.Window(root)
        root.update()
        win.act(0)
        with patch.object(lab.filedialog, "askopenfilename", return_value=lab.DEMO):
            win.act(1)
        for i in range(2, 5):
            win.act(i)
            root.update()
            self.assertEqual(len(win.images), i)
        with TemporaryDirectory() as folder:
            p = lab.Path(folder) / "result.png"
            with patch.object(lab.filedialog, "asksaveasfilename", return_value=p):
                win.act(5)
            with lab.Image.open(p) as saved:
                self.assertIsNone(ImageChops.difference(saved, win.images[-1]).getbbox())
        win.fields[2].set("24")
        win.act(6)
        self.assertEqual(win.fields[3].get(), "24")
        win.auto.set(False)
        win.toggle()
        win.fields[3].set("0")
        win.act(6)
        self.assertEqual(win.images[1].getpixel((490, 24)), (0, 0, 0))


if __name__ == "__main__":
    main()
