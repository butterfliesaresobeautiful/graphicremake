"""Проверка запуска каждой работы в чистом окружении из отдельной папки."""
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
import venv

ROOT = Path(__file__).resolve().parents[1]


def check_window(script):
    """Войти в обычный mainloop программы и закрыть окно после отрисовки."""
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script)]
    mainloop = tk.Tk.mainloop
    errors = []
    visible = []

    def start(root):
        def check():
            try:
                assert root.winfo_viewable(), "Окно не отображается"
                images = root.tk.call("image", "names")
                assert any(root.tk.call("image", "type", im) == "photo"
                           and root.tk.call("image", "width", im) > 50 for im in images)
                print(root.title(), root.winfo_geometry(), root.tk.call("info", "patchlevel"))
                visible.append(True)
            finally:
                root.destroy()

        root.report_callback_exception = lambda kind, exc, tb: errors.append(exc)
        root.after(600, check)
        mainloop(root)

    tk.Tk.mainloop = start
    runpy.run_path(str(script), run_name="__main__")
    if errors:
        raise errors[0]
    assert visible, "Не запущен цикл обработки событий Tk"


def check_suite(root):
    print(platform.platform(), sys.version, flush=True)
    for n, count in [(2, 5), (4, 7), (6, 3), (8, 24), (10, 3)]:
        print(f"ЛБ{n}", flush=True)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / f"Работа № {n}"
            src = next(root.glob(f"lab{n}-*"), root/f"lb{n}")
            if n == 8 and (root/"lab8").is_dir():
                src = root/"lab8"
            shutil.copytree(src, folder, ignore=shutil.ignore_patterns(
                ".venv", "output", "dist", "__pycache__"))
            env = folder/".venv"
            venv.create(env, with_pip=False)
            py = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            subprocess.run([sys.executable, "-m", "pip", "--python", py, "install",
                            "--only-binary=:all:", "-r", "requirements.txt"],
                           cwd=folder, check=True, timeout=180)
            script = folder/f"lab{n}.py"
            subprocess.run([py, "-m", "unittest", "-v"], cwd=folder, check=True, timeout=120)
            subprocess.run([py, __file__, "--gui", script], cwd=tmp, check=True, timeout=60)
            out = Path(tmp)/"Результаты 28"
            args = [py, script, "--out", out]
            if n == 8:
                args.append("--suite")
            subprocess.run(args, cwd=tmp, check=True, timeout=120)
            files = list(out.rglob("*.png"))
            assert len(files) == count and all(p.stat().st_size > 0 for p in files)
            assert len(list(out.rglob("metrics.json"))) == (8 if n == 8 else 1)
            print(f"ЛБ{n} — получено {count} PNG", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--gui"]:
        check_window(Path(sys.argv[2]))
    else:
        check_suite(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT)
