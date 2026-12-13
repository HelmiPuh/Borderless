import json
import os
import subprocess
import sys

from PySide6.QtCore import QFileInfo, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QFontMetrics, QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QComboBox, QFileIconProvider, QFrame, QHBoxLayout,
                               QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton, QStyle,
                               QStyledItemDelegate, QSystemTrayIcon, QVBoxLayout, QWidget)

import winapi
from hotkeys import KeyHook, format_combo

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
ICON = os.path.join(BASE, "icon.png")
CONFIG = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Borderless", "config.json")

TR = {
    "en": {"windows": "WINDOWS", "refresh": "Refresh", "borderless": "Borderless", "restore": "Restore frame",
           "tag": "BORDERLESS", "hotkey": "HOTKEY", "none": "Not set", "reset": "Reset",
           "language": "LANGUAGE", "open": "Open", "exit": "Exit"},
    "ru": {"windows": "ОКНА", "refresh": "Обновить", "borderless": "Без рамки", "restore": "Вернуть рамку",
           "tag": "БЕЗ РАМКИ", "hotkey": "СОЧЕТАНИЕ КЛАВИШ", "none": "Не задано", "reset": "Сбросить",
           "language": "ЯЗЫК", "open": "Открыть", "exit": "Выход"},
}
LANGS = [("en", "English"), ("ru", "Русский")]

R_HWND, R_TITLE, R_EXE = Qt.UserRole, Qt.UserRole + 1, Qt.UserRole + 2

QSS = """
QWidget { background: #1b2838; color: #c6d4df; font-family: "Segoe UI", "Motiva Sans", Arial; font-size: 13px; }
QLabel { background: transparent; }
#header, #footer { background: #171d25; }
#title { font-size: 15px; font-weight: 600; letter-spacing: 3px; color: #ffffff; }
#section { color: #8f98a0; font-size: 11px; letter-spacing: 1px; padding: 14px 16px 6px 16px; }
QListWidget { background: #16202d; border: none; outline: none; }
QListWidget::item { border: none; }
QPushButton { border: none; border-radius: 2px; padding: 7px 16px; }
#ghost { background: rgba(103, 193, 245, 0.2); color: #67c1f5; }
#ghost:hover { background: #66c0f4; color: #ffffff; }
#primary { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #06bfff, stop:1 #2d73ff);
           color: #ffffff; font-weight: 600; padding: 8px 24px; }
#primary:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #4dd0ff, stop:1 #5b93ff); }
#primary:disabled { background: #2a3b4d; color: #5c6b7a; }
#hotkey { background: #101822; border: 1px solid #2a475e; color: #c6d4df; padding: 7px 14px;
          text-align: left; }
#hotkey:hover { border-color: #3d6c8d; }
#hotkey[capturing="true"] { border-color: #66c0f4; color: #66c0f4; }
#side { background: #171d25; }
#field { color: #8f98a0; font-size: 11px; letter-spacing: 1px; }
#ghost:disabled { background: rgba(103, 193, 245, 0.07); color: #4d6577; }
QComboBox { background: #101822; border: 1px solid #2a475e; color: #c6d4df; padding: 7px 14px; border-radius: 2px; }
QComboBox:hover { border-color: #3d6c8d; }
QComboBox QAbstractItemView { background: #101822; border: 1px solid #2a475e; color: #c6d4df; outline: none;
                              selection-background-color: #2a475e; selection-color: #ffffff; }
QScrollBar:vertical { background: #16202d; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #3d4450; min-height: 30px; border-radius: 2px; }
QScrollBar::handle:vertical:hover { background: #4b5563; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QMenu { background: #171d25; border: 1px solid #2a475e; padding: 4px; }
QMenu::item { padding: 6px 24px; background: transparent; }
QMenu::item:selected { background: #2a475e; }
"""


def detach():
    if getattr(sys, "frozen", False):
        return
    exe = sys.executable
    if os.path.basename(exe).lower() == "python.exe":
        pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pw):
            subprocess.Popen([pw, os.path.abspath(__file__)] + sys.argv[1:],
                             creationflags=0x00000008 | 0x00000200, close_fds=True)
            sys.exit(0)


def load_config():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(data):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(data, f)


