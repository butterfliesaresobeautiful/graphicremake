# Компьютерная графика

Индивидуальный номер 28. Для ЛБ2, ЛБ4 и ЛБ6 остаток от деления на 20 равен 8. В ЛБ8 выполняется общее задание. Для ЛБ10 остаток от деления на 16 равен 12.

- [ЛБ2 — Программа для формирования изображений](lb2/README.md) · Python
- [ЛБ4 — Растеризация окружностей](lb4/README.md) · Python · [ZIP](lb4/dist/lab4-variant8.zip)
- [ЛБ6 — Геометрические преобразования](lb6/README.md) · Python · [ZIP](lb6/dist/lab6-variant8.zip)
- [ЛБ8 — Интерполяция изображений](lb8/README.md) · Python
- [ЛБ10 — Алгоритмы построения кривых и поверхностей](lb10/README.md) · Python
- [ЛБ12 — Поверхности Безье и Ду–Сабина](lb12/README.md) · Python · [ZIP](lb12/dist/lab12.zip)
- [ЛБ14 — Удаление невидимых линий и поверхностей, Z-буфер](lb14/README.md) · Python · [ZIP](lb14/dist/lab14.zip)

## Запуск на Windows и Linux

Если работа скачана в ZIP, сначала распакуйте архив. Откройте терминал в папке выбранной работы рядом с `requirements.txt`. В примерах запускается ЛБ2. Для другой работы подставьте имя её файла.

| Работа | Файл запуска |
|---|---|
| ЛБ2 | `lab2.py` |
| ЛБ4 | `lab4.py` |
| ЛБ6 | `lab6.py` |
| ЛБ8 | `lab8.py` |
| ЛБ10 | `lab10.py` |
| ЛБ12 | `lab12.py` |
| ЛБ14 | `lab14.py` |

Храните файлы каждой работы вместе. Для окна нужен графический сеанс. При первой установке зависимостей понадобится доступ к PyPI.

### Windows (PowerShell или cmd)

Установите Python 3.13 x64 с [python.org](https://www.python.org/downloads/windows/) с компонентами Tcl/Tk и pip. Если команда `py` недоступна, в первой строке замените `py -3.13` на `python` при условии, что это нужная версия Python.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe lab2.py
```

### Linux

Используйте Python 3.10 или новее, Tk и модуль venv. В Ubuntu и Debian эти пакеты доступны через `sudo apt install python3 python3-tk python3-venv`.

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python lab2.py
```

При повторном запуске достаточно последней команды. При переносе между системами создайте окружение заново. Для проверки программы в последней строке замените `lab2.py` на `-m unittest -v`. Для пакетного запуска добавьте после имени программы `--out output`. В ЛБ8 флаг `--suite` дополнительно запускает все восемь опытов.

## Проверка запуска

[Windows и Ubuntu 24.04 в GitHub Actions](https://github.com/butterfliesaresobeautiful/graphic/actions/workflows/desktop.yml) · [Сценарий проверки](https://github.com/butterfliesaresobeautiful/graphic/blob/main/.github/check_platform.py)

На каждой системе сценарий создаёт отдельное окружение Python 3.13 для каждой работы, устанавливает зависимости из её `requirements.txt` и запускает тесты. Затем открывает окно, проверяет отображение изображения и выполняет пакетный запуск с выводом PNG и JSON в каталог с кириллицей и пробелами в имени.
