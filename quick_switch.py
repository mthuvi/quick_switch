import ctypes
import ctypes.wintypes as wt
import json
import logging
from logging.handlers import RotatingFileHandler
import math
import os
import sys
import time
import tkinter as tk
import traceback

# --- Windows API Setup ---
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
dwmapi = ctypes.windll.dwmapi
shell32 = ctypes.windll.shell32
gdi32 = ctypes.windll.gdi32

shell32.SHGetFolderPathW.argtypes = [wt.HWND, ctypes.c_int, wt.HANDLE, wt.DWORD, wt.LPWSTR]
shell32.SHGetFolderPathW.restype = ctypes.c_long


def get_documents_dir():
    """Resolve the user's Windows Documents folder reliably."""
    buf = ctypes.create_unicode_buffer(260)
    # CSIDL_PERSONAL = 5 (Documents)
    if shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and buf.value:
        return buf.value
    return os.path.join(os.path.expanduser("~"), "Documents")


# --- Paths & Logging (saved in Documents\quickswitch) ---
DATA_DIR = os.path.join(get_documents_dir(), "quickswitch")
os.makedirs(DATA_DIR, exist_ok=True)

LOG_PATH = os.path.join(DATA_DIR, "quick_switch.log")
CONFIG_PATH = os.path.join(DATA_DIR, "quick_switch_config.json")

logger = logging.getLogger("QuickSwitch")
logger.setLevel(logging.INFO)
_handler = RotatingFileHandler(LOG_PATH, maxBytes=512 * 1024, backupCount=1, encoding="utf-8")
_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"))
logger.addHandler(_handler)


def _log_uncaught(exc_type, exc_value, exc_tb):
    logger.error("Uncaught exception:\n%s", "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))


sys.excepthook = _log_uncaught

# --- Themes ---
THEMES = {
    "Liquid Glass": {
        "bg": "#181b1e",
        "pill_active": "#2a3038",
        "pill_border": "#4a5360",
        "sheen": "#5c6675",
        "divider": "#2c313a",
        "text": "#f5f7fa",
        "muted": "#8e96a4",
        "accent": "#64d2ff",
        "badge_bg": "#22262c",
        "btn_bg": "#242930",
        "alpha": 0.92,
        "blur": True,
        "tint": 0xCC1E1B18,
        "rim": 0x007A6E66,
    },
    "Frosted Light": {
        "bg": "#eef1f5",
        "pill_active": "#ffffff",
        "pill_border": "#c5cdd8",
        "sheen": "#ffffff",
        "divider": "#d5dce6",
        "text": "#1c1e21",
        "muted": "#666e7a",
        "accent": "#007aff",
        "badge_bg": "#e2e6ed",
        "btn_bg": "#dfe4ec",
        "alpha": 0.94,
        "blur": True,
        "tint": 0xCCF5F1EE,
        "rim": 0x00D8CDC5,
    },
    "Monochrome Slate": {
        "bg": "#1e1e20",
        "pill_active": "#2e2e32",
        "pill_border": "#525258",
        "sheen": "#64646b",
        "divider": "#323236",
        "text": "#f2f2f4",
        "muted": "#94949c",
        "accent": "#ffffff",
        "badge_bg": "#262629",
        "btn_bg": "#28282c",
        "alpha": 0.96,
        "blur": False,
        "tint": 0xEE201E1E,
        "rim": 0x00585252,
    },
    "Obsidian Minimal": {
        "bg": "#0e0e10",
        "pill_active": "#1d1d21",
        "pill_border": "#3c3c44",
        "sheen": "#4a4a54",
        "divider": "#222226",
        "text": "#fafafa",
        "muted": "#7e7e88",
        "accent": "#b4b4be",
        "badge_bg": "#161619",
        "btn_bg": "#18181c",
        "alpha": 0.98,
        "blur": False,
        "tint": 0xF5100E0E,
        "rim": 0x00443C3C,
    },
}

DEFAULT_CONFIG = {
    "modifiers": ["alt"],
    "scan_code": 41,
    "key_name": "^",
    "theme": "Liquid Glass",
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data.get("modifiers"), list) and isinstance(data.get("scan_code"), int):
                cfg["modifiers"] = [m.lower() for m in data["modifiers"]]
                cfg["scan_code"] = data["scan_code"]
                cfg["key_name"] = str(data.get("key_name", "^"))
            if data.get("theme") in THEMES:
                cfg["theme"] = data["theme"]
        except Exception:
            logger.exception("Failed to load config, using defaults")
    return cfg


def save_config(cfg):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        logger.exception("Failed to save config")


# --- Explicit 64-bit Safe ctypes Signatures ---
HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

user32.GetForegroundWindow.restype = wt.HWND
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.SetForegroundWindow.restype = wt.BOOL
user32.BringWindowToTop.argtypes = [wt.HWND]
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.IsIconic.argtypes = [wt.HWND]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]
user32.AttachThreadInput.restype = wt.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wt.HINSTANCE, wt.DWORD]
user32.SetWindowsHookExW.restype = wt.HHOOK
user32.CallNextHookEx.argtypes = [wt.HHOOK, ctypes.c_int, wt.WPARAM, wt.LPARAM]
user32.CallNextHookEx.restype = ctypes.c_ssize_t
user32.UnhookWindowsHookEx.argtypes = [wt.HHOOK]
user32.UnhookWindowsHookEx.restype = wt.BOOL
user32.GetKeyNameTextW.argtypes = [wt.LONG, wt.LPWSTR, ctypes.c_int]
user32.GetKeyNameTextW.restype = ctypes.c_int
user32.ToUnicode.argtypes = [
    wt.UINT,
    wt.UINT,
    ctypes.POINTER(ctypes.c_ubyte),
    wt.LPWSTR,
    ctypes.c_int,
    wt.UINT,
]
user32.ToUnicode.restype = ctypes.c_int

