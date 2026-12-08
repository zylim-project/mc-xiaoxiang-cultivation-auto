import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime

import mss
import numpy as np
from rapidocr_onnxruntime import RapidOCR

APP_DIR = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
RESOURCE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
CONFIG_DIR = os.path.join(os.environ.get("APPDATA") or APP_DIR, "CultivationAuto")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
LEGACY_CONFIG_FILE = os.path.join(APP_DIR, "config.json")
LEGACY_REGION_FILE = os.path.join(APP_DIR, "region.json")
ICON_FILE = os.path.join(RESOURCE_DIR, "app.ico")

PROGRESS_RE = re.compile(r"(\d+)\s*/\s*(\d+)")
HOTKEY_MAP = {f"F{i}": 0x6F + i for i in range(1, 13)}
ACTION_KEY_MAP = {
    **{c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"},
    "Space": 0x20,
    "Enter": 0x0D,
    "Tab": 0x09,
}

def _default_lang():
    try:
        return "zh" if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0xFF) == 0x04 else "en"
    except Exception:
        return "zh"


STRINGS = {
    "zh": {
        "window_title": "修为自动化 · Cultivation Auto",
        "title": "修为自动化",
        "subtitle": "修为条自动识别工具",
        "pin": "窗口置顶",
        "lang_btn": "EN",
        "status_loading": "加载中",
        "status_paused": "已暂停",
        "status_running": "运行中",
        "waiting_bar": "等待识别修为条...",
        "stat_success": "突破成功",
        "stat_fail": "突破失败",
        "stat_region": "识别区域",
        "not_set": "未设置",
        "btn_start": "开始 ({hk})",
        "btn_pause": "暂停 ({hk})",
        "btn_region": "框选区域 ({hk})",
        "section_settings": "参数设置",
        "lbl_action_key": "满修为按键",
        "lbl_click_delay": "右键延迟",
        "lbl_post_k_delay": "等待突破时间",
        "lbl_key_hold": "按键按住时长",
        "hk_toggle": "开始 / 暂停",
        "hk_region": "框选区域",
        "hk_quit": "退出程序",
        "section_log": "运行日志",
        "btn_clear": "清空",
        "btn_reset": "重置设置",
        "btn_delete": "彻底删除",
        "btn_pick_win": "🎯 拖到目标窗口",
        "btn_pick_dragging": "松开以绑定窗口...",
        "mode_fg": "前台模式（全局）",
        "mode_bg": "后台：{title}",
        "tip_unbind": "切回前台模式",
        "overlay_hint": "拖动鼠标框选修为条区域   •   按 ESC 或右键取消",
        "log_loading": "正在加载 OCR 模型...",
        "log_ready": "OCR 已就绪。",
        "log_need_region_hint": "请点击「框选区域」（或按快捷键）拖动选中修为条。",
        "log_need_region": "请先框选修为条区域。",
        "log_started": "已开始运行。",
        "log_paused": "已暂停。",
        "log_region_saved": "区域已保存：({left}, {top}) {width}×{height}",
        "log_test_ok": "测试识别成功：{cur}/{mx}",
        "log_test_fail": "测试识别失败 — 请重新紧贴修为条框选。",
        "log_miss": "[未识别] 内容：{raw!r}",
        "log_success": "突破成功！上限提升：{old} -> {new}",
        "log_fail": "突破失败（重置为 {cur}/{mx}）",
        "log_progress": "当前修为：{cur}/{mx}",
        "log_max": "修为已满 ({cur}/{mx}) -> 按下 {key}",
        "log_reset": "已重置为默认设置。",
        "log_bg_bound": "已绑定后台窗口：{title}（游戏不能最小化，MC请按 F3+P 关闭失焦暂停）",
        "log_bg_unbound": "已切回前台模式。",
        "log_bg_closed": "目标窗口已关闭，已自动暂停。",
        "log_bg_minimized": "目标窗口已最小化，请恢复窗口（可被其他窗口遮挡）。",
        "del_title": "删除程序与配置",
        "del_body_exe": "确定要永久删除本程序 (.exe) 及所有已保存的配置吗？",
        "del_body_dev": "开发模式：仅删除 AppData 中的已保存配置（不会删除 Automate.py）。\n\n是否继续？",
    },
    "en": {
        "window_title": "Cultivation Auto · 修为自动化",
        "title": "Cultivation Auto",
        "subtitle": "Cultivation Bar Automator",
        "pin": "Pin on top",
        "lang_btn": "中文",
        "status_loading": "LOADING",
        "status_paused": "PAUSED",
        "status_running": "RUNNING",
        "waiting_bar": "Waiting to read bar...",
        "stat_success": "Success",
        "stat_fail": "Fail",
        "stat_region": "Region",
        "not_set": "Not set",
        "btn_start": "Start ({hk})",
        "btn_pause": "Pause ({hk})",
        "btn_region": "Select Region ({hk})",
        "section_settings": "SETTINGS",
        "lbl_action_key": "Breakthrough Key",
        "lbl_click_delay": "Right-Click Delay",
        "lbl_post_k_delay": "Breakthrough Wait",
        "lbl_key_hold": "Key Hold",
        "hk_toggle": "Start / Pause",
        "hk_region": "Select Region",
        "hk_quit": "Quit App",
        "section_log": "ACTIVITY LOG",
        "btn_clear": "Clear",
        "btn_reset": "Reset Settings",
        "btn_delete": "Delete",
        "btn_pick_win": "🎯 Drag to Window",
        "btn_pick_dragging": "Release on window...",
        "mode_fg": "Foreground (Global)",
        "mode_bg": "BG: {title}",
        "tip_unbind": "Switch back to Foreground mode",
        "overlay_hint": "Drag over the cultivation bar   •   ESC or Right-Click to cancel",
        "log_loading": "Loading OCR model...",
        "log_ready": "OCR ready.",
        "log_need_region_hint": "Click 'Select Region' (or press hotkey) to drag over the cultivation bar.",
        "log_need_region": "Please select the cultivation bar region first.",
        "log_started": "Started.",
        "log_paused": "Paused.",
        "log_region_saved": "Region saved: ({left}, {top}) {width}×{height}",
        "log_test_ok": "Test read OK: {cur}/{mx}",
        "log_test_fail": "Test read FAILED — try dragging a tighter box around the bar.",
        "log_miss": "[OCR miss] saw: {raw!r}",
        "log_success": "Breakthrough SUCCESS! Max increased: {old} -> {new}",
        "log_fail": "Breakthrough FAIL (reset to {cur}/{mx})",
        "log_progress": "Progress: {cur}/{mx}",
        "log_max": "MAX reached ({cur}/{mx}) -> Pressing {key}",
        "log_reset": "Settings reset to defaults.",
        "log_bg_bound": "Background target: {title} (don't minimize; press F3+P in MC to disable pause on lost focus)",
        "log_bg_unbound": "Switched back to Foreground mode.",
        "log_bg_closed": "Target window closed — paused automatically.",
        "log_bg_minimized": "Target window is minimized — restore it (it can stay behind other windows).",
        "del_title": "Delete App & Config",
        "del_body_exe": "This will permanently delete this app (.exe) and all saved settings.\n\nContinue?",
        "del_body_dev": "Dev mode: this will only delete saved config in AppData (Automate.py will not be deleted).\n\nContinue?",
    },
}