class Delegate(QStyledItemDelegate):
    def __init__(self, bm, tag, parent=None):
        super().__init__(parent)
        self.bm = bm
        self.tag = tag

    def sizeHint(self, option, index):
        return QSize(0, 54)

    def paint(self, p, opt, idx):
        p.save()
        r = opt.rect
        if opt.state & QStyle.State_Selected:
            p.fillRect(r, QColor("#2a475e"))
        elif opt.state & QStyle.State_MouseOver:
            p.fillRect(r, QColor("#1f3447"))
        icon = idx.data(Qt.DecorationRole)
        if icon:
            icon.paint(p, r.left() + 16, r.top() + 11, 32, 32)
        active = self.bm.is_active(idx.data(R_HWND))
        right = r.right() - 16
        if active:
            f = p.font()
            f.setPointSizeF(8)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#66c0f4"))
            label = self.tag()
            w = QFontMetrics(f).horizontalAdvance(label)
            p.drawText(right - w, r.top(), w, r.height(), Qt.AlignVCenter | Qt.AlignRight, label)
            right -= w + 16
        x = r.left() + 62
        width = max(10, right - x)
        f = p.font()
        f.setBold(False)
        f.setPointSizeF(10)
        p.setFont(f)
        p.setPen(QColor("#ffffff") if opt.state & QStyle.State_Selected else QColor("#c6d4df"))
        title = QFontMetrics(f).elidedText(idx.data(R_TITLE), Qt.ElideRight, width)
        p.drawText(x, r.top() + 9, width, 20, Qt.AlignVCenter | Qt.AlignLeft, title)
        f.setPointSizeF(8.5)
        p.setFont(f)
        p.setPen(QColor("#8f98a0"))
        p.drawText(x, r.top() + 29, width, 18, Qt.AlignVCenter | Qt.AlignLeft, idx.data(R_EXE))
        p.restore()