user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
user32.CreateWindowExW.argtypes = [
    wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID,
]
user32.CreateWindowExW.restype = wt.HWND
user32.DestroyWindow.argtypes = [wt.HWND]
user32.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
user32.RegisterWindowMessageW.restype = wt.UINT
user32.CreatePopupMenu.restype = wt.HMENU
user32.AppendMenuW.argtypes = [wt.HMENU, wt.UINT, wt.UINT, wt.LPCWSTR]
user32.SetMenuDefaultItem.argtypes = [wt.HMENU, wt.UINT, wt.UINT]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
user32.TrackPopupMenu.argtypes = [wt.HMENU, wt.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, wt.LPVOID]
user32.TrackPopupMenu.restype = wt.BOOL
user32.DestroyMenu.argtypes = [wt.HMENU]
user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.CreateIconIndirect.restype = wt.HICON
user32.DestroyIcon.argtypes = [wt.HICON]

gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, wt.UINT, wt.UINT, wt.LPVOID]
gdi32.CreateBitmap.restype = wt.HBITMAP
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]

kernel32.GetCurrentThreadId.restype = wt.DWORD
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = wt.HINSTANCE
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.GetLastError.restype = wt.DWORD

# Constants
WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
LLKHF_EXTENDED = 0x01

NIM_ADD = 0x00000000
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

MF_STRING = 0x0000
MF_SEPARATOR = 0x0800
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100

MENU_OPEN = 1001
MENU_SETTINGS = 1002
MENU_QUIT = 1003

VK_BACK = 0x08
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_UP = 0x26
VK_DOWN = 0x28
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_OEM_COMMA = 0xBC

MODIFIER_VKS = {
    VK_SHIFT, VK_LSHIFT, VK_RSHIFT,
    VK_CONTROL, VK_LCONTROL, VK_RCONTROL,
    VK_MENU, VK_LMENU, VK_RMENU,
    VK_LWIN, VK_RWIN,
}

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
DWMWA_CLOAKED = 14
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_BORDER_COLOR = 34
DWMWCP_ROUND = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SW_RESTORE = 9
MAX_ROWS = 15

PID_NAME_CACHE = {}


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wt.DWORD),
        ("scanCode", wt.DWORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class ACCENT_POLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint),
        ("AnimationId", ctypes.c_int),
    ]


class WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.POINTER(ACCENT_POLICY)),
        ("SizeOfData", ctypes.c_size_t),
    ]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.UINT),
        ("style", wt.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wt.HINSTANCE),
        ("hIcon", wt.HICON),
        ("hCursor", wt.HANDLE),
        ("hbrBackground", wt.HBRUSH),
        ("lpszMenuName", wt.LPCWSTR),
        ("lpszClassName", wt.LPCWSTR),
        ("hIconSm", wt.HICON),
    ]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD),
        ("hWnd", wt.HWND),
        ("uID", wt.UINT),
        ("uFlags", wt.UINT),
        ("uCallbackMessage", wt.UINT),
        ("hIcon", wt.HICON),
        ("szTip", wt.WCHAR * 128),
        ("dwState", wt.DWORD),
        ("dwStateMask", wt.DWORD),
        ("szInfo", wt.WCHAR * 256),
        ("uTimeoutOrVersion", wt.UINT),
        ("szInfoTitle", wt.WCHAR * 64),
        ("dwInfoFlags", wt.DWORD),
        ("guidItem", ctypes.c_byte * 16),
        ("hBalloonIcon", wt.HICON),
    ]


class ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wt.BOOL),
        ("xHotspot", wt.DWORD),
        ("yHotspot", wt.DWORD),
        ("hbmMask", wt.HBITMAP),
        ("hbmColor", wt.HBITMAP),
    ]


user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = wt.ATOM
user32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wt.BOOL


