"""Проверка математики, ввода сетки и настоящего окна Tk."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from unittest import TestCase, mock
from PIL import Image

from lab12 import App, counts, export, parse_mesh, FONT
from surfaces import (Mesh, bezier, bezier_scene, cube, doo_sabin, doo_scene,
                      elbow, example_grid, refine, resize, split_grid)


class BezierTests(TestCase):
    def test_bilinear(self):
        grid = [[(0, 0, 0), (1, 0, 0)], [(0, 1, 0), (1, 1, 1)]]
        self.assertEqual(bezier(grid, [0, 1], [0, 1]), grid)
        self.assertEqual(bezier(grid, [0.25], [0.5])[0][0], (0.25, 0.5, 0.125))

    def test_rectangular_grid(self):
        grid = resize(example_grid(), 5, 3)
        scene = bezier_scene(grid, 0.2, 0.8, 7, 4)
        self.assertEqual(len(scene.original.points), 15)
        self.assertEqual(len(scene.refined.points), 9 * 5)
        self.assertEqual(len(scene.surface.points), 8 * 5)
        self.assertEqual(len(scene.surface.faces), 7 * 4)
        self.assertEqual(scene.surface.points[-1], grid[-1][-1])

    def test_four_patches_are_exact(self):
        grid = resize(example_grid(), 3, 5)
        m, n = len(grid) - 1, len(grid[0]) - 1
        for u, v in [(0.4, 0.7), (0, 1), (1, 0)]:
            net = split_grid(grid, u, v)
            for i, (u0, u1) in enumerate([(0, u), (u, 1)]):
                for j, (v0, v1) in enumerate([(0, v), (v, 1)]):
                    patch = [r[i*n:i*n+n+1] for r in net[j*m:j*m+m+1]]
                    for a, b in [(0, 0), (1, 1), (0.2, 0.85)]:
                        q = bezier(patch, [a], [b])[0][0]
                        p = bezier(grid, [u0 + a*(u1-u0)], [v0 + b*(v1-v0)])[0][0]
                        for x, y in zip(p, q):
                            self.assertAlmostEqual(x, y, places=12)

    def test_intervals_do_not_change_the_split(self):
        a = bezier_scene(example_grid(), 0.4, 0.6, 1, 2)
        b = bezier_scene(example_grid(), 0.4, 0.6, 20, 20)
        self.assertEqual(a.refined, b.refined)
        self.assertEqual(a.data, b.data)
        for x, y in zip(a.data["S"], (-0.3, 0.3, 0.453888)):
            self.assertAlmostEqual(x, y)


class DooTests(TestCase):
    def test_first_face(self):
        s = doo_scene(cube(), stage=1)
        self.assertEqual(s.data, dict(P=(1, -1, 1), A=(0, -1, 1), B=(1, 0, 1),
                                      C=(0, 0, 1), Q=(0.5, -0.5, 1)))
        self.assertEqual(s.data["Q"], s.refined.points[0])
        self.assertEqual(s.surface, cube())
        self.assertEqual(len(doo_scene(cube(), stage=2).surface.faces), 6)
        self.assertEqual(Counter(map(len, s.refined.faces)), {3: 8, 4: 18})
        self.assertEqual(doo_scene(cube(), stage=3).surface, s.refined)

    def test_closed_and_valence_four(self):
        for start in (cube(), elbow()):
            mesh = start
            for _ in range(3):
                v, e, f = counts(mesh).values()
                mesh = doo_sabin(mesh)
                self.assertEqual(counts(mesh), dict(vertices=2*e, edges=4*e, faces=v+e+f))
                edges = Counter((face[i-1], a) for face in mesh.faces for i, a in enumerate(face))
                self.assertTrue(all(edges[b, a] == n == 1 for (a, b), n in edges.items()))
                degree = Counter(a for a, b in edges)
                self.assertEqual(set(degree.values()), {4})
                self.assertEqual(len(degree), len(mesh.points))
            self.assertEqual(refine(start, 3)[1], mesh)

    def test_corner_on_the_next_iteration(self):
        scene = doo_scene(cube(), level=2, stage=1, face=18, index=2)
        self.assertEqual(len(scene.guides[0]) - 1, 3)
        self.assertEqual(scene.data["Q"], scene.refined.points[scene.refined.faces[18][2]])

    def test_own_mesh(self):
        mesh = parse_mesh("0 0 0\n1,5 0 0\n0 1 0\n0 0 1", "1 3 2\n1 2 4\n2 3 4\n3 1 4")
        self.assertEqual(mesh.points[1], (1.5, 0, 0))
        self.assertEqual(counts(doo_sabin(mesh)), dict(vertices=12, edges=24, faces=14))

    def test_invalid_mesh(self):
        p, f = cube()
        for bad in [f[1:], f + [f[0]], [(0, 0, 3)] + f[1:], [(-1, 0, 3)] + f[1:],
                    [f[0][::-1]] + f[1:], [(1, 3, len(p))]]:
            with self.assertRaises(ValueError):
                doo_sabin(Mesh(p, bad))
        for points in ["", "nan 1 1", "1 1 1 1", "inf 1 1"]:
            with self.assertRaises(ValueError):
                parse_mesh(points, "1 2 3")


class OutputTests(TestCase):
    def test_examples(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "Результаты 12"
            export(folder)
            data = json.loads((folder / "metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(data["elbow"]["levels"][3]["faces"], 898)
            self.assertEqual(data["bezier"]["surface"]["vertices"], 441)
            self.assertEqual(len(list(folder.glob("*.png"))), 8)
            for path in folder.glob("*.png"):
                with Image.open(path) as image:
                    image.verify()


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

    def test_labels_are_visible(self):
        from tkinter import font
        for mode in self.app.modes:
            mode.invoke()
            self.root.update()
            label = self.app.summary.cget("text")
            face = font.Font(root=self.root, family=FONT, size=10)
            self.assertGreater(face.measure(mode.cget("text")), 0)
            self.assertGreater(face.measure(label), 0)
            self.assertTrue(self.app.russian or label.isascii())

    def test_edit_and_invalid_input(self):
        a = self.app
        self.assertGreater(a.photo.width(), 100)
        a.fields["cols"].set(5)
        a.fields["rows"].set(3)
        a.fields["u"].set("0,3")
        a.coords[2].delete(0, "end")
        a.coords[2].insert(0, 3)
        a.apply()
        self.assertEqual(a.grid[0][0][2], 3)
        self.assertEqual(len(a.scene.original.points), 15)
        self.assertEqual(a.bezier_params[0], 0.3)
        old = a.scene
        for bad in ("-1", "nan", "0.15.2", "inf", "1.01"):
            a.fields["u"].set(bad)
            a.apply()
            self.assertTrue(a.error.cget("text"))
            self.assertIs(a.scene, old)

    def test_stages(self):
        a = self.app
        a.modes[1].invoke()
        for stage in [2, 3, 1]:
            a.step(1)
            self.root.update()
            self.assertEqual(a.scene.stage, stage)
        self.assertEqual(len(a.scene.surface.points), 24)
        a.step(-1)
        self.assertEqual(a.doo_params, (1, 3, 0, 0))
        a.fields["face"].set(7)
        a.apply()
        self.assertTrue(a.error.cget("text"))
        self.assertEqual(a.doo_params, (1, 3, 0, 0))
        a.set_mesh(elbow())
        a.fields["level"].set(6)
        a.apply()
        self.assertTrue(a.error.cget("text"))
        a.fields["level"].set(3)
        a.apply(3)
        self.assertEqual(len(a.scene.refined.faces), 898)

    def test_editor(self):
        a = self.app
        a.switch(True)
        a.edit_mesh()
        top = next(w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel))
        boxes = [w for w in top.winfo_children() if isinstance(w, tk.Text)]
        button = next(w for w in top.winfo_children() if w.winfo_class() == "TButton")
        for box in boxes:
            box.delete("1.0", "end")
        button.invoke()
        self.assertTrue(top.winfo_exists())
        self.assertEqual(a.mesh, cube())
        boxes[0].insert("1.0", "0 0 0\n1 0 0\n0 1 0\n0 0 1")
        boxes[1].insert("1.0", "1 3 2\n1 2 4\n2 3 4\n3 1 4")
        button.invoke()
        self.assertFalse(top.winfo_exists())
        self.assertEqual(len(a.scene.refined.points), 12)

    def test_projection_and_save(self):
        a = self.app
        x, y = map(round, a.screen[3])
        for event in ["<ButtonPress-1>", "<ButtonRelease-1>"]:
            a.canvas.event_generate(event, x=x, y=y)
        self.assertEqual(a.index, 3)
        a.zoom(1.1)
        a.fit()
        layers = set()
        for original in [False, True]:
            for refined in [False, True]:
                a.original.set(original)
                a.refined.set(refined)
                a.schedule()
                self.root.update()
                layers.add(a.image.tobytes())
        self.assertEqual(len(layers), 4)
        with TemporaryDirectory() as temp:
            name = Path(temp) / "Моя сетка.png"
            with mock.patch("lab12.filedialog.asksaveasfilename", return_value=str(name)):
                a.save()
            with Image.open(name) as image:
                self.assertEqual(image.tobytes(), a.image.tobytes())
