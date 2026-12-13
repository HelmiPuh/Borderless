import ctypes
import threading
from ctypes import wintypes as wt

from PySide6.QtCore import QObject, Signal

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wt.WPARAM, wt.LPARAM)

VK_SHIFT, VK_CTRL, VK_ALT, VK_WIN, VK_ESC = 0x10, 0x11, 0x12, 0x5B, 0x1B
MODS = {VK_CTRL: "Ctrl", VK_ALT: "Alt", VK_SHIFT: "Shift", VK_WIN: "Win"}
NORM = {0xA0: VK_SHIFT, 0xA1: VK_SHIFT, 0xA2: VK_CTRL, 0xA3: VK_CTRL,
        0xA4: VK_ALT, 0xA5: VK_ALT, 0x5C: VK_WIN}
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x6F, 0x90}


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wt.DWORD), ("scanCode", wt.DWORD), ("flags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _U)]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wt.DWORD]
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
user32.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.SendInput.argtypes = [wt.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.MapVirtualKeyW.argtypes = [wt.UINT, wt.UINT]
user32.GetKeyNameTextW.argtypes = [wt.LONG, wt.LPWSTR, ctypes.c_int]
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = ctypes.c_void_p


def key_name(vk):
    if vk in MODS:
        return MODS[vk]
    if 0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return "F%d" % (vk - 0x6F)
    sc = user32.MapVirtualKeyW(vk, 0)
    lparam = (sc << 16) | ((1 << 24) if vk in EXTENDED else 0)
    buf = ctypes.create_unicode_buffer(64)
    if user32.GetKeyNameTextW(lparam, buf, 64):
        return buf.value
    return "0x%02X" % vk


def format_combo(vks):
    mods = [MODS[m] for m in (VK_CTRL, VK_ALT, VK_SHIFT, VK_WIN) if m in vks]
    keys = [key_name(v) for v in vks if v not in MODS]
    return "+".join(mods + keys)


def _down(vk):
    if vk == VK_WIN:
        return bool(user32.GetAsyncKeyState(0x5B) & 0x8000 or user32.GetAsyncKeyState(0x5C) & 0x8000)
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def _dummy_key():
    inputs = (INPUT * 2)()
    for i, flags in enumerate((0, 2)):
        inputs[i].type = 1
        inputs[i].u.ki = KEYBDINPUT(0xE8, 0, flags, 0, 0)
    user32.SendInput(2, inputs, ctypes.sizeof(INPUT))


class KeyHook(QObject):
    preview = Signal(list)
    captured = Signal(list)
    cancelled = Signal()
    triggered = Signal()

    def __init__(self):
        super().__init__()
        self._hotkey = set()
        self.capturing = False
        self._held, self._peak = [], []
        self._swallowed = set()
        self._tid = 0
        self._ready = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()
        self._ready.wait(2)

    def set_hotkey(self, vks):
        self._hotkey = set(vks)

    def start_capture(self):
        self._held, self._peak = [], []
        self.capturing = True

    def cancel_capture(self):
        if self.capturing:
            self.capturing = False
            self._held, self._peak = [], []
            self.cancelled.emit()

    def stop(self):
        if self._tid:
            user32.PostThreadMessageW(self._tid, 0x12, 0, 0)

    def _run(self):
        self._tid = kernel32.GetCurrentThreadId()
        self._cb = HOOKPROC(self._proc)
        hook = user32.SetWindowsHookExW(13, self._cb, kernel32.GetModuleHandleW(None), 0)
        self._ready.set()
        msg = wt.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        if hook:
            user32.UnhookWindowsHookEx(hook)

    def _proc(self, n, w, l):
        try:
            if n >= 0:
                k = ctypes.cast(l, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if not (k.flags & 0x10):
                    vk = NORM.get(k.vkCode, k.vkCode)
                    if w in (0x100, 0x104):
                        if self._on_down(vk):
                            return 1
                    elif w in (0x101, 0x105):
                        if self._on_up(vk):
                            return 1
        except Exception:
            pass
        return user32.CallNextHookEx(None, n, w, l)

    def _match(self, vk):
        hk = self._hotkey
        if not hk or vk not in hk:
            return False
        for m in MODS:
            if (m in hk) != (vk == m or _down(m)):
                return False
        return all(k == vk or k in MODS or _down(k) for k in hk)

    def _on_down(self, vk):
        if self.capturing:
            if vk not in self._held:
                self._held.append(vk)
            if len(self._held) >= len(self._peak):
                self._peak = list(self._held)
            self.preview.emit(list(self._peak))
            return True
        if vk in self._swallowed:
            return True
        if self._match(vk):
            self._swallowed.add(vk)
            if VK_WIN in self._hotkey or VK_ALT in self._hotkey:
                _dummy_key()
            self.triggered.emit()
            return True
        return False

    def _on_up(self, vk):
        if self.capturing:
            if vk in self._held:
                self._held.remove(vk)
            if not self._held:
                self.capturing = False
                peak, self._peak = self._peak, []
                if peak == [VK_ESC] or not peak:
                    self.cancelled.emit()
                else:
                    self.captured.emit(peak)
            return True
        if vk in self._swallowed:
            self._swallowed.discard(vk)
            return True
        return False