def create_tray_hicon():
    """Generate a crisp 32x32 Liquid Glass switcher icon in memory."""
    w, h = 32, 32
    pixels = (ctypes.c_uint32 * (w * h))()

    col_transparent = 0x00000000
    col_rim = 0xFF6E7A8A
    col_bg = 0xFF1A1E24
    col_cyan = 0xFF64D2FF
    col_white = 0xFFF5F7FA

    cx, cy = 15.5, 15.5
    half_box = 14.0
    radius = 6.0

    for y in range(h):
        for x in range(w):
            dx = max(abs(x - cx) - (half_box - radius), 0.0)
            dy = max(abs(y - cy) - (half_box - radius), 0.0)
            dist = math.hypot(dx, dy)

            if dist > radius + 0.4:
                c = col_transparent
            elif dist >= radius - 1.1:
                c = col_rim
            else:
                c = col_bg
                if 9 <= y <= 13 and 8 <= x <= 23:
                    c = col_cyan
                elif 18 <= y <= 22 and 8 <= x <= 19:
                    c = col_white

            pixels[y * w + x] = c

    mask_buf = (ctypes.c_ubyte * (4 * h))()
    hbm_color = gdi32.CreateBitmap(w, h, 1, 32, pixels)
    hbm_mask = gdi32.CreateBitmap(w, h, 1, 1, mask_buf)

    ii = ICONINFO()
    ii.fIcon = True
    ii.xHotspot = 0
    ii.yHotspot = 0
    ii.hbmMask = hbm_mask
    ii.hbmColor = hbm_color

    hicon = user32.CreateIconIndirect(ctypes.byref(ii))
    gdi32.DeleteObject(hbm_color)
    gdi32.DeleteObject(hbm_mask)
    return hicon


class SystemTrayIcon:
    """Native Windows notification-area (system tray) icon."""

    def __init__(self, app):
        self.app = app
        self.hinstance = kernel32.GetModuleHandleW(None)
        self.hicon = create_tray_hicon()
        self.hwnd = None
        self.added = False
        self.wm_taskbar_created = user32.RegisterWindowMessageW("TaskbarCreated")

        self._wnd_proc = WNDPROC(self._window_proc)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wnd_proc
        wc.hInstance = self.hinstance
        wc.lpszClassName = "QuickSwitchTrayWindowClass"
        user32.RegisterClassExW(ctypes.byref(wc))

        self.hwnd = user32.CreateWindowExW(
            0, "QuickSwitchTrayWindowClass", "QuickSwitchTray",
            0, 0, 0, 0, 0, None, None, self.hinstance, None
        )
        self.add_icon()

    def _build_nid(self):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = self.hicon
        hk = format_hotkey(self.app.config["modifiers"], self.app.config["key_name"])
        nid.szTip = f"Quick Switch ({hk})"[:127]
        return nid

    def add_icon(self):
        if not self.hwnd:
            return
        nid = self._build_nid()
        self.added = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
        if self.added:
            logger.info("System tray icon added")
        else:
            logger.warning("Failed to add system tray icon (WinError=%s)", kernel32.GetLastError())

    def remove_icon(self):
        if self.hwnd and self.added:
            nid = self._build_nid()
            shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
            self.added = False
        if self.hicon:
            user32.DestroyIcon(self.hicon)
            self.hicon = None
        if self.hwnd:
            user32.DestroyWindow(self.hwnd)
            self.hwnd = None

    def show_context_menu(self):
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, MF_STRING, MENU_OPEN, "Switch App")
        user32.AppendMenuW(menu, MF_STRING, MENU_SETTINGS, "Settings...")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(menu, MF_STRING, MENU_QUIT, "Quit")
        user32.SetMenuDefaultItem(menu, MENU_OPEN, False)

        pt = wt.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(
            menu, TPM_RIGHTBUTTON | TPM_RETURNCMD, pt.x, pt.y, 0, self.hwnd, None
        )
        user32.PostMessageW(self.hwnd, 0, 0, 0)
        user32.DestroyMenu(menu)

        if cmd == MENU_OPEN:
            self.app.after(10, self.app.show)
        elif cmd == MENU_SETTINGS:
            self.app.after(10, self.app.open_settings)
        elif cmd == MENU_QUIT:
            self.app.after(10, self.app.quit_app)

    def _window_proc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == self.wm_taskbar_created and self.wm_taskbar_created != 0:
                self.add_icon()
                return 0
            if msg == WM_TRAYICON:
                event = lparam & 0xFFFF
                if event == WM_LBUTTONUP:
                    if time.perf_counter() - self.app.last_hide_time > 0.25:
                        if self.app.is_open:
                            self.app.hide("tray_click")
                        else:
                            self.app.show()
                    return 0
                elif event == WM_RBUTTONUP:
                    self.show_context_menu()
                    return 0
        except Exception:
            logger.exception("Error in tray window procedure")

        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def apply_window_theme(hwnd, theme):
    corner_pref = ctypes.c_int(DWMWCP_ROUND)
    dwmapi.DwmSetWindowAttribute(
        hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(corner_pref), ctypes.sizeof(corner_pref)
    )

    rim_color = ctypes.c_uint(theme["rim"])
    dwmapi.DwmSetWindowAttribute(
        hwnd, DWMWA_BORDER_COLOR, ctypes.byref(rim_color), ctypes.sizeof(rim_color)
    )

    accent = ACCENT_POLICY()
    accent.AccentState = 3 if theme["blur"] else 0
    accent.AccentFlags = 2
    accent.GradientColor = theme["tint"]

    data = WINDOWCOMPOSITIONATTRIBDATA()
    data.Attribute = 19
    data.Data = ctypes.pointer(accent)
    data.SizeOfData = ctypes.sizeof(accent)
    user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))


def force_focus_hwnd(target_hwnd):
    fg_hwnd = user32.GetForegroundWindow()
    fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, None) if fg_hwnd else 0
    cur_thread = kernel32.GetCurrentThreadId()

    attached = False
    if fg_thread and fg_thread != cur_thread:
        attached = bool(user32.AttachThreadInput(fg_thread, cur_thread, True))

    user32.BringWindowToTop(target_hwnd)
    user32.SetForegroundWindow(target_hwnd)

    if attached:
        user32.AttachThreadInput(fg_thread, cur_thread, False)


