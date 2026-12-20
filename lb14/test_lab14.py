"""Проверки Z-буфера, контрольного опыта, интерфейса и экспорта."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest import TestCase, mock

import numpy as np
from PIL import Image

from lab14 import App, SIZE, example_pixel, export
from views import background, magnify, view
from zbuffer import Face, START, SIDES, models, project, render


def quad(body, z_left, z_right):
    xyz = [(0, 0, z_left), (4, 0, z_right), (4, 3, z_right), (0, 3, z_left)]
    return Face(body, 1, np.array(xyz, dtype=float), (body*50, 0, 0))


class RasterTests(TestCase):
    def setUp(self):
        self.bg = np.zeros((3, 4, 3), dtype=np.uint8)

    def test_background_and_outside(self):
        f = render([], self.bg, (0, 0))
        self.assertTrue(np.isneginf(f.depth).all())
        self.assertFalse(f.body.any())
        self.assertEqual(f.steps, [])
        with self.assertRaises(ValueError):
            render([], self.bg, (-1, 2))

    def test_crossing_planes(self):
        # z=x и z=4−x. Левая и правая половины принадлежат разным граням.
        faces = [quad(1, 0, 4), quad(2, 4, 0)]
        f = render(faces, self.bg, (2, 1))
        np.testing.assert_array_equal(f.body, [[2, 2, 1, 1]]*3)
        np.testing.assert_allclose(f.depth, [[3.5, 2.5, 2.5, 3.5]]*3)
        self.assertEqual([s.accepted for s in f.steps], [True, False])
        self.assertEqual(f.steps[1].before, 2.5)
        self.assertEqual(f.steps[1].z, 1.5)
        self.assertEqual(f.steps[1].after, 2.5)
        np.testing.assert_array_equal(f.rgb, render(faces[::-1], self.bg, (2, 1)).rgb)

    def test_equal_depth_and_negative_depth(self):
        f = render([quad(1, -8, -8), quad(2, -8, -8)], self.bg, (1, 1))
        self.assertTrue(all(s.accepted for s in f.steps))
        self.assertTrue(np.all(f.depth == -8))
        self.assertTrue(np.all(f.body == 2))
        self.assertEqual(tuple(f.rgb[1, 1]), (100, 0, 0))

    def test_shared_diagonal(self):
        p = np.array([(0, 0, 1), (3, 0, 1), (3, 3, 1), (0, 3, 1)], float)
        faces = [Face(1, 1, p[[0, 1, 2]], (100, 0, 0)), Face(2, 2, p[[0, 2, 3]], (0, 100, 0))]
        for i in range(3):
            f = render(faces, self.bg, (i, i))
            self.assertEqual(len(f.steps), 1)
            self.assertTrue(f.body[:, :3].all())
            self.assertFalse(f.body[:, 3].any())

    def test_clipping_and_degenerate_face(self):
        face = quad(1, 1, 1)
        edge = Face(3, 1, np.array([(1, 0, 0), (2, 1, 1), (3, 2, 2)]), (255, 0, 0))
        shifted = face._replace(points=face.points - (2, 1, 0))
        outside = face._replace(points=face.points + (10, 4, 3))
        f = render([edge, shifted, outside], self.bg, (1, 1))
        np.testing.assert_array_equal(f.body, [[1, 1, 0, 0], [1, 1, 0, 0], [0, 0, 0, 0]])
        self.assertEqual(len(f.steps), 1)


class SceneTests(TestCase):
    def test_geometry(self):
        meshes = models()
        self.assertEqual([len(m[0][1]) for m in meshes], [6, 6, SIDES+2])
        for (vertices, faces), _, _ in meshes:
            for ids in faces:
                a, b, c = vertices[ids[:3]]
                normal = np.cross(b-a, c-a)
                self.assertGreater(np.dot(normal, a), 0)
                np.testing.assert_allclose((vertices[ids]-a) @ normal, 0, atol=1e-10)

    def test_moving_cylinder(self):
        bg = background(SIZE, 1)
        x, y = example_pixel(SIZE)
        front = render(project(SIZE), bg, (x, y))
        positions = (*START[:2], (0.12, -1.08, -9))
        back = render(project(SIZE, positions), bg, (x, y))
        self.assertEqual((x, y), (410, 230))
        self.assertEqual([s.body for s in front.steps], [1, 1, 2, 2, 3, 3])
        self.assertEqual([s.accepted for s in front.steps], [True, True, False, False, True, False])
        self.assertEqual((front.body[y, x], back.body[y, x]), (3, 1))
        np.testing.assert_array_equal(front.body == 0, back.body == 0)
        self.assertTrue(np.all(front.depth >= back.depth))
        for a, b in zip(front.steps, back.steps):
            self.assertAlmostEqual(a.z - b.z, 13.5 if a.body == 3 else 0)
        for f in [front, back]:
            self.assertEqual(f.steps[-1].after, max(s.z for s in f.steps))
            self.assertEqual(f.steps[-1].after, f.depth[y, x])
            self.assertEqual(f.steps[-1].color, tuple(f.rgb[y, x]))

    def test_against_plane_equations(self):
        # Независимая проверка: пересечение луча с плоскостью и тест по полуплоскостям.
        size = 271, 205
        faces = project(size)
        frame = render(faces, background(size, 1), (0, 0))
        ys, xs = np.mgrid[4:size[1]:11, 7:size[0]:13]
        x, y = xs+0.5, ys+0.5
        expected = np.full_like(x, -np.inf)
        for face in faces:
            points = face.points
            a, b, c = points[:3]
            normal = np.cross(b-a, c-a)
            signs = []
            for p, q in zip(points, np.roll(points, 1, axis=0)):
                signs.append((q[0]-p[0])*(y-p[1]) - (q[1]-p[1])*(x-p[0]))
            inside = (np.min(signs, axis=0) >= 0) | (np.max(signs, axis=0) <= 0)
            z = (a @ normal - normal[0]*x - normal[1]*y) / normal[2]
            expected[inside] = np.maximum(expected[inside], z[inside])
        np.testing.assert_allclose(expected, frame.depth[ys, xs], atol=1e-9)

    def test_order_and_grid(self):
        size = 312, 241
        faces = project(size)
        f = render(faces, background(size, 1), (3, 3))
        g = render(faces[::-1], background(size, 1, False, False), (3, 3))
        np.testing.assert_array_equal(f.depth, g.depth)
        np.testing.assert_array_equal(f.body, g.body)
        self.assertFalse(np.array_equal(f.rgb, g.rgb))
        np.testing.assert_array_equal(f.rgb[f.body > 0], g.rgb[g.body > 0])

    def test_zoom_and_empty_depth_map(self):
        bg = background(SIZE, 1)
        f = render([], bg, (0, 0))
        self.assertEqual(view(f, [], bg, "depth").size, SIZE)
        image = magnify(f, bg, (0, 0), 0, 16, (180, 120))
        self.assertEqual(image.getpixel((90, 60)), tuple(bg[0, 0]))
        p = project(SIZE)[0].points
        q = project(SIZE, zoom=2)[0].points
        np.testing.assert_allclose(q[:, :2], p[:, :2]*2 - np.array(SIZE)/2)
        np.testing.assert_allclose(q[:, 2], p[:, 2])

    def test_export(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Кадры № 14"
            export(path)
            data = json.loads((path/"metrics.json").read_text(encoding="utf-8"))
            for name, winner in [("scene", 3), ("moved", 1)]:
                row = data[name]["steps"][-1]
                self.assertEqual(row["winner"], winner)
                self.assertEqual(sum(data[name]["visible_pixels"]), SIZE[0]*SIZE[1])
                with Image.open(path/(name+".png")) as im:
                    self.assertEqual(im.getpixel(tuple(data["pixel"])), tuple(row["color"]))
            self.assertEqual(len(list(path.glob("*.png"))), 5)


class WindowTests(TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.addCleanup(self.root.destroy)
        self.errors = []
        self.root.report_callback_exception = lambda t, e, tb: self.errors.append(e)
        self.app = App(self.root)
        self.root.update()

    def tearDown(self):
        self.root.update()
        self.assertEqual(self.errors, [])

    def test_probe_and_steps(self):
        app = self.app
        self.assertGreater(app.photo.width(), 200)
        self.assertEqual(app.step, 6)
        app.table.selection_set("3")
        self.root.update()
        self.assertEqual(app.step, 3)
        self.assertIn("<", app.comparison.cget("text"))
        app.back.invoke()
        app.next.invoke()
        self.assertEqual(app.step, 3)
        for event in ["<ButtonPress-1>", "<ButtonRelease-1>"]:
            app.canvas.event_generate(event, x=3, y=4)
        self.root.update()
        self.assertEqual(app.pixel, (3, 4))
        self.assertEqual(app.step, 0)
        self.assertEqual(app.table.get_children(), ("0",))

    def test_edit_and_reset(self):
        a = self.app
        for bad in ["", "inf", "NaN", "-101", "x"]:
            a.fields[2].set(bad)
            a.apply()
            self.assertEqual(a.positions, list(START))
        a.fields[2].set("-9,0")
        a.apply()
        self.root.update()
        self.assertEqual(a.frame.steps[-1].winner, 1)
        for key in ["depth", "wire", "scene"]:
            a.modes[key].invoke()
            self.assertEqual(a.mode, key)
        a.scale(40)
        self.root.update()
        self.assertEqual(a.zoom.get(), 140)
        a.reset()
        self.root.update()
        self.assertEqual(a.positions, list(START))
        self.assertEqual(a.frame.steps[-1].winner, 3)

    def test_drag_resize_and_save(self):
        a = self.app
        x, y = a.pixel
        for event, offset in [("<ButtonPress-1>", 0), ("<B1-Motion>", 30), ("<ButtonRelease-1>", 30)]:
            a.canvas.event_generate(event, x=x+offset, y=y)
        self.root.update()
        self.assertGreater(a.positions[2][0], START[2][0])
        self.root.geometry("940x635")
        self.root.update()
        self.assertEqual(a.size, (a.canvas.winfo_width(), a.canvas.winfo_height()))
        with TemporaryDirectory() as folder:
            target = Path(folder)/"Результат.png"
            with mock.patch("lab14.filedialog.asksaveasfilename", return_value=str(target)):
                a.save()
            with Image.open(target) as image:
                self.assertEqual(image.tobytes(), a.image.tobytes())