def tr(lang, msg_key, /, **kw):
    table = STRINGS.get(lang, STRINGS["en"])
    text = table[msg_key]
    return text.format(**kw) if kw else text


DEFAULT_CONFIG = {
    "lang": _default_lang(),
    "click_interval": 1.1,
    "post_k_delay": 2.2,
    "key_hold_ms": 100,
    "action_key": "K",
    "hotkey_toggle": "F6",
    "hotkey_region": "F7",
    "hotkey_quit": "F8",
    "always_on_top": False,
    "region": None,
    "win_region": None,
}

# --- Win32 Input, Window Picker & Background Capture ---
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
ULONG_PTR = ctypes.c_size_t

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


def send_right_click():
    down = INPUT(type=0, ii=_INPUT_UNION(mi=MOUSEINPUT(dwFlags=0x0008)))  # RIGHTDOWN
    up = INPUT(type=0, ii=_INPUT_UNION(mi=MOUSEINPUT(dwFlags=0x0010)))    # RIGHTUP
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(0.015)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def send_key(vk, hold_sec=0.10):
    scan = user32.MapVirtualKeyW(vk, 0)
    down = INPUT(type=1, ii=_INPUT_UNION(ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=0)))
    up = INPUT(type=1, ii=_INPUT_UNION(ki=KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=0x0002)))
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(hold_sec)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def cursor_pos():
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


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


def window_rect(hwnd):
    rc = wt.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rc)):
        return None
    return rc.left, rc.top, rc.right - rc.left, rc.bottom - rc.top


def to_window_region(hwnd, screen_region):
    wr = window_rect(hwnd)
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


def capture_window_region(hwnd, region, is_relative=True):
    """Capture a window even when covered by other windows via PrintWindow (must not be minimized)."""
    wr = window_rect(hwnd)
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


def post_right_click(hwnd):
    rc = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    cx, cy = (rc.right - rc.left) // 2, (rc.bottom - rc.top) // 2
    lparam = ((cy & 0xFFFF) << 16) | (cx & 0xFFFF)
    user32.PostMessageW(hwnd, 0x0204, 0x0002, lparam)  # WM_RBUTTONDOWN, MK_RBUTTON
    time.sleep(0.05)
    user32.PostMessageW(hwnd, 0x0205, 0, lparam)       # WM_RBUTTONUP


def post_key(hwnd, vk, hold_sec=0.10):
    scan = user32.MapVirtualKeyW(vk, 0)
    lparam_down = 1 | (scan << 16)
    lparam_up = 1 | (scan << 16) | (1 << 30) | (1 << 31)
    user32.PostMessageW(hwnd, 0x0100, vk, lparam_down)  # WM_KEYDOWN
    time.sleep(hold_sec)
    user32.PostMessageW(hwnd, 0x0101, vk, lparam_up)    # WM_KEYUP


class KeyWatcher:
    def __init__(self):
        self._down = {}

    def pressed(self, vk):
        now = bool(user32.GetAsyncKeyState(vk) & 0x8000)
        edge = now and not self._down.get(vk, False)
        self._down[vk] = now
        return edge


# --- Config Persistence ---
def load_config(path=CONFIG_FILE):
    cfg = dict(DEFAULT_CONFIG)
    src = path
    if not os.path.exists(src) and path == CONFIG_FILE:
        if os.path.exists(LEGACY_CONFIG_FILE):
            src = LEGACY_CONFIG_FILE
        elif os.path.exists(LEGACY_REGION_FILE):
            try:
                with open(LEGACY_REGION_FILE, encoding="utf-8") as f:
                    cfg["region"] = json.load(f)
            except Exception:
                pass
    if os.path.exists(src):
        try:
            with open(src, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                cfg.update(data)
        except Exception:
            pass
    # Validate enum fields against known keys so edited config never crashes
    if cfg.get("lang") not in STRINGS:
        cfg["lang"] = DEFAULT_CONFIG["lang"]
    if cfg["action_key"] not in ACTION_KEY_MAP:
        cfg["action_key"] = DEFAULT_CONFIG["action_key"]
    for hk in ("hotkey_toggle", "hotkey_region", "hotkey_quit"):
        if cfg[hk] not in HOTKEY_MAP:
            cfg[hk] = DEFAULT_CONFIG[hk]
    return cfg


def save_config(cfg, path=CONFIG_FILE):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def schedule_self_delete(exe_path):
    """Retry-delete the .exe after process exits (passes path via env var for full Unicode safety)."""
    env = {**os.environ, "DEL_TARGET": exe_path}
    subprocess.Popen(
        [
            "powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command",
            "for ($i=0; $i -lt 20; $i++) { "
            "if (-not (Test-Path -LiteralPath $env:DEL_TARGET)) { break }; "
            "Remove-Item -LiteralPath $env:DEL_TARGET -Force -ErrorAction SilentlyContinue; "
            "Start-Sleep -Milliseconds 500 }",
        ],
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        close_fds=True,
    )


# --- OCR Progress Reader ---
def parse_progress(text):
    m = PROGRESS_RE.search(text or "")
    if not m:
        return None
    cur, mx = int(m.group(1)), int(m.group(2))
    # Reject garbage reads like a Chinese char misread as a leading digit (e.g. 34247/10000)
    if mx <= 0 or cur > mx * 1.1:
        return None
    return cur, mx


def isolate_white_text(img_bgr):
    """Strip gold/brown bar fill so white text stays high-contrast even at 100% full."""
    b = img_bgr[:, :, 0].astype(np.int16)
    g = img_bgr[:, :, 1].astype(np.int16)
    r = img_bgr[:, :, 2].astype(np.int16)
    sat = np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)
    white = np.clip(b - sat, 0, 255).astype(np.uint8)
    return np.repeat(white[:, :, None], 3, axis=2)