def get_pressed_modifiers():
    mods = []
    if user32.GetAsyncKeyState(VK_CONTROL) & 0x8000:
        mods.append("ctrl")
    if user32.GetAsyncKeyState(VK_MENU) & 0x8000:
        mods.append("alt")
    if user32.GetAsyncKeyState(VK_SHIFT) & 0x8000:
        mods.append("shift")
    if (user32.GetAsyncKeyState(VK_LWIN) & 0x8000) or (user32.GetAsyncKeyState(VK_RWIN) & 0x8000):
        mods.append("win")
    return mods


def format_hotkey(modifiers, key_name):
    labels = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win"}
    parts = [labels[m] for m in ("ctrl", "alt", "shift", "win") if m in modifiers]
    if key_name:
        parts.append(key_name)
    return " + ".join(parts) if parts else "None"


def get_physical_key_name(scan_code, flags, vk_code):
    lparam = (scan_code & 0xFF) << 16
    if flags & LLKHF_EXTENDED:
        lparam |= 1 << 24
    buf = ctypes.create_unicode_buffer(32)
    if user32.GetKeyNameTextW(lparam, buf, 32) > 0 and buf.value.strip():
        return buf.value.strip().upper()
    if 32 <= vk_code <= 126:
        return chr(vk_code).upper()
    return f"Key({scan_code})"


def get_app_name(pid_val, fallback_title):
    if pid_val in PID_NAME_CACHE:
        return PID_NAME_CACHE[pid_val]

    app_name = fallback_title
    h_proc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid_val)
    if h_proc:
        exe_buf = ctypes.create_unicode_buffer(260)
        size = wt.DWORD(260)
        if kernel32.QueryFullProcessImageNameW(h_proc, 0, exe_buf, ctypes.byref(size)):
            base = os.path.splitext(os.path.basename(exe_buf.value))[0]
            if base:
                app_name = base[0].upper() + base[1:]
                PID_NAME_CACHE[pid_val] = app_name
        kernel32.CloseHandle(h_proc)

    return app_name


def get_open_apps():
    apps = []
    own_pid = os.getpid()

    def enum_cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True

        cloaked = wt.DWORD(0)
        dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
        if cloaked.value != 0:
            return True

        ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if (ex_style & WS_EX_TOOLWINDOW) and not (ex_style & WS_EX_APPWINDOW):
            return True

        length = user32.GetWindowTextLengthW(hwnd)
        if length == 0:
            return True

        title_buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title_buf, length + 1)
        title = title_buf.value

        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == own_pid:
            return True

        apps.append({"hwnd": hwnd, "app": get_app_name(pid.value, title), "title": title})
        return True

    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    return apps


def focus_window(hwnd, label=""):
    logger.info("Switching to app=%r (hwnd=%s)", label, hwnd)
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    force_focus_hwnd(hwnd)


def vk_to_char(vk_code, scan_code):
    key_state = (ctypes.c_ubyte * 256)()
    if user32.GetAsyncKeyState(VK_SHIFT) & 0x8000:
        key_state[VK_SHIFT] = 0x80

    buf = ctypes.create_unicode_buffer(8)
    res = user32.ToUnicode(vk_code, scan_code, key_state, buf, 8, 4)
    if res == 1 and buf.value and buf.value.isprintable():
        return buf.value
    return ""


