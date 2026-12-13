import ctypes
import os
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CAPTION, WS_THICKFRAME = 0x00C00000, 0x00040000
WS_EX_DLGMODALFRAME, WS_EX_WINDOWEDGE = 0x1, 0x100
WS_EX_CLIENTEDGE, WS_EX_STATICEDGE, WS_EX_TOOLWINDOW = 0x200, 0x20000, 0x80
EDGES = WS_EX_DLGMODALFRAME | WS_EX_WINDOWEDGE | WS_EX_CLIENTEDGE | WS_EX_STATICEDGE
SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED = 0x4, 0x10, 0x20
SWP_SHOWWINDOW, SWP_NOOWNERZORDER = 0x40, 0x200
SW_MAXIMIZE, SW_RESTORE = 3, 9
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}


class RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG), ("right", wt.LONG), ("bottom", wt.LONG)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", RECT), ("rcWork", RECT), ("dwFlags", wt.DWORD)]


WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

_get = getattr(user32, "GetWindowLongPtrW", None) or user32.GetWindowLongW
_set = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
_get.argtypes, _get.restype = [wt.HWND, ctypes.c_int], ctypes.c_ssize_t
_set.argtypes, _set.restype = [wt.HWND, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t

user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindow.argtypes = [wt.HWND]
user32.IsZoomed.argtypes = [wt.HWND]
user32.GetWindow.argtypes, user32.GetWindow.restype = [wt.HWND, wt.UINT], wt.HWND
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(RECT)]
user32.GetForegroundWindow.restype = wt.HWND
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
user32.MonitorFromWindow.argtypes, user32.MonitorFromWindow.restype = [wt.HWND, wt.DWORD], wt.HANDLE
user32.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.POINTER(MONITORINFO)]
kernel32.OpenProcess.argtypes, kernel32.OpenProcess.restype = [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CreateMutexW.argtypes, kernel32.CreateMutexW.restype = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR], wt.HANDLE
dwmapi.DwmSetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]
dwmapi.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ctypes.c_void_p, wt.DWORD]


def single_instance():
    kernel32.CreateMutexW(None, False, "Local\\BorderlessTrayApp")
    return ctypes.get_last_error() != 183


def dark_titlebar(hwnd):
    val = ctypes.c_int(1)
    dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val), 4)


def _class(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def pid_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def exe_path(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(h)


def is_shell(hwnd):
    return _class(hwnd) in SHELL_CLASSES


def is_window(hwnd):
    return bool(user32.IsWindow(hwnd))


def foreground():
    return user32.GetForegroundWindow()


def list_windows(own_pid):
    out = []

    @WNDENUMPROC
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):
            return True
        if _get(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
            return True
        cloaked = wt.DWORD(0)
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if not n:
            return True
        pid = pid_of(hwnd)
        if pid == own_pid or _class(hwnd) in SHELL_CLASSES:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        path = exe_path(pid)
        out.append({"hwnd": hwnd, "title": buf.value, "path": path,
                    "exe": os.path.basename(path) if path else ""})
        return True

    user32.EnumWindows(cb, 0)
    return out


class Borderless:
    def __init__(self):
        self.saved = {}

    def is_active(self, hwnd):
        return hwnd in self.saved

    def prune(self):
        for h in [h for h in self.saved if not is_window(h)]:
            del self.saved[h]

    def toggle(self, hwnd):
        if hwnd in self.saved:
            return self.restore(hwnd)
        return self.apply(hwnd)

    def apply(self, hwnd):
        if not is_window(hwnd) or is_shell(hwnd):
            return False
        style, ex = _get(hwnd, GWL_STYLE), _get(hwnd, GWL_EXSTYLE)
        zoomed = bool(user32.IsZoomed(hwnd))
        if zoomed:
            user32.ShowWindow(hwnd, SW_RESTORE)
        r = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        _set(hwnd, GWL_STYLE, style & ~(WS_CAPTION | WS_THICKFRAME))
        _set(hwnd, GWL_EXSTYLE, ex & ~EDGES)
        if _get(hwnd, GWL_STYLE) == style:
            if zoomed:
                user32.ShowWindow(hwnd, SW_MAXIMIZE)
            return False
        self.saved[hwnd] = (style, ex, r.left, r.top, r.right - r.left, r.bottom - r.top, zoomed)
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, 2), ctypes.byref(mi))
        m = mi.rcMonitor
        user32.SetWindowPos(hwnd, None, m.left, m.top, m.right - m.left, m.bottom - m.top,
                            SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOOWNERZORDER)
        return True

    def restore(self, hwnd):
        state = self.saved.pop(hwnd, None)
        if not state or not is_window(hwnd):
            return False
        style, ex, x, y, w, h, zoomed = state
        _set(hwnd, GWL_STYLE, style)
        _set(hwnd, GWL_EXSTYLE, ex)
        user32.SetWindowPos(hwnd, None, x, y, w, h, SWP_FRAMECHANGED | SWP_NOZORDER | SWP_NOACTIVATE)
        if zoomed:
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
        return True