class ProgressReader:
    def __init__(self):
        self.ocr = RapidOCR(use_cls=False)
        self.last_raw = ""

    def _try_read(self, img_bgr):
        res, _ = self.ocr(img_bgr)
        texts = []
        for _, text, _ in (res or []):
            texts.append(text)
            parsed = parse_progress(text)
            if parsed:
                return parsed
        if texts:
            self.last_raw = " | ".join(texts)
        return None

    def read(self, img_bgr):
        self.last_raw = ""
        # Strip gold bar background first (critical when bar is 100% full), fall back to raw
        return self._try_read(isolate_white_text(img_bgr)) or self._try_read(img_bgr)


# --- PySide6 UI ---
STYLESHEET = """
QMainWindow, QWidget#root {
    background-color: #0f1117;
    color: #e8ecf4;
    font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif;
    font-size: 13px;
}
QFrame#card {
    background-color: #171a23;
    border: 1px solid #262b38;
    border-radius: 12px;
}
QLabel#title {
    font-size: 17px;
    font-weight: 700;
    color: #f8fafc;
}
QLabel#subtitle, QLabel#muted {
    color: #8b95a9;
    font-size: 12px;
}
QLabel#section {
    color: #9aa5b8;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.8px;
}
QLabel#pill {
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}
QLabel#statValue {
    font-size: 15px;
    font-weight: 700;
    color: #f8fafc;
}
QProgressBar {
    background-color: #0e1016;
    border: 1px solid #2b3140;
    border-radius: 9px;
    height: 26px;
    text-align: center;
    color: #ffffff;
    font-weight: 700;
    font-size: 12px;
}
QProgressBar::chunk {
    border-radius: 8px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #b98522, stop:0.5 #e5b94c, stop:1 #f5d87d);
}
QPushButton {
    background-color: #232836;
    color: #e8ecf4;
    border: 1px solid #32394c;
    border-radius: 9px;
    padding: 9px 14px;
    font-weight: 600;
}
QPushButton:hover { background-color: #2c3244; border-color: #46506a; }
QPushButton:pressed { background-color: #1d212d; }
QPushButton:disabled { color: #5b6478; background-color: #181c26; border-color: #232836; }
QPushButton#primary {
    background-color: #e5b94c;
    color: #111318;
    border: none;
    font-weight: 700;
}
QPushButton#primary:hover { background-color: #f0c966; }
QPushButton#primary:pressed { background-color: #cf9f32; }
QPushButton#danger {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
    font-weight: 700;
}
QPushButton#danger:hover { background-color: #ef4444; }
QPushButton#ghost {
    background-color: transparent;
    border: none;
    color: #8b95a9;
    padding: 2px 6px;
    font-size: 11px;
}
QPushButton#ghost:hover { color: #e8ecf4; }
QPushButton#langBtn {
    background-color: #1c212e;
    border: 1px solid #32394c;
    color: #cbd5e1;
    border-radius: 7px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 700;
}
QPushButton#langBtn:hover { border-color: #e5b94c; color: #f5d87d; }
QPushButton#pickBtn {
    background-color: #1c2230;
    border: 1px dashed #475569;
    color: #e2e8f0;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}
QPushButton#pickBtn:hover { border-color: #e5b94c; color: #f5d87d; }
QPushButton#clearTarget {
    background-color: #232836;
    border: 1px solid #32394c;
    color: #94a3b8;
    border-radius: 7px;
    padding: 4px 8px;
    font-size: 12px;
    min-width: 24px;
}
QPushButton#clearTarget:hover { border-color: #ef4444; color: #f87171; }
QPushButton#ghostDanger {
    background-color: transparent;
    border: 1px solid #4c2329;
    color: #f87171;
    border-radius: 7px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#ghostDanger:hover { background-color: #3a1a1f; border-color: #dc2626; color: #fecaca; }
QMessageBox { background-color: #171a23; color: #e8ecf4; }
QMessageBox QLabel { color: #e8ecf4; }
QDoubleSpinBox, QSpinBox, QComboBox {
    background-color: #10131a;
    color: #f1f5f9;
    border: 1px solid #2b3140;
    border-radius: 7px;
    padding: 5px 8px;
    min-height: 20px;
}
QDoubleSpinBox:focus, QSpinBox:focus, QComboBox:focus { border-color: #e5b94c; }
QComboBox::drop-down { border: none; width: 20px; }
QComboBox QAbstractItemView {
    background-color: #171a23;
    color: #e8ecf4;
    border: 1px solid #32394c;
    selection-background-color: #e5b94c;
    selection-color: #111318;
}
QCheckBox { color: #c8d0df; spacing: 6px; font-size: 12px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border-radius: 4px;
    border: 1px solid #3c4459;
    background-color: #10131a;
}
QCheckBox::indicator:checked { background-color: #e5b94c; border-color: #e5b94c; }
QPlainTextEdit {
    background-color: #0d0f15;
    color: #b7c2d6;
    border: 1px solid #232836;
    border-radius: 8px;
    font-family: "Cascadia Code", "Consolas", monospace;
    font-size: 11px;
    padding: 6px;
}
"""