class SettingsDialog(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.recording = False
        self.theme_buttons = {}

        t = self.app.theme
        self.configure(bg=t["bg"])
        self.attributes("-alpha", t["alpha"])

        self.sheen = tk.Frame(self, bg=t["sheen"], height=1)
        self.sheen.pack(fill="x")

        self.container = tk.Frame(self, bg=t["bg"], padx=20, pady=18)
        self.container.pack(fill="both", expand=True)

        top_row = tk.Frame(self.container, bg=t["bg"])
        top_row.pack(fill="x", pady=(0, 12))

        self.title_lbl = tk.Label(
            top_row,
            text="Quick Switch Settings",
            font=("Segoe UI Variable Display", 12, "bold"),
            fg=t["text"],
            bg=t["bg"],
        )
        self.title_lbl.pack(side="left")

        self.close_x = tk.Label(
            top_row,
            text="✕",
            font=("Segoe UI", 10, "bold"),
            fg=t["muted"],
            bg=t["bg"],
            cursor="hand2",
            padx=6,
        )
        self.close_x.pack(side="right")
        self.close_x.bind("<Button-1>", lambda e: self.close_dialog())

        self.div1 = tk.Frame(self.container, bg=t["divider"], height=1)
        self.div1.pack(fill="x", pady=(0, 12))

        self.hk_sec_lbl = tk.Label(
            self.container,
            text="ACTIVATION SHORTCUT",
            font=("Segoe UI", 8, "bold"),
            fg=t["muted"],
            bg=t["bg"],
            anchor="w",
        )
        self.hk_sec_lbl.pack(fill="x", pady=(0, 6))

        hk_row = tk.Frame(self.container, bg=t["bg"])
        hk_row.pack(fill="x", pady=(0, 6))

        self.hk_rim = tk.Frame(hk_row, bg=t["pill_border"], padx=1, pady=1)
        self.hk_rim.pack(side="left", fill="x", expand=True)

        self.hk_display = tk.Label(
            self.hk_rim,
            text=format_hotkey(self.app.config["modifiers"], self.app.config["key_name"]),
            font=("Consolas", 11, "bold"),
            fg=t["accent"],
            bg=t["badge_bg"],
            pady=7,
            padx=12,
        )
        self.hk_display.pack(fill="x")

        self.rec_btn = tk.Label(
            hk_row,
            text="Record Shortcut",
            font=("Segoe UI", 9, "bold"),
            fg=t["text"],
            bg=t["btn_bg"],
            padx=12,
            pady=8,
            cursor="hand2",
        )
        self.rec_btn.pack(side="left", padx=(8, 0))
        self.rec_btn.bind("<Button-1>", lambda e: self.toggle_recording())

        self.reset_btn = tk.Label(
            hk_row,
            text="Reset",
            font=("Segoe UI", 9),
            fg=t["muted"],
            bg=t["btn_bg"],
            padx=10,
            pady=8,
            cursor="hand2",
        )
        self.reset_btn.pack(side="left", padx=(6, 0))
        self.reset_btn.bind("<Button-1>", lambda e: self.reset_hotkey())

        self.hk_hint = tk.Label(
            self.container,
            text="Combine Ctrl, Alt, Shift, or Win with any key.",
            font=("Segoe UI", 8),
            fg=t["muted"],
            bg=t["bg"],
            anchor="w",
        )
        self.hk_hint.pack(fill="x", pady=(0, 14))

        self.div2 = tk.Frame(self.container, bg=t["divider"], height=1)
        self.div2.pack(fill="x", pady=(0, 12))

        self.th_sec_lbl = tk.Label(
            self.container,
            text="DESIGN THEME",
            font=("Segoe UI", 8, "bold"),
            fg=t["muted"],
            bg=t["bg"],
            anchor="w",
        )
        self.th_sec_lbl.pack(fill="x", pady=(0, 8))

        grid = tk.Frame(self.container, bg=t["bg"])
        grid.pack(fill="x", pady=(0, 14))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        for i, name in enumerate(THEMES.keys()):
            r, c = divmod(i, 2)
            rim = tk.Frame(grid, bg=t["pill_border"], padx=1, pady=1)
            rim.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else 4, 4 if c == 0 else 0), pady=4)
            btn = tk.Label(
                rim,
                text=name,
                font=("Segoe UI", 10, "bold"),
                fg=t["text"],
                bg=t["btn_bg"],
                pady=8,
                cursor="hand2",
            )
            btn.pack(fill="x")
            btn.bind("<Button-1>", lambda e, theme_name=name: self.select_theme(theme_name))
            self.theme_buttons[name] = (rim, btn)

        self.grid_frame = grid

        bottom_row = tk.Frame(self.container, bg=t["bg"])
        bottom_row.pack(fill="x")
        self.bottom_row = bottom_row

        self.done_btn = tk.Label(
            bottom_row,
            text="Done",
            font=("Segoe UI", 10, "bold"),
            fg=t["accent"],
            bg=t["btn_bg"],
            padx=18,
            pady=6,
            cursor="hand2",
        )
        self.done_btn.pack(side="right")
        self.done_btn.bind("<Button-1>", lambda e: self.close_dialog())

        self.update_idletasks()
        self.hwnd = int(self.wm_frame(), 16)
        self.refresh_style()

        w, h = 420, self.winfo_reqheight()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 3
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.lift()
        force_focus_hwnd(self.hwnd)
        self.focus_force()

    def toggle_recording(self):
        self.recording = not self.recording
        t = self.app.theme
        if self.recording:
            self.hk_display.config(text="Press keys now...", fg=t["accent"])
            self.rec_btn.config(text="Cancel", fg=t["accent"])
            self.hk_hint.config(text="Hold Ctrl / Alt / Shift / Win + press your trigger key (Esc to cancel).")
        else:
            self.hk_display.config(
                text=format_hotkey(self.app.config["modifiers"], self.app.config["key_name"]),
                fg=t["accent"],
            )
            self.rec_btn.config(text="Record Shortcut", fg=t["text"])
            self.hk_hint.config(text="Combine Ctrl, Alt, Shift, or Win with any key.")

    def on_record_progress(self, mods):
        if self.recording:
            text = format_hotkey(mods, "...") if mods else "Press keys now..."
            self.hk_display.config(text=text)

    def on_record_complete(self, modifiers, scan_code, key_name):
        self.recording = False
        self.app.update_hotkey(modifiers, scan_code, key_name)
        t = self.app.theme
        self.hk_display.config(text=format_hotkey(modifiers, key_name), fg=t["accent"])
        self.rec_btn.config(text="Record Shortcut", fg=t["text"])
        self.hk_hint.config(text="Saved! Your new shortcut is active immediately.")

    def reset_hotkey(self):
        self.recording = False
        self.app.update_hotkey(
            DEFAULT_CONFIG["modifiers"],
            DEFAULT_CONFIG["scan_code"],
            DEFAULT_CONFIG["key_name"],
        )
        t = self.app.theme
        self.hk_display.config(
            text=format_hotkey(DEFAULT_CONFIG["modifiers"], DEFAULT_CONFIG["key_name"]), fg=t["accent"]
        )
        self.rec_btn.config(text="Record Shortcut", fg=t["text"])
        self.hk_hint.config(text="Reset to default shortcut (Alt + ^).")

    def select_theme(self, theme_name):
        self.app.apply_theme_by_name(theme_name)
        self.refresh_style()

    def refresh_style(self):
        t = self.app.theme
        active_name = self.app.config["theme"]

        self.configure(bg=t["bg"])
        self.attributes("-alpha", t["alpha"])
        apply_window_theme(self.hwnd, t)

        self.sheen.config(bg=t["sheen"])
        self.container.config(bg=t["bg"])
        self.title_lbl.master.config(bg=t["bg"])
        self.title_lbl.config(bg=t["bg"], fg=t["text"])
        self.close_x.config(bg=t["bg"], fg=t["muted"])
        self.div1.config(bg=t["divider"])
        self.div2.config(bg=t["divider"])
        self.hk_sec_lbl.config(bg=t["bg"], fg=t["muted"])
        self.hk_rim.master.config(bg=t["bg"])
        self.hk_rim.config(bg=t["pill_border"])
        self.hk_display.config(bg=t["badge_bg"], fg=t["accent"])
        self.rec_btn.config(bg=t["btn_bg"], fg=t["accent"] if self.recording else t["text"])
        self.reset_btn.config(bg=t["btn_bg"], fg=t["muted"])
        self.hk_hint.config(bg=t["bg"], fg=t["muted"])
        self.th_sec_lbl.config(bg=t["bg"], fg=t["muted"])
        self.grid_frame.config(bg=t["bg"])
        self.bottom_row.config(bg=t["bg"])
        self.done_btn.config(bg=t["btn_bg"], fg=t["accent"])

        for name, (rim, btn) in self.theme_buttons.items():
            is_active = name == active_name
            rim.config(bg=t["accent"] if is_active else t["pill_border"])
            btn.config(
                bg=t["pill_active"] if is_active else t["btn_bg"],
                fg=t["accent"] if is_active else t["text"],
            )

    def close_dialog(self):
        self.recording = False
        self.app.settings_dialog = None
        self.destroy()


class QuickSwitcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.theme = THEMES[self.config["theme"]]

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", self.theme["alpha"])
        self.configure(bg=self.theme["bg"])

        self.is_open = False
        self.last_hide_time = 0.0
        self.hotkey_held = False
        self.query = ""
        self.all_apps = []
        self.filtered = []
        self.selected_idx = 0
        self.hook_id = None
        self.settings_dialog = None
        self.tray = None

        self.sheen = tk.Frame(self, bg=self.theme["sheen"], height=1)
        self.sheen.pack(fill="x")

        self.container = tk.Frame(self, bg=self.theme["bg"], padx=16, pady=14)
        self.container.pack(fill="both", expand=True)

        self.header_row = tk.Frame(self.container, bg=self.theme["bg"])
        self.header_row.pack(fill="x", pady=(0, 10))

        self.header = tk.Label(
            self.header_row,
            text="⌕  Switch App",
            font=("Segoe UI Variable Display", 11, "bold"),
            fg=self.theme["text"],
            bg=self.theme["bg"],
            anchor="w",
        )
        self.header.pack(side="left")

        self.gear_btn = tk.Label(
            self.header_row,
            text="⚙",
            font=("Segoe UI", 11),
            fg=self.theme["muted"],
            bg=self.theme["bg"],
            cursor="hand2",
            padx=6,
        )
        self.gear_btn.pack(side="right", padx=(8, 0))
        self.gear_btn.bind("<Button-1>", lambda e: self.open_settings())

        self.hint = tk.Label(
            self.header_row,
            text="press first letter",
            font=("Segoe UI", 9),
            fg=self.theme["muted"],
            bg=self.theme["bg"],
            anchor="e",
        )
        self.hint.pack(side="right")

        self.divider = tk.Frame(self.container, bg=self.theme["divider"], height=1)
        self.divider.pack(fill="x", pady=(0, 8))

        self.list_frame = tk.Frame(self.container, bg=self.theme["bg"])
        self.list_frame.pack(fill="both", expand=True)

        self.empty_label = tk.Label(
            self.list_frame,
            text="No matching open apps",
            font=("Segoe UI", 10),
            fg=self.theme["muted"],
            bg=self.theme["bg"],
            pady=8,
        )

        self.rows = []
        for _ in range(MAX_ROWS):
            outer = tk.Frame(self.list_frame, bg=self.theme["bg"], padx=1, pady=1)
            row = tk.Frame(outer, bg=self.theme["bg"], padx=10, pady=6)
            row.pack(fill="x")

            lbl_match = tk.Label(row, font=("Segoe UI", 11, "bold"), fg=self.theme["accent"], bg=self.theme["bg"])
            lbl_match.pack(side="left")

            lbl_rest = tk.Label(row, font=("Segoe UI", 11), fg=self.theme["text"], bg=self.theme["bg"])
            lbl_rest.pack(side="left")

            badge_rim = tk.Frame(row, bg=self.theme["pill_border"], padx=1, pady=1)
            badge_rim.pack(side="right", padx=(10, 0))
            lbl_badge = tk.Label(badge_rim, font=("Consolas", 9, "bold"), fg=self.theme["muted"], bg=self.theme["badge_bg"])
            lbl_badge.pack()

            lbl_title = tk.Label(row, font=("Segoe UI", 9), fg=self.theme["muted"], bg=self.theme["bg"])
            lbl_title.pack(side="right")

            self.rows.append({
                "outer": outer,
                "row": row,
                "match": lbl_match,
                "rest": lbl_rest,
                "badge_rim": badge_rim,
                "badge": lbl_badge,
                "title": lbl_title,
            })

        self.bind("<FocusOut>", lambda e: self.hide("FocusOut"))

        self.update_idletasks()
        self.hwnd = int(self.wm_frame(), 16)
        apply_window_theme(self.hwnd, self.theme)
        self.withdraw()

        self._hook_proc = HOOKPROC(self._low_level_keyboard_proc)
        self.install_hook()
        self.tray = SystemTrayIcon(self)

    def apply_theme_by_name(self, theme_name):
        if theme_name not in THEMES:
            return
        self.config["theme"] = theme_name
        save_config(self.config)
        self.theme = THEMES[theme_name]
        t = self.theme

        self.configure(bg=t["bg"])
        self.attributes("-alpha", t["alpha"])
        apply_window_theme(self.hwnd, t)

        self.sheen.config(bg=t["sheen"])
        self.container.config(bg=t["bg"])
        self.header_row.config(bg=t["bg"])
        self.header.config(bg=t["bg"], fg=t["text"])
        self.gear_btn.config(bg=t["bg"], fg=t["muted"])
        self.hint.config(bg=t["bg"], fg=t["muted"])
        self.divider.config(bg=t["divider"])
        self.list_frame.config(bg=t["bg"])
        self.empty_label.config(bg=t["bg"], fg=t["muted"])
        logger.info("Theme changed to %r", theme_name)

    def update_hotkey(self, modifiers, scan_code, key_name):
        self.config["modifiers"] = modifiers
        self.config["scan_code"] = scan_code
        self.config["key_name"] = key_name
        save_config(self.config)
        if self.tray:
            self.tray.remove_icon()
            self.tray = SystemTrayIcon(self)
        logger.info("Hotkey updated to %s (scan_code=%s)", format_hotkey(modifiers, key_name), scan_code)

    def open_settings(self):
        self.hide("open_settings")
        if self.settings_dialog and self.settings_dialog.winfo_exists():
            self.settings_dialog.lift()
            force_focus_hwnd(self.settings_dialog.hwnd)
            return
        self.settings_dialog = SettingsDialog(self)

    def quit_app(self):
        logger.info("Quit requested from system tray")
        if self.tray:
            self.tray.remove_icon()
        if self.hook_id:
            user32.UnhookWindowsHookEx(self.hook_id)
            self.hook_id = None
        self.destroy()

    def report_callback_exception(self, exc, val, tb):
        logger.error("Tkinter callback error:\n%s", "".join(traceback.format_exception(exc, val, tb)))

    def install_hook(self):
        if self.hook_id:
            user32.UnhookWindowsHookEx(self.hook_id)
            self.hook_id = None
        self.hook_id = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._hook_proc, kernel32.GetModuleHandleW(None), 0
        )
        if not self.hook_id:
            logger.error("Failed to install keyboard hook! WinError=%s", kernel32.GetLastError())

    def _low_level_keyboard_proc(self, n_code, w_param, l_param):
        try:
            if n_code >= 0:
                kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                is_down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
                is_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
                vk = kb.vkCode

                if self.settings_dialog and self.settings_dialog.winfo_exists() and self.settings_dialog.recording:
                    mods = get_pressed_modifiers()
                    if vk in MODIFIER_VKS:
                        self.settings_dialog.on_record_progress(mods)
                        return user32.CallNextHookEx(self.hook_id, n_code, w_param, l_param)
                    if is_down:
                        if vk == VK_ESCAPE and not mods:
                            self.settings_dialog.toggle_recording()
                            return 1
                        if mods:
                            key_name = get_physical_key_name(kb.scanCode, kb.flags, vk)
                            self.settings_dialog.on_record_complete(mods, int(kb.scanCode), key_name)
                            return 1
                    return 1

                if is_up and (vk in MODIFIER_VKS or kb.scanCode == self.config["scan_code"]):
                    self.hotkey_held = False

                if kb.scanCode == self.config["scan_code"]:
                    if is_up and self.is_open:
                        return 1
                    if is_down:
                        pressed_mods = get_pressed_modifiers()
                        required_mods = self.config["modifiers"]
                        if set(pressed_mods) == set(required_mods):
                            if not self.hotkey_held:
                                self.hotkey_held = True
                                if self.is_open:
                                    self.hide("hotkey_toggle")
                                elif not (self.settings_dialog and self.settings_dialog.winfo_exists()):
                                    self.show()
                            return 1

                if self.is_open and is_down:
                    if vk == VK_ESCAPE:
                        self.hide("Escape")
                        return 1
                    elif vk == VK_OEM_COMMA and (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000):
                        self.open_settings()
                        return 1
                    elif vk == VK_BACK:
                        self.query = self.query[:-1]
                        self.update_list()
                        return 1
                    elif vk == VK_RETURN and self.filtered:
                        item = self.filtered[self.selected_idx]
                        self.hide("Return")
                        focus_window(item["hwnd"], item["app"])
                        return 1
                    elif vk == VK_DOWN and self.filtered:
                        self.selected_idx = (self.selected_idx + 1) % len(self.filtered)
                        self.update_list()
                        return 1
                    elif vk == VK_UP and self.filtered:
                        self.selected_idx = (self.selected_idx - 1) % len(self.filtered)
                        self.update_list()
                        return 1
                    else:
                        ch = vk_to_char(vk, kb.scanCode)
                        if ch:
                            self.handle_char(ch)
                            return 1
        except Exception:
            logger.exception("Error inside keyboard hook callback")

        return user32.CallNextHookEx(self.hook_id, n_code, w_param, l_param)

    def show(self):
        t0 = time.perf_counter()
        self.is_open = True
        self.all_apps = get_open_apps()
        self.query = ""
        self.selected_idx = 0
        self.update_list()
        self.update_idletasks()

        w, h = max(390, self.winfo_reqwidth()), self.winfo_reqheight()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 3
        self.geometry(f"{w}x{h}+{x}+{y}")

        self.deiconify()
        self.lift()
        force_focus_hwnd(self.hwnd)
        self.focus_force()

        elapsed_ms = (time.perf_counter() - t0) * 1000
        logger.info("Popup shown in %.1fms | apps=%s", elapsed_ms, [a["app"] for a in self.all_apps])

    def hide(self, reason=""):
        if self.is_open:
            logger.info("Popup hidden (reason=%s)", reason)
            self.last_hide_time = time.perf_counter()
        self.is_open = False
        self.withdraw()

    def handle_char(self, ch):
        next_query = self.query + ch
        matches = [a for a in self.all_apps if a["app"].lower().startswith(next_query.lower())]

        if len(matches) == 1:
            self.hide("auto_match")
            focus_window(matches[0]["hwnd"], matches[0]["app"])
        elif len(matches) > 1:
            self.query = next_query
            self.update_list()

    def update_list(self):
        t = self.theme
        q = self.query.lower()
        self.filtered = [a for a in self.all_apps if a["app"].lower().startswith(q)]
        self.selected_idx = min(self.selected_idx, max(0, len(self.filtered) - 1))

        if self.query:
            self.header.config(text=f"⌕  {self.query.upper()}", fg=t["accent"])
            self.hint.config(text=f"{len(self.filtered)} match{'es' if len(self.filtered) != 1 else ''}")
        else:
            self.header.config(text="⌕  Switch App", fg=t["text"])
            self.hint.config(text="press first letter")

        if not self.filtered:
            for r in self.rows:
                r["outer"].pack_forget()
            self.empty_label.pack(fill="x")
            return

        self.empty_label.pack_forget()
        visible = self.filtered[:MAX_ROWS]

        for idx, r in enumerate(self.rows):
            if idx >= len(visible):
                r["outer"].pack_forget()
                continue

            item = visible[idx]
            is_sel = idx == self.selected_idx
            rim = t["pill_border"] if is_sel else t["bg"]
            fill = t["pill_active"] if is_sel else t["bg"]

            app_name = item["app"]
            match_len = max(1, len(self.query))
            key_hint = app_name[: len(self.query) + 1].upper()
            short_title = (item["title"][:24] + "…") if len(item["title"]) > 24 else item["title"]

            r["outer"].config(bg=rim)
            r["row"].config(bg=fill)
            r["match"].config(text=app_name[:match_len], fg=t["accent"], bg=fill)
            r["rest"].config(
                text=app_name[match_len:],
                font=("Segoe UI", 11, "bold" if is_sel else "normal"),
                fg=t["text"],
                bg=fill,
            )
            r["badge_rim"].config(bg=t["pill_border"])
            r["badge"].config(
                text=f" {key_hint} ",
                fg=t["accent"] if is_sel else t["muted"],
                bg=t["badge_bg"],
            )
            r["title"].config(
                text=short_title if short_title.lower() != app_name.lower() else "",
                fg=t["muted"],
                bg=fill,
            )
            r["outer"].pack(fill="x", pady=3)


if __name__ == "__main__":
    logger.info("=== Quick Switcher starting (PID=%s) | DataDir=%s ===", os.getpid(), DATA_DIR)
    app = QuickSwitcher()

    def keep_alive():
        if app.winfo_exists():
            app.after(200, keep_alive)

    def refresh_hook():
        if app.winfo_exists():
            if not app.is_open and not (app.settings_dialog and app.settings_dialog.winfo_exists()):
                app.install_hook()
            app.after(30000, refresh_hook)

    keep_alive()
    app.after(30000, refresh_hook)
    print(f"Quick Switcher running! Data saved in: {DATA_DIR}")
    try:
        app.mainloop()
    finally:
        if app.tray:
            app.tray.remove_icon()
        if app.hook_id:
            user32.UnhookWindowsHookEx(app.hook_id)
        logger.info("=== Quick Switcher stopped ===")