class MainWindow(QWidget):
    def __init__(self, hook, bm, config):
        super().__init__()
        self.hook, self.bm, self.config = hook, bm, config
        self.lang = config.get("lang", "en") if config.get("lang") in TR else "en"
        self.hotkey = list(config.get("hotkey", []))
        self.hook.set_hotkey(self.hotkey)
        self._sig = None
        self._icons = {}
        self._provider = QFileIconProvider()
        self.on_lang = None

        self.setWindowTitle("Borderless")
        self.setWindowIcon(QIcon(ICON))
        self.resize(820, 600)
        self.setMinimumSize(660, 420)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame(objectName="header")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 10, 16, 10)
        logo = QLabel()
        logo.setPixmap(QPixmap(ICON).scaled(30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        hl.addWidget(logo)
        hl.addSpacing(6)
        hl.addWidget(QLabel("BORDERLESS", objectName="title"))
        hl.addStretch()
        self.refresh_btn = QPushButton(objectName="ghost")
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        self.refresh_btn.clicked.connect(lambda: self.refresh(True))
        hl.addWidget(self.refresh_btn)
        root.addWidget(header)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        root.addLayout(body, 1)

        # левая часть: список окон
        left = QVBoxLayout()
        left.setSpacing(0)
        self.windows_lbl = QLabel(objectName="section")
        left.addWidget(self.windows_lbl)
        self.list = QListWidget()
        self.list.setItemDelegate(Delegate(bm, lambda: TR[self.lang]["tag"], self.list))
        self.list.setMouseTracking(True)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.currentItemChanged.connect(self.update_apply)
        self.list.itemDoubleClicked.connect(lambda _: self.apply())
        left.addWidget(self.list, 1)
        bar = QFrame(objectName="footer")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(16, 12, 16, 12)
        self.apply_btn = QPushButton(objectName="primary")
        self.apply_btn.setCursor(Qt.PointingHandCursor)
        self.apply_btn.clicked.connect(self.apply)
        bl.addStretch()
        bl.addWidget(self.apply_btn)
        left.addWidget(bar)
        body.addLayout(left, 1)

        # правая часть: настройки
        side = QFrame(objectName="side")
        side.setFixedWidth(300)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(20, 18, 20, 20)
        sl.setSpacing(8)
        self.hotkey_lbl = QLabel(objectName="field")
        sl.addWidget(self.hotkey_lbl)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.hk_btn = QPushButton(objectName="hotkey")
        self.hk_btn.setCursor(Qt.PointingHandCursor)
        self.hk_btn.clicked.connect(self.begin_capture)
        row.addWidget(self.hk_btn, 1)
        self.hk_clear = QPushButton(objectName="ghost")
        self.hk_clear.setCursor(Qt.PointingHandCursor)
        self.hk_clear.clicked.connect(self.clear_hotkey)
        row.addWidget(self.hk_clear)
        sl.addLayout(row)
        sl.addSpacing(14)
        self.lang_lbl = QLabel(objectName="field")
        sl.addWidget(self.lang_lbl)
        self.lang_box = QComboBox()
        self.lang_box.setCursor(Qt.PointingHandCursor)
        for code, name in LANGS:
            self.lang_box.addItem(name, code)
        self.lang_box.setCurrentIndex([c for c, _ in LANGS].index(self.lang))
        self.lang_box.currentIndexChanged.connect(self.change_lang)
        sl.addWidget(self.lang_box)
        sl.addStretch()
        body.addWidget(side)

        self.cap_timer = QTimer(self, singleShot=True, interval=8000)
        self.cap_timer.timeout.connect(self.hook.cancel_capture)
        hook.preview.connect(self.on_preview)
        hook.captured.connect(self.on_captured)
        hook.cancelled.connect(self.show_hotkey)
        hook.triggered.connect(self.on_hotkey)

        self.timer = QTimer(self, interval=2000)
        self.timer.timeout.connect(lambda: self.refresh(False))
        self.timer.start()
        self.retranslate()
        self.refresh(True)

    def t(self, key):
        return TR[self.lang][key]

    def retranslate(self):
        self.refresh_btn.setText(self.t("refresh"))
        self.windows_lbl.setText(self.t("windows"))
        self.hotkey_lbl.setText(self.t("hotkey"))
        self.lang_lbl.setText(self.t("language"))
        self.hk_clear.setText(self.t("reset"))
        self.show_hotkey()
        self.update_apply()
        self.list.viewport().update()
        if self.on_lang:
            self.on_lang()

    def change_lang(self, i):
        self.lang = self.lang_box.itemData(i)
        self.config["lang"] = self.lang
        save_config(self.config)
        self.retranslate()

    # окна
    def icon_for(self, path):
        if path not in self._icons:
            self._icons[path] = self._provider.icon(QFileInfo(path)) if path else QIcon()
        return self._icons[path]

    def refresh(self, force):
        if not force and not self.isVisible():
            return
        self.bm.prune()
        wins = winapi.list_windows(os.getpid())
        wins.sort(key=lambda w: (w["exe"].lower(), w["title"].lower()))
        sig = tuple((w["hwnd"], w["title"]) for w in wins)
        if sig == self._sig and not force:
            return
        self._sig = sig
        cur = self.list.currentItem()
        cur_h = cur.data(R_HWND) if cur else None
        self.list.blockSignals(True)
        self.list.clear()
        for w in wins:
            it = QListWidgetItem()
            it.setData(R_HWND, w["hwnd"])
            it.setData(R_TITLE, w["title"])
            it.setData(R_EXE, w["exe"])
            it.setData(Qt.DecorationRole, self.icon_for(w["path"]))
            self.list.addItem(it)
            if w["hwnd"] == cur_h:
                self.list.setCurrentItem(it)
        self.list.blockSignals(False)
        self.list.viewport().update()
        self.update_apply()

    def update_apply(self, *_):
        it = self.list.currentItem()
        self.apply_btn.setEnabled(it is not None)
        active = it is not None and self.bm.is_active(it.data(R_HWND))
        self.apply_btn.setText(self.t("restore") if active else self.t("borderless"))

    def apply(self):
        it = self.list.currentItem()
        if it:
            self.bm.toggle(it.data(R_HWND))
            self.list.viewport().update()
            self.update_apply()

    # сочетание клавиш
    def set_capturing(self, on):
        self.hk_btn.setProperty("capturing", on)
        self.hk_btn.style().unpolish(self.hk_btn)
        self.hk_btn.style().polish(self.hk_btn)

    def show_hotkey(self):
        self.cap_timer.stop()
        self.set_capturing(False)
        self.hk_btn.setText(format_combo(self.hotkey) if self.hotkey else self.t("none"))
        self.hk_clear.setEnabled(bool(self.hotkey))

    def begin_capture(self):
        self.hook.start_capture()
        self.set_capturing(True)
        self.hk_btn.setText("…")
        self.cap_timer.start()

    def on_preview(self, vks):
        self.hk_btn.setText(format_combo(vks))
        self.cap_timer.start()

    def on_captured(self, vks):
        self.set_hotkey(list(vks))

    def clear_hotkey(self):
        self.set_hotkey([])

    def set_hotkey(self, vks):
        self.hotkey = vks
        self.hook.set_hotkey(vks)
        self.config["hotkey"] = vks
        save_config(self.config)
        self.show_hotkey()

    def on_hotkey(self):
        h = winapi.foreground()
        if not h or winapi.pid_of(h) == os.getpid():
            return
        self.bm.toggle(h)
        self.refresh(True)

    # окно
    def showEvent(self, e):
        winapi.dark_titlebar(int(self.winId()))
        self.refresh(True)
        super().showEvent(e)

    def closeEvent(self, e):
        e.ignore()
        self.hook.cancel_capture()
        self.hide()


def qt_plugins():
    if getattr(sys, "frozen", False):
        base = os.path.join(sys._MEIPASS, "PySide6", "plugins")
        os.environ["QT_PLUGIN_PATH"] = base
        os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = os.path.join(base, "platforms")


def main():
    detach()
    qt_plugins()
    if not winapi.single_instance():
        return
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(QSS)

    hook, bm = KeyHook(), winapi.Borderless()
    win = MainWindow(hook, bm, load_config())

    tray = QSystemTrayIcon(QIcon(ICON), app)
    tray.setToolTip("Borderless")
    menu = QMenu()
    open_act = QAction(menu)
    quit_act = QAction(menu)

    def tray_texts():
        open_act.setText(win.t("open"))
        quit_act.setText(win.t("exit"))

    win.on_lang = tray_texts
    tray_texts()
    open_act.triggered.connect(lambda: (win.show(), win.raise_(), win.activateWindow()))
    quit_act.triggered.connect(lambda: (hook.stop(), tray.hide(), app.quit()))
    menu.addAction(open_act)
    menu.addSeparator()
    menu.addAction(quit_act)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda r: open_act.trigger() if r == QSystemTrayIcon.Trigger else None)
    tray.show()

    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