def run_gui():
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")

    from PySide6.QtCore import QPoint, QRect, Qt, QThread, QTimer, Signal
    from PySide6.QtGui import QColor, QFont, QGuiApplication, QIcon, QPainter, QPen
    from PySide6.QtWidgets import (
        QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFrame,
        QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
        QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QVBoxLayout, QWidget,
    )

    class AutoWorker(QThread):
        model_ready = Signal()
        progress_updated = Signal(int, int)
        stats_updated = Signal(int, int)
        log_message = Signal(str)
        test_read_done = Signal(object)
        target_lost = Signal()

        def __init__(self, initial_cfg):
            super().__init__()
            self._lock = threading.Lock()
            self._cfg = dict(initial_cfg)
            self._target_hwnd = None
            self._running = False
            self._stop = False
            self._next_action_at = 0.0
            self._pending_test_region = None
            self._success = 0
            self._fail = 0

        def update_config(self, cfg):
            with self._lock:
                self._cfg = dict(cfg)

        def set_target_hwnd(self, hwnd):
            with self._lock:
                self._target_hwnd = hwnd

        def set_running(self, flag):
            with self._lock:
                self._running = flag
                self._next_action_at = 0.0

        def is_running(self):
            with self._lock:
                return self._running

        def request_test_read(self, region):
            with self._lock:
                self._pending_test_region = dict(region)

        def stop(self):
            with self._lock:
                self._running = False
                self._stop = True

        def _t(self, key, **kw):
            with self._lock:
                lang = self._cfg.get("lang", "en")
            return tr(lang, key, **kw)

        def run(self):
            self.log_message.emit(self._t("log_loading"))
            reader = ProgressReader()
            self.model_ready.emit()
            self.log_message.emit(self._t("log_ready"))

            last_val = None
            last_miss = None
            warned_min = False
            pending_k_max = None

            with mss.MSS() as sct:
                while True:
                    with self._lock:
                        if self._stop:
                            break
                        cfg = dict(self._cfg)
                        target_hwnd = self._target_hwnd
                        running = self._running
                        next_at = self._next_action_at
                        test_region = self._pending_test_region
                        self._pending_test_region = None

                    lang = cfg.get("lang", "en")

                    if test_region is not None:
                        if target_hwnd and user32.IsWindow(target_hwnd) and not user32.IsIconic(target_hwnd):
                            wr = cfg.get("win_region")
                            frame = capture_window_region(target_hwnd, wr or test_region, is_relative=bool(wr))
                        else:
                            frame = np.array(sct.grab(test_region))[:, :, :3]
                        val = reader.read(frame) if frame is not None else None
                        self.test_read_done.emit(val)
                        last_val = last_miss = pending_k_max = None

                    if not running or not cfg.get("region") or time.monotonic() < next_at:
                        time.sleep(0.03)
                        continue

                    try:
                        if target_hwnd:
                            if not user32.IsWindow(target_hwnd):
                                with self._lock:
                                    self._running = False
                                    self._target_hwnd = None
                                self.log_message.emit(tr(lang, "log_bg_closed"))
                                self.target_lost.emit()
                                continue
                            if user32.IsIconic(target_hwnd):
                                if not warned_min:
                                    self.log_message.emit(tr(lang, "log_bg_minimized"))
                                    warned_min = True
                                time.sleep(0.5)
                                continue
                            warned_min = False
                            wr = cfg.get("win_region")
                            frame = capture_window_region(target_hwnd, wr or cfg["region"], is_relative=bool(wr))
                            if frame is None:
                                time.sleep(0.2)
                                continue
                        else:
                            frame = np.array(sct.grab(cfg["region"]))[:, :, :3]

                        val = reader.read(frame)
                        if not val:
                            raw = reader.last_raw or "<empty>"
                            if raw != last_miss:
                                self.log_message.emit(tr(lang, "log_miss", raw=raw))
                                last_miss = raw
                            time.sleep(0.2)
                            continue
                        last_miss = None

                        cur, mx = val
                        if pending_k_max is not None and cur < mx:
                            if mx > pending_k_max:
                                self._success += 1
                                self.log_message.emit(tr(lang, "log_success", old=pending_k_max, new=mx))
                            else:
                                self._fail += 1
                                self.log_message.emit(tr(lang, "log_fail", cur=cur, mx=mx))
                            self.stats_updated.emit(self._success, self._fail)
                            pending_k_max = None

                        if val != last_val:
                            self.progress_updated.emit(cur, mx)
                            self.log_message.emit(tr(lang, "log_progress", cur=cur, mx=mx))
                            last_val = val

                        if cur >= mx:
                            key_name = cfg["action_key"]
                            vk = ACTION_KEY_MAP[key_name]
                            hold_sec = max(0.02, cfg["key_hold_ms"] / 1000.0)
                            self.log_message.emit(tr(lang, "log_max", cur=cur, mx=mx, key=key_name))
                            if target_hwnd:
                                post_key(target_hwnd, vk, hold_sec=hold_sec)
                            else:
                                send_key(vk, hold_sec=hold_sec)
                            pending_k_max = mx
                            last_val = None
                            with self._lock:
                                self._next_action_at = time.monotonic() + cfg["post_k_delay"]
                        else:
                            if target_hwnd:
                                post_right_click(target_hwnd)
                            else:
                                send_right_click()
                            with self._lock:
                                self._next_action_at = time.monotonic() + cfg["click_interval"]
                    except Exception as exc:
                        self.log_message.emit(f"[Error] {exc}")
                        time.sleep(0.5)

    class WindowPickerButton(QPushButton):
        window_hovered = Signal(str)
        window_picked = Signal(int, str)
        pick_canceled = Signal()

        def __init__(self):
            super().__init__(objectName="pickBtn")
            self._dragging = False

        def mousePressEvent(self, event):
            if event.button() == Qt.LeftButton:
                self._dragging = True
                self.grabMouse(Qt.CrossCursor)
                self.window_hovered.emit("")
            super().mousePressEvent(event)

        def mouseMoveEvent(self, event):
            if self._dragging:
                _, title = window_at_cursor(ignore_hwnd=int(self.window().winId()))
                self.window_hovered.emit(title)

        def mouseReleaseEvent(self, event):
            if self._dragging and event.button() == Qt.LeftButton:
                self._dragging = False
                self.releaseMouse()
                hwnd, title = window_at_cursor(ignore_hwnd=int(self.window().winId()))
                if hwnd:
                    self.window_picked.emit(hwnd, title)
                else:
                    self.pick_canceled.emit()
            super().mouseReleaseEvent(event)

    class RegionOverlay(QWidget):
        region_selected = Signal(dict)
        canceled = Signal()

        def __init__(self, hint_text):
            super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setFocusPolicy(Qt.StrongFocus)
            self.setCursor(Qt.CrossCursor)
            self.setGeometry(QGuiApplication.primaryScreen().virtualGeometry())
            self._hint_text = hint_text
            self._p1 = None
            self._p2 = None
            self._phys1 = None
            self._done = False

        def cancel(self):
            if not self._done:
                self._done = True
                self.close()
                self.canceled.emit()

        def keyPressEvent(self, event):
            if event.key() == Qt.Key_Escape:
                self.cancel()

        def mousePressEvent(self, event):
            if event.button() == Qt.RightButton:
                self.cancel()
            elif event.button() == Qt.LeftButton:
                self._p1 = event.position().toPoint()
                self._p2 = self._p1
                # Capture physical screen coordinates directly via Win32 so mss matches at any DPI
                self._phys1 = cursor_pos()
                self.update()

        def mouseMoveEvent(self, event):
            if self._p1 is not None:
                self._p2 = event.position().toPoint()
                self.update()

        def mouseReleaseEvent(self, event):
            if event.button() == Qt.LeftButton and self._phys1 is not None and not self._done:
                self._done = True
                x1, y1 = self._phys1
                x2, y2 = cursor_pos()
                self.close()
                w, h = abs(x2 - x1), abs(y2 - y1)
                if w >= 10 and h >= 8:
                    self.region_selected.emit({
                        "left": min(x1, x2), "top": min(y1, y2), "width": w, "height": h,
                    })
                else:
                    self.canceled.emit()

        def paintEvent(self, _event):
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor(10, 12, 18, 125))

            banner = QRect(0, 28, self.width(), 38)
            painter.setPen(QColor("#f8fafc"))
            painter.setFont(QFont("Microsoft YaHei UI", 13, QFont.Bold))
            painter.drawText(banner, Qt.AlignCenter, self._hint_text)

            if self._p1 and self._p2:
                rect = QRect(self._p1, self._p2).normalized()
                painter.setCompositionMode(QPainter.CompositionMode_Clear)
                painter.fillRect(rect, Qt.transparent)
                painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
                painter.setPen(QPen(QColor("#e5b94c"), 2, Qt.DashLine))
                painter.drawRect(rect)
                label = f"{rect.width()} × {rect.height()}"
                painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
                painter.setPen(QColor("#f5d87d"))
                painter.drawText(QPoint(rect.left(), max(20, rect.top() - 8)), label)

    class MainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.cfg = load_config()
            self.keys = KeyWatcher()
            self.overlay = None
            self.model_loaded = False
            self.target_hwnd = None
            self.target_title = ""

            self.setMinimumWidth(452)
            self.resize(468, 665)
            self._apply_dark_titlebar()
            self._has_progress = False

            root = QWidget(objectName="root")
            self.setCentralWidget(root)
            layout = QVBoxLayout(root)
            layout.setContentsMargins(16, 14, 16, 14)
            layout.setSpacing(12)

            # --- Header ---
            hdr = QHBoxLayout()
            hdr.setSpacing(8)
            if os.path.exists(ICON_FILE):
                logo_lbl = QLabel()
                logo_lbl.setPixmap(QIcon(ICON_FILE).pixmap(36, 36))
                hdr.addWidget(logo_lbl)
            title_box = QVBoxLayout()
            title_box.setSpacing(1)
            self.title_lbl = QLabel(objectName="title")
            self.subtitle_lbl = QLabel(objectName="subtitle")
            title_box.addWidget(self.title_lbl)
            title_box.addWidget(self.subtitle_lbl)
            hdr.addLayout(title_box)
            hdr.addStretch()

            self.lang_btn = QPushButton(objectName="langBtn")
            self.lang_btn.clicked.connect(self.toggle_language)
            hdr.addWidget(self.lang_btn)

            self.top_cb = QCheckBox()
            self.top_cb.setChecked(bool(self.cfg["always_on_top"]))
            self.top_cb.toggled.connect(self._on_pin_toggled)
            hdr.addWidget(self.top_cb)

            self.status_pill = QLabel(objectName="pill")
            hdr.addWidget(self.status_pill)
            layout.addLayout(hdr)

            # --- Progress & Actions Card ---
            prog_card = QFrame(objectName="card")
            pl = QVBoxLayout(prog_card)
            pl.setContentsMargins(14, 12, 14, 12)
            pl.setSpacing(10)

            self.progress_bar = QProgressBar()
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
            pl.addWidget(self.progress_bar)

            stats_row = QHBoxLayout()
            self.success_title_lbl, self.success_lbl = self._stat_pair(stats_row, "0", "#4ade80")
            self.fail_title_lbl, self.fail_lbl = self._stat_pair(stats_row, "0", "#f87171")
            self.region_title_lbl, self.region_lbl = self._stat_pair(stats_row, "", "#e8ecf4")
            pl.addLayout(stats_row)

            btn_row = QHBoxLayout()
            btn_row.setSpacing(8)
            self.toggle_btn = QPushButton(objectName="primary")
            self.toggle_btn.setEnabled(False)
            self.toggle_btn.clicked.connect(self.toggle_running)
            self.region_btn = QPushButton()
            self.region_btn.clicked.connect(self.start_region_select)
            btn_row.addWidget(self.toggle_btn, 3)
            btn_row.addWidget(self.region_btn, 2)
            pl.addLayout(btn_row)

            # Background window drag-to-bind row
            bg_row = QHBoxLayout()
            bg_row.setSpacing(8)
            self.pick_win_btn = WindowPickerButton()
            self.pick_win_btn.window_hovered.connect(self._on_win_hovered)
            self.pick_win_btn.window_picked.connect(self._on_win_picked)
            self.pick_win_btn.pick_canceled.connect(self._refresh_target_ui)
            self.target_lbl = QLabel(objectName="muted")
            self.target_lbl.setMinimumWidth(120)
            self.unbind_btn = QPushButton("×", objectName="clearTarget")
            self.unbind_btn.setVisible(False)
            self.unbind_btn.clicked.connect(self.unbind_target)
            bg_row.addWidget(self.pick_win_btn)
            bg_row.addWidget(self.target_lbl, 1)
            bg_row.addWidget(self.unbind_btn)
            pl.addLayout(bg_row)
            layout.addWidget(prog_card)

            # --- Settings Card ---
            cfg_card = QFrame(objectName="card")
            cl = QVBoxLayout(cfg_card)
            cl.setContentsMargins(14, 12, 14, 12)
            cl.setSpacing(10)
            self.settings_sec_lbl = QLabel(objectName="section")
            cl.addWidget(self.settings_sec_lbl)

            grid = QGridLayout()
            grid.setHorizontalSpacing(10)
            grid.setVerticalSpacing(8)

            self.action_key_cb = QComboBox()
            self.action_key_cb.addItems(list(ACTION_KEY_MAP.keys()))
            self.action_key_cb.setCurrentText(self.cfg["action_key"])

            self.click_spin = QDoubleSpinBox()
            self.click_spin.setRange(0.05, 30.0)
            self.click_spin.setSingleStep(0.1)
            self.click_spin.setDecimals(2)
            self.click_spin.setSuffix(" s")
            self.click_spin.setValue(float(self.cfg["click_interval"]))

            self.post_k_spin = QDoubleSpinBox()
            self.post_k_spin.setRange(0.1, 30.0)
            self.post_k_spin.setSingleStep(0.1)
            self.post_k_spin.setDecimals(2)
            self.post_k_spin.setSuffix(" s")
            self.post_k_spin.setValue(float(self.cfg["post_k_delay"]))

            self.hold_spin = QSpinBox()
            self.hold_spin.setRange(20, 500)
            self.hold_spin.setSingleStep(10)
            self.hold_spin.setSuffix(" ms")
            self.hold_spin.setValue(int(self.cfg["key_hold_ms"]))

            self.lbl_action_key = QLabel(objectName="muted")
            self.lbl_click_delay = QLabel(objectName="muted")
            self.lbl_post_k_delay = QLabel(objectName="muted")
            self.lbl_key_hold = QLabel(objectName="muted")
            grid.addWidget(self.lbl_action_key, 0, 0)
            grid.addWidget(self.action_key_cb, 1, 0)
            grid.addWidget(self.lbl_click_delay, 0, 1)
            grid.addWidget(self.click_spin, 1, 1)
            grid.addWidget(self.lbl_post_k_delay, 2, 0)
            grid.addWidget(self.post_k_spin, 3, 0)
            grid.addWidget(self.lbl_key_hold, 2, 1)
            grid.addWidget(self.hold_spin, 3, 1)

            hk_row = QHBoxLayout()
            hk_row.setSpacing(8)
            self.hk_toggle_lbl, self.hk_toggle_cb = self._hotkey_picker(hk_row, self.cfg["hotkey_toggle"])
            self.hk_region_lbl, self.hk_region_cb = self._hotkey_picker(hk_row, self.cfg["hotkey_region"])
            self.hk_quit_lbl, self.hk_quit_cb = self._hotkey_picker(hk_row, self.cfg["hotkey_quit"])

            cl.addLayout(grid)
            cl.addLayout(hk_row)
            layout.addWidget(cfg_card)

            # --- Activity Log Card ---
            log_card = QFrame(objectName="card")
            ll = QVBoxLayout(log_card)
            ll.setContentsMargins(14, 10, 14, 12)
            ll.setSpacing(6)
            log_hdr = QHBoxLayout()
            self.log_sec_lbl = QLabel(objectName="section")
            log_hdr.addWidget(self.log_sec_lbl)
            log_hdr.addStretch()
            self.clear_btn = QPushButton(objectName="ghost")
            self.clear_btn.clicked.connect(lambda: self.log_box.clear())
            log_hdr.addWidget(self.clear_btn)
            ll.addLayout(log_hdr)

            self.log_box = QPlainTextEdit()
            self.log_box.setReadOnly(True)
            self.log_box.setMaximumBlockCount(200)
            self.log_box.setMinimumHeight(110)
            ll.addWidget(self.log_box)
            layout.addWidget(log_card, 1)

            # --- Footer ---
            footer = QHBoxLayout()
            self.reset_btn = QPushButton(objectName="ghost")
            self.reset_btn.clicked.connect(self.reset_settings)
            self.delete_btn = QPushButton(objectName="ghostDanger")
            self.delete_btn.clicked.connect(self.delete_app_and_config)
            footer.addWidget(self.reset_btn)
            footer.addStretch()
            footer.addWidget(self.delete_btn)
            layout.addLayout(footer)

            # Wire auto-save on any setting change
            for w in (self.action_key_cb, self.hk_toggle_cb, self.hk_region_cb, self.hk_quit_cb):
                w.currentTextChanged.connect(self._on_settings_changed)
            for w in (self.click_spin, self.post_k_spin, self.hold_spin):
                w.valueChanged.connect(self._on_settings_changed)

            self.apply_language()
            if self.cfg["always_on_top"]:
                self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

            # Worker thread & global hotkey poller
            self.worker = AutoWorker(self.cfg)
            self.worker.model_ready.connect(self._on_model_ready)
            self.worker.progress_updated.connect(self._on_progress)
            self.worker.stats_updated.connect(self._on_stats)
            self.worker.log_message.connect(self.append_log)
            self.worker.test_read_done.connect(self._on_test_read)
            self.worker.target_lost.connect(self._on_target_lost)
            self.worker.start()

            self.hk_timer = QTimer(self)
            self.hk_timer.timeout.connect(self._poll_hotkeys)
            self.hk_timer.start(30)

        def _apply_dark_titlebar(self):
            try:
                hwnd = int(self.winId())
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
            except Exception:
                pass

        def _t(self, key, **kw):
            return tr(self.cfg["lang"], key, **kw)

        def _stat_pair(self, parent_layout, value, color):
            box = QVBoxLayout()
            box.setSpacing(1)
            title_lbl = QLabel(objectName="muted")
            val_lbl = QLabel(value, objectName="statValue")
            val_lbl.setStyleSheet(f"color: {color};")
            box.addWidget(title_lbl)
            box.addWidget(val_lbl)
            parent_layout.addLayout(box)
            return title_lbl, val_lbl

        def _hotkey_picker(self, parent_layout, current):
            box = QVBoxLayout()
            box.setSpacing(3)
            title_lbl = QLabel(objectName="muted")
            cb = QComboBox()
            cb.addItems(list(HOTKEY_MAP.keys()))
            cb.setCurrentText(current)
            box.addWidget(title_lbl)
            box.addWidget(cb)
            parent_layout.addLayout(box)
            return title_lbl, cb

        def _region_text(self):
            r = self.cfg.get("region")
            return f"{r['width']}×{r['height']}" if r else self._t("not_set")

        def _set_pill(self, text, bg, fg):
            self.status_pill.setText(text)
            self.status_pill.setStyleSheet(f"background-color: {bg}; color: {fg};")

        def _refresh_status_pill(self):
            if not self.model_loaded:
                self._set_pill(self._t("status_loading"), "#334155", "#cbd5e1")
            elif hasattr(self, "worker") and self.worker.is_running():
                self._set_pill(self._t("status_running"), "#133522", "#4ade80")
            else:
                self._set_pill(self._t("status_paused"), "#3b2f13", "#f5c542")

        def _refresh_button_labels(self):
            running = self.worker.is_running() if hasattr(self, "worker") else False
            hk_t = self.cfg["hotkey_toggle"]
            hk_r = self.cfg["hotkey_region"]
            self.region_btn.setText(self._t("btn_region", hk=hk_r))
            if running:
                self.toggle_btn.setText(self._t("btn_pause", hk=hk_t))
                self.toggle_btn.setObjectName("danger")
            else:
                self.toggle_btn.setText(self._t("btn_start", hk=hk_t))
                self.toggle_btn.setObjectName("primary")
            self.toggle_btn.style().unpolish(self.toggle_btn)
            self.toggle_btn.style().polish(self.toggle_btn)

        def apply_language(self):
            self.setWindowTitle(self._t("window_title"))
            self.title_lbl.setText(self._t("title"))
            self.subtitle_lbl.setText(self._t("subtitle"))
            self.lang_btn.setText(self._t("lang_btn"))
            self.top_cb.setText(self._t("pin"))
            self.success_title_lbl.setText(self._t("stat_success"))
            self.fail_title_lbl.setText(self._t("stat_fail"))
            self.region_title_lbl.setText(self._t("stat_region"))
            self.region_lbl.setText(self._region_text())
            if not self._has_progress:
                self.progress_bar.setFormat(self._t("waiting_bar"))
            self.settings_sec_lbl.setText(self._t("section_settings"))
            self.lbl_action_key.setText(self._t("lbl_action_key"))
            self.lbl_click_delay.setText(self._t("lbl_click_delay"))
            self.lbl_post_k_delay.setText(self._t("lbl_post_k_delay"))
            self.lbl_key_hold.setText(self._t("lbl_key_hold"))
            self.hk_toggle_lbl.setText(self._t("hk_toggle"))
            self.hk_region_lbl.setText(self._t("hk_region"))
            self.hk_quit_lbl.setText(self._t("hk_quit"))
            self.log_sec_lbl.setText(self._t("section_log"))
            self.clear_btn.setText(self._t("btn_clear"))
            self.reset_btn.setText(self._t("btn_reset"))
            self.delete_btn.setText(self._t("btn_delete"))
            self._refresh_target_ui()
            self._refresh_status_pill()
            self._refresh_button_labels()

        def _refresh_target_ui(self):
            self.pick_win_btn.setText(self._t("btn_pick_win"))
            self.unbind_btn.setToolTip(self._t("tip_unbind"))
            if self.target_hwnd:
                short = (self.target_title[:24] + "…") if len(self.target_title) > 25 else self.target_title
                self.target_lbl.setText(self._t("mode_bg", title=short))
                self.target_lbl.setStyleSheet("color: #f5d87d; font-weight: 600;")
                self.unbind_btn.setVisible(True)
            else:
                self.target_lbl.setText(self._t("mode_fg"))
                self.target_lbl.setStyleSheet("color: #8b95a9;")
                self.unbind_btn.setVisible(False)

        def _on_win_hovered(self, title):
            self.pick_win_btn.setText(self._t("btn_pick_dragging"))
            if title:
                short = (title[:24] + "…") if len(title) > 25 else title
                self.target_lbl.setText(short)
                self.target_lbl.setStyleSheet("color: #4ade80; font-weight: 600;")

        def _on_win_picked(self, hwnd, title):
            self.target_hwnd = hwnd
            self.target_title = title
            if self.cfg.get("region"):
                self.cfg["win_region"] = to_window_region(hwnd, self.cfg["region"])
                save_config(self.cfg)
                self.worker.update_config(self.cfg)
            self.worker.set_target_hwnd(hwnd)
            self._refresh_target_ui()
            self.append_log(self._t("log_bg_bound", title=title))
            if self.model_loaded and self.cfg.get("region"):
                self.worker.request_test_read(self.cfg["region"])

        def unbind_target(self):
            self.target_hwnd = None
            self.target_title = ""
            self.worker.set_target_hwnd(None)
            self._refresh_target_ui()
            self.append_log(self._t("log_bg_unbound"))

        def _on_target_lost(self):
            self.target_hwnd = None
            self.target_title = ""
            self._refresh_target_ui()
            self._refresh_status_pill()
            self._refresh_button_labels()

        def toggle_language(self):
            self.cfg["lang"] = "en" if self.cfg["lang"] == "zh" else "zh"
            save_config(self.cfg)
            self.worker.update_config(self.cfg)
            self.apply_language()

        def append_log(self, msg):
            ts = datetime.now().strftime("%H:%M:%S")
            self.log_box.appendPlainText(f"[{ts}] {msg}")

        def _on_model_ready(self):
            self.model_loaded = True
            self.toggle_btn.setEnabled(True)
            self._refresh_status_pill()
            if not self.cfg.get("region"):
                self.append_log(self._t("log_need_region_hint"))

        def _on_pin_toggled(self, checked):
            self.cfg["always_on_top"] = checked
            save_config(self.cfg)
            self.setWindowFlag(Qt.WindowStaysOnTopHint, checked)
            self._apply_dark_titlebar()
            self.show()

        def _on_settings_changed(self):
            self.cfg["action_key"] = self.action_key_cb.currentText()
            self.cfg["click_interval"] = round(self.click_spin.value(), 2)
            self.cfg["post_k_delay"] = round(self.post_k_spin.value(), 2)
            self.cfg["key_hold_ms"] = int(self.hold_spin.value())
            self.cfg["hotkey_toggle"] = self.hk_toggle_cb.currentText()
            self.cfg["hotkey_region"] = self.hk_region_cb.currentText()
            self.cfg["hotkey_quit"] = self.hk_quit_cb.currentText()
            save_config(self.cfg)
            self.worker.update_config(self.cfg)
            self._refresh_button_labels()

        def _on_progress(self, cur, mx):
            self._has_progress = True
            pct = min(100, int(cur * 100 / mx)) if mx > 0 else 0
            self.progress_bar.setValue(pct)
            self.progress_bar.setFormat(f"{cur:,} / {mx:,}  ({pct}%)")

        def _on_stats(self, ok, fail):
            self.success_lbl.setText(str(ok))
            self.fail_lbl.setText(str(fail))

        def _on_test_read(self, val):
            if val:
                self._on_progress(val[0], val[1])
                self.append_log(self._t("log_test_ok", cur=val[0], mx=val[1]))
            else:
                self.append_log(self._t("log_test_fail"))

        def toggle_running(self):
            if not self.model_loaded:
                return
            if not self.cfg.get("region"):
                self.append_log(self._t("log_need_region"))
                self.start_region_select()
                return
            new_state = not self.worker.is_running()
            self.worker.set_running(new_state)
            self._refresh_status_pill()
            self._refresh_button_labels()
            self.append_log(self._t("log_started" if new_state else "log_paused"))

        def start_region_select(self):
            if self.overlay is not None:
                return
            if self.worker.is_running():
                self.toggle_running()
            self.hide()
            self.keys.pressed(0x1B)  # clear stale ESC state before polling
            self.overlay = RegionOverlay(self._t("overlay_hint"))
            self.overlay.region_selected.connect(self._on_region_selected)
            self.overlay.canceled.connect(self._on_region_canceled)
            self.overlay.show()
            self.overlay.raise_()
            self.overlay.activateWindow()
            self.overlay.setFocus()

        def _on_region_selected(self, region):
            self.overlay = None
            self.cfg["region"] = region
            self.cfg["win_region"] = to_window_region(self.target_hwnd, region) if self.target_hwnd else None
            save_config(self.cfg)
            self.worker.update_config(self.cfg)
            self.region_lbl.setText(self._region_text())
            self.append_log(self._t("log_region_saved", **region))
            self.show()
            if self.model_loaded:
                self.worker.request_test_read(region)

        def _on_region_canceled(self):
            self.overlay = None
            self.show()

        def _poll_hotkeys(self):
            if self.overlay is not None:
                # Global ESC check works even if the game held keyboard focus when overlay opened
                if self.keys.pressed(0x1B):
                    self.overlay.cancel()
                return
            if self.keys.pressed(HOTKEY_MAP[self.cfg["hotkey_quit"]]):
                self.close()
                return
            if self.keys.pressed(HOTKEY_MAP[self.cfg["hotkey_region"]]):
                self.start_region_select()
                return
            if self.keys.pressed(HOTKEY_MAP[self.cfg["hotkey_toggle"]]):
                self.toggle_running()

        def reset_settings(self):
            if self.worker.is_running():
                self.toggle_running()
            keep_lang = self.cfg["lang"]
            shutil.rmtree(CONFIG_DIR, ignore_errors=True)
            self.target_hwnd = None
            self.target_title = ""
            self.worker.set_target_hwnd(None)
            self.cfg = {**DEFAULT_CONFIG, "lang": keep_lang}
            self.worker.update_config(self.cfg)
            for w in (self.action_key_cb, self.hk_toggle_cb, self.hk_region_cb, self.hk_quit_cb,
                      self.click_spin, self.post_k_spin, self.hold_spin, self.top_cb):
                w.blockSignals(True)
            self.action_key_cb.setCurrentText(self.cfg["action_key"])
            self.click_spin.setValue(float(self.cfg["click_interval"]))
            self.post_k_spin.setValue(float(self.cfg["post_k_delay"]))
            self.hold_spin.setValue(int(self.cfg["key_hold_ms"]))
            self.hk_toggle_cb.setCurrentText(self.cfg["hotkey_toggle"])
            self.hk_region_cb.setCurrentText(self.cfg["hotkey_region"])
            self.hk_quit_cb.setCurrentText(self.cfg["hotkey_quit"])
            self.top_cb.setChecked(False)
            for w in (self.action_key_cb, self.hk_toggle_cb, self.hk_region_cb, self.hk_quit_cb,
                      self.click_spin, self.post_k_spin, self.hold_spin, self.top_cb):
                w.blockSignals(False)
            self._has_progress = False
            self.progress_bar.setValue(0)
            self.apply_language()
            self.append_log(self._t("log_reset"))

        def delete_app_and_config(self):
            if self.worker.is_running():
                self.toggle_running()
            is_exe = getattr(sys, "frozen", False)
            body = self._t("del_body_exe" if is_exe else "del_body_dev")
            ans = QMessageBox.question(
                self, self._t("del_title"), body,
                QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel,
            )
            if ans != QMessageBox.Yes:
                return
            shutil.rmtree(CONFIG_DIR, ignore_errors=True)
            if is_exe:
                schedule_self_delete(sys.executable)
            self.close()

        def closeEvent(self, event):
            self.hk_timer.stop()
            self.worker.stop()
            self.worker.wait(1500)
            event.accept()

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CultivationAuto.App")
    except Exception:
        pass
    app = QApplication(sys.argv)
    if os.path.exists(ICON_FILE):
        app.setWindowIcon(QIcon(ICON_FILE))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run_gui()
