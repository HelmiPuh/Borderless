<div align="center">

<img src="icon.png" width="96" alt="Borderless">

# Borderless

Turn any windowed program into a borderless window — from a list or with a global hotkey.

![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-171d25?style=flat-square&logo=windows&logoColor=66c0f4)
![Python](https://img.shields.io/badge/python-3.9%2B-171d25?style=flat-square&logo=python&logoColor=66c0f4)
![Qt](https://img.shields.io/badge/PySide6-Qt%206-171d25?style=flat-square&logo=qt&logoColor=66c0f4)

[**⬇ Download (.zip)**](../../archive/refs/heads/main.zip)

</div>

<br>

## Features

- List of open windows with icon, title and process name
- One global hotkey that works on the active window, no need to pick it in the list
- Any key combination, including `Win` combinations (`Win+Q`, `Ctrl+Win+B`, …)
- Repeat the action to restore the original frame, size and position
- Closing the window keeps the program in the tray
- English and Russian interface
- Steam-like dark theme

## Run

Requires Windows 10/11 and Python 3.9+.

```
pip install -r requirements.txt
pythonw main.py
```

`pythonw` starts the program without a console window.

## Usage

**From the list.** Select a window, press **Borderless**. Press again to restore.

**With a hotkey.** Click the hotkey field, hold the keys, release. Close the window — the program stays in the tray. Bring the target window to the foreground and press the combination.

The settings are stored in `%APPDATA%\Borderless\config.json`. To exit, use the tray icon menu.

## Build an exe

```
build.bat
```

The result is `dist\Borderless.exe`.

## Notes

- For windows of programs running as administrator, run Borderless as administrator too. Windows blocks changes to elevated windows and keyboard interception over them otherwise.
- `Win+L` and `Ctrl+Alt+Del` are handled by the system and cannot be intercepted.
- The hotkey is bound to the active window, not to a process, so it keeps working after a program restart.

## Files

| File | Purpose |
| --- | --- |
| `main.py` | Interface, tray, settings |
| `winapi.py` | Window list, borderless / restore |
| `hotkeys.py` | Low-level keyboard hook, key capture |
| `build.bat` | Build to exe |

<br>

<details>
<summary><b>Русский</b></summary>

<br>

### Возможности

- Список открытых окон с иконкой, названием и именем процесса
- Одно глобальное сочетание клавиш, которое работает на активном окне — выбирать окно в списке не нужно
- Любые сочетания, включая комбинации с `Win` (`Win+Q`, `Ctrl+Win+B`, …)
- Повторное действие возвращает рамку, размер и положение окна
- При закрытии окна программа остаётся в трее
- Интерфейс на английском и русском
- Тёмная тема в стиле Steam

### Запуск

Нужны Windows 10/11 и Python 3.9+.

```
pip install -r requirements.txt
pythonw main.py
```

`pythonw` запускает программу без окна консоли.

### Использование

**Из списка.** Выбрать окно, нажать **Без рамки**. Повторное нажатие возвращает рамку.

**По сочетанию.** Нажать на поле сочетания, зажать клавиши, отпустить. Закрыть окно — программа остаётся в трее. Вывести нужное окно на передний план и нажать сочетание.

Настройки хранятся в `%APPDATA%\Borderless\config.json`. Выход — через меню значка в трее.

### Сборка exe

```
build.bat
```

Результат: `dist\Borderless.exe`.

### Примечания

- Для окон программ, запущенных от администратора, Borderless тоже нужно запускать от администратора. Иначе Windows блокирует изменение таких окон и перехват клавиш над ними.
- `Win+L` и `Ctrl+Alt+Del` обрабатывает система, перехватить их нельзя.
- Сочетание привязано к активному окну, а не к процессу, поэтому работает и после перезапуска программы.

</details>
