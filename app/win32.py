import ctypes
import ctypes.wintypes as wt
import time

import numpy as np

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
ULONG_PTR = ctypes.c_size_t

# Explicit 64-bit Win32 signatures so handles/pointers are never truncated to 32-bit int
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetAncestor.restype = wt.HWND
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.IsWindow.argtypes = [wt.HWND]
user32.IsIconic.argtypes = [wt.HWND]
user32.GetWindowDC.argtypes = [wt.HWND]
user32.GetWindowDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
user32.PrintWindow.restype = wt.BOOL
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.PostMessageW.restype = wt.BOOL
gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.GetDIBits.argtypes = [
    wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT,
]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
        ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
        ("time", wt.DWORD), ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("ii", _INPUT_UNION)]


class InputController:
    """Sends foreground (SendInput) or background (PostMessage) mouse/key inputs."""

    @staticmethod
    def _mouse_click(down_flag, up_flag, wm_down, wm_up, mk_flag, hold_sec, hwnd=None):
        if hwnd:
            rc = wt.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(rc))
            cx, cy = (rc.right - rc.left) // 2, (rc.bottom - rc.top) // 2
            lparam = ((cy & 0xFFFF) << 16) | (cx & 0xFFFF)
            user32.PostMessageW(hwnd, wm_down, mk_flag, lparam)
            time.sleep(hold_sec)
            user32.PostMessageW(hwnd, wm_up, 0, lparam)
            return
        down = INPUT(type=0, ii=_INPUT_UNION(mi=MOUSEINPUT(dwFlags=down_flag)))
        up = INPUT(type=0, ii=_INPUT_UNION(mi=MOUSEINPUT(dwFlags=up_flag)))
        user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
        time.sleep(hold_sec)
        user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))

    @classmethod
    def left_click(cls, hold_sec=0.05, hwnd=None):
        cls._mouse_click(0x0002, 0x0004, 0x0201, 0x0202, 0x0001, hold_sec, hwnd)

    @classmethod
    def right_click(cls, hwnd=None):
        cls._mouse_click(0x0008, 0x0010, 0x0204, 0x0205, 0x0002, 0.05 if hwnd else 0.015, hwnd)

    @staticmethod
    def press_key(vk, hold_sec=0.10, hwnd=None):
        scan = user32.MapVirtualKeyW(vk, 0)
        if hwnd:
            lparam_down = 1 | (scan << 16)
            lparam_up = 1 | (scan << 16) | (1 << 30) | (1 << 31)
            user32.PostMessageW(hwnd, 0x0100, vk, lparam_down)  # WM_KEYDOWN
            time.sleep(hold_sec)
            user32.PostMessageW(hwnd, 0x0101, vk, lparam_up)    # WM_KEYUP
            return
        down = INPUT(type=1, ii=_INPUT_UNION(ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=0)))
        up = INPUT(type=1, ii=_INPUT_UNION(ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=0x0002)))
        user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
        time.sleep(hold_sec)
        user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


class WindowHelper:
    """Win32 window inspection, DPI-safe cursor lookup, and background PrintWindow capture."""

    @staticmethod
    def cursor_pos():
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y

    @staticmethod
    def is_valid(hwnd):
        return bool(hwnd and user32.IsWindow(hwnd))

    @staticmethod
    def is_minimized(hwnd):
        return bool(hwnd and user32.IsIconic(hwnd))

    @staticmethod
    def window_at_cursor(ignore_hwnd=0):
        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        hwnd = user32.WindowFromPoint(pt)
        if not hwnd:
            return None, ""
        root = user32.GetAncestor(hwnd, 2) or hwnd  # GA_ROOT = 2
        if root == ignore_hwnd:
            return None, ""
        length = user32.GetWindowTextLengthW(root)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(root, buf, length + 1)
        return int(root), buf.value.strip() or f"HWND {root}"

    @staticmethod
    def window_rect(hwnd):
        rc = wt.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
            return None
        return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top

    @classmethod
    def to_window_region(cls, hwnd, screen_region):
        wr = cls.window_rect(hwnd)
        if not wr or not screen_region:
            return None
        wx, wy, ww, wh = wr
        rx = screen_region["left"] - wx
        ry = screen_region["top"] - wy
        if rx >= ww or ry >= wh or rx + screen_region["width"] <= 0 or ry + screen_region["height"] <= 0:
            return None
        return {
            "left": max(0, rx), "top": max(0, ry),
            "width": screen_region["width"], "height": screen_region["height"],
        }

    @classmethod
    def capture_region(cls, hwnd, region, is_relative=True):
        """Capture a window even when covered by other windows via PrintWindow (must not be minimized)."""
        wr = cls.window_rect(hwnd)
        if not wr:
            return None
        wx, wy, ww, wh = wr
        if ww <= 0 or wh <= 0:
            return None

        wdc = user32.GetWindowDC(hwnd)
        if not wdc:
            return None
        mem_dc = hbmp = old = None
        try:
            mem_dc = gdi32.CreateCompatibleDC(wdc)
            hbmp = gdi32.CreateCompatibleBitmap(wdc, ww, wh)
            old = gdi32.SelectObject(mem_dc, hbmp)
            # PW_RENDERFULLCONTENT (2) captures OpenGL/DirectX/DWM windows
            ok = user32.PrintWindow(hwnd, mem_dc, 2) or user32.PrintWindow(hwnd, mem_dc, 0)
            if not ok:
                return None
            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = ww
            bmi.biHeight = -wh  # top-down DIB
            bmi.biPlanes = 1
            bmi.biBitCount = 32
            buf = np.empty((wh, ww, 4), dtype=np.uint8)
            if not gdi32.GetDIBits(mem_dc, hbmp, 0, wh, buf.ctypes.data, ctypes.byref(bmi), 0):
                return None
            rx = region["left"] if is_relative else (region["left"] - wx)
            ry = region["top"] if is_relative else (region["top"] - wy)
            x1, y1 = max(0, rx), max(0, ry)
            x2, y2 = min(ww, x1 + region["width"]), min(wh, y1 + region["height"])
            if x2 <= x1 or y2 <= y1:
                return None
            return np.ascontiguousarray(buf[y1:y2, x1:x2, :3])
        finally:
            if mem_dc and old:
                gdi32.SelectObject(mem_dc, old)
            if hbmp:
                gdi32.DeleteObject(hbmp)
            if mem_dc:
                gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(hwnd, wdc)

    @staticmethod
    def apply_dark_titlebar(hwnd):
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(int(hwnd), 20, ctypes.byref(ctypes.c_int(1)), 4)
        except Exception:
            pass

    @staticmethod
    def set_app_user_model_id(app_id):
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:
            pass


class KeyWatcher:
    """Edge-triggered global hotkey state watcher."""

    def __init__(self):
        self._down = {}

    def pressed(self, vk):
        now = bool(user32.GetAsyncKeyState(vk) & 0x8000)
        edge = now and not self._down.get(vk, False)
        self._down[vk] = now
        return edge
