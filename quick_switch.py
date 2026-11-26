import ctypes
import ctypes.wintypes as wt
import os
import tkinter as tk

# --- Windows API & DWM Glass Setup ---
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
dwmapi = ctypes.windll.dwmapi

HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM)
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

# Explicit 64-bit safe ctypes signatures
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
user32.ToUnicode.argtypes = [
    wt.UINT,
    wt.UINT,
    ctypes.POINTER(ctypes.c_ubyte),
    wt.LPWSTR,
    ctypes.c_int,
    wt.UINT,
]
user32.ToUnicode.restype = ctypes.c_int

kernel32.GetCurrentThreadId.restype = wt.DWORD
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = wt.HINSTANCE
kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
kernel32.CloseHandle.argtypes = [wt.HANDLE]

# Windows Constants
WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
LLKHF_ALTDOWN = 0x20
LLKHF_UP = 0x80

VK_BACK = 0x08
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_MENU = 0x12
VK_ESCAPE = 0x1B
VK_UP = 0x26
VK_DOWN = 0x28
SCAN_CARET = 41  # Physical '^' key (above Tab)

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


def apply_liquid_glass(hwnd):
    """Apply Windows 11 rounded corners, specular border, and fast hardware blur."""
    corner_pref = ctypes.c_int(DWMWCP_ROUND)
    dwmapi.DwmSetWindowAttribute(
        hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(corner_pref), ctypes.sizeof(corner_pref)
    )

    rim_color = ctypes.c_uint(0x007A6E66)
    dwmapi.DwmSetWindowAttribute(
        hwnd, DWMWA_BORDER_COLOR, ctypes.byref(rim_color), ctypes.sizeof(rim_color)
    )

    accent = ACCENT_POLICY()
    accent.AccentState = 3  # ACCENT_ENABLE_BLURBEHIND (zero DWM show/resize lag)
    accent.AccentFlags = 2
    accent.GradientColor = 0xCC1E1B18

    data = WINDOWCOMPOSITIONATTRIBDATA()
    data.Attribute = 19  # WCA_ACCENT_POLICY
    data.Data = ctypes.pointer(accent)
    data.SizeOfData = ctypes.sizeof(accent)
    user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))


def force_focus_hwnd(target_hwnd):
    """Bring target window to front immediately without Windows focus delay."""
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


def get_app_name(pid_val, fallback_title):
    """Look up executable name with in-memory caching."""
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
    """Return a list of visible, open application windows."""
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


def focus_window(hwnd):
    """Restore if minimized and bring target window to the front."""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    force_focus_hwnd(hwnd)


def vk_to_char(vk_code, scan_code):
    """Translate a key press into a clean character, ignoring held Alt state."""
    key_state = (ctypes.c_ubyte * 256)()
    if user32.GetAsyncKeyState(VK_SHIFT) & 0x8000:
        key_state[VK_SHIFT] = 0x80

    buf = ctypes.create_unicode_buffer(8)
    res = user32.ToUnicode(vk_code, scan_code, key_state, buf, 8, 4)
    if res == 1 and buf.value and buf.value.isprintable():
        return buf.value
    return ""


# --- Liquid Glass Palette ---
BG_GLASS = "#181b1e"
PILL_ACTIVE = "#2a3038"
PILL_BORDER = "#4a5360"
SHEEN_TOP = "#5c6675"
TEXT_PRIMARY = "#f5f7fa"
TEXT_MUTED = "#8e96a4"
ACCENT_CYAN = "#64d2ff"
BADGE_BG = "#22262c"


class QuickSwitcher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.92)
        self.configure(bg=BG_GLASS)

        self.is_open = False
        self.caret_held = False
        self.query = ""
        self.all_apps = []
        self.filtered = []
        self.selected_idx = 0

        # Top glass light-refraction highlight line
        tk.Frame(self, bg=SHEEN_TOP, height=1).pack(fill="x")

        self.container = tk.Frame(self, bg=BG_GLASS, padx=16, pady=14)
        self.container.pack(fill="both", expand=True)

        header_row = tk.Frame(self.container, bg=BG_GLASS)
        header_row.pack(fill="x", pady=(0, 10))

        self.header = tk.Label(
            header_row,
            text="⌕  Switch App",
            font=("Segoe UI Variable Display", 11, "bold"),
            fg=TEXT_PRIMARY,
            bg=BG_GLASS,
            anchor="w",
        )
        self.header.pack(side="left")

        self.hint = tk.Label(
            header_row,
            text="press first letter",
            font=("Segoe UI", 9),
            fg=TEXT_MUTED,
            bg=BG_GLASS,
            anchor="e",
        )
        self.hint.pack(side="right")

        tk.Frame(self.container, bg="#2c313a", height=1).pack(fill="x", pady=(0, 8))

        self.list_frame = tk.Frame(self.container, bg=BG_GLASS)
        self.list_frame.pack(fill="both", expand=True)

        self.empty_label = tk.Label(
            self.list_frame,
            text="No matching open apps",
            font=("Segoe UI", 10),
            fg=TEXT_MUTED,
            bg=BG_GLASS,
            pady=8,
        )

        # Pre-allocate row widgets once for zero-latency updates
        self.rows = []
        for _ in range(MAX_ROWS):
            outer = tk.Frame(self.list_frame, bg=BG_GLASS, padx=1, pady=1)
            row = tk.Frame(outer, bg=BG_GLASS, padx=10, pady=6)
            row.pack(fill="x")

            lbl_match = tk.Label(row, font=("Segoe UI", 11, "bold"), fg=ACCENT_CYAN, bg=BG_GLASS)
            lbl_match.pack(side="left")

            lbl_rest = tk.Label(row, font=("Segoe UI", 11), fg=TEXT_PRIMARY, bg=BG_GLASS)
            lbl_rest.pack(side="left")

            badge_rim = tk.Frame(row, bg=PILL_BORDER, padx=1, pady=1)
            badge_rim.pack(side="right", padx=(10, 0))
            lbl_badge = tk.Label(badge_rim, font=("Consolas", 9, "bold"), fg=TEXT_MUTED, bg=BADGE_BG)
            lbl_badge.pack()

            lbl_title = tk.Label(row, font=("Segoe UI", 9), fg=TEXT_MUTED, bg=BG_GLASS)
            lbl_title.pack(side="right")

            self.rows.append({
                "outer": outer,
                "row": row,
                "match": lbl_match,
                "rest": lbl_rest,
                "badge": lbl_badge,
                "title": lbl_title,
            })

        self.bind("<FocusOut>", lambda e: self.hide())

        # Initialize glass effect once up front
        self.update_idletasks()
        self.hwnd = int(self.wm_frame(), 16)
        apply_liquid_glass(self.hwnd)
        self.withdraw()

        # Install 0ms main-thread low-level keyboard hook
        self._hook_proc = HOOKPROC(self._low_level_keyboard_proc)
        self.hook_id = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL, self._hook_proc, kernel32.GetModuleHandleW(None), 0
        )

    def _low_level_keyboard_proc(self, n_code, w_param, l_param):
        if n_code >= 0:
            kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            is_down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
            is_up = w_param in (WM_KEYUP, WM_SYSKEYUP)

            if kb.scanCode == SCAN_CARET:
                if is_up:
                    self.caret_held = False
                    if self.is_open:
                        return 1
                elif is_down:
                    alt_down = bool(kb.flags & LLKHF_ALTDOWN) or bool(user32.GetAsyncKeyState(VK_MENU) & 0x8000)
                    if alt_down:
                        if not self.caret_held:
                            self.caret_held = True
                            if self.is_open:
                                self.hide()
                            else:
                                self.show()
                        return 1

            if self.is_open and is_down:
                vk = kb.vkCode
                if vk == VK_ESCAPE:
                    self.hide()
                    return 1
                elif vk == VK_BACK:
                    self.query = self.query[:-1]
                    self.update_list()
                    return 1
                elif vk == VK_RETURN and self.filtered:
                    target = self.filtered[self.selected_idx]["hwnd"]
                    self.hide()
                    focus_window(target)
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

        return user32.CallNextHookEx(self.hook_id, n_code, w_param, l_param)

    def show(self):
        # Set active immediately so keystrokes typed 1ms later are already captured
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

    def hide(self):
        self.is_open = False
        self.withdraw()

    def handle_char(self, ch):
        next_query = self.query + ch
        matches = [a for a in self.all_apps if a["app"].lower().startswith(next_query.lower())]

        if len(matches) == 1:
            self.hide()
            focus_window(matches[0]["hwnd"])
        elif len(matches) > 1:
            self.query = next_query
            self.update_list()

    def update_list(self):
        q = self.query.lower()
        self.filtered = [a for a in self.all_apps if a["app"].lower().startswith(q)]
        self.selected_idx = min(self.selected_idx, max(0, len(self.filtered) - 1))

        if self.query:
            self.header.config(text=f"⌕  {self.query.upper()}", fg=ACCENT_CYAN)
            self.hint.config(text=f"{len(self.filtered)} match{'es' if len(self.filtered) != 1 else ''}")
        else:
            self.header.config(text="⌕  Switch App", fg=TEXT_PRIMARY)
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
            rim = PILL_BORDER if is_sel else BG_GLASS
            fill = PILL_ACTIVE if is_sel else BG_GLASS

            app_name = item["app"]
            match_len = max(1, len(self.query))
            key_hint = app_name[: len(self.query) + 1].upper()
            short_title = (item["title"][:24] + "…") if len(item["title"]) > 24 else item["title"]

            r["outer"].config(bg=rim)
            r["row"].config(bg=fill)
            r["match"].config(text=app_name[:match_len], bg=fill)
            r["rest"].config(
                text=app_name[match_len:],
                font=("Segoe UI", 11, "bold" if is_sel else "normal"),
                bg=fill,
            )
            r["badge"].config(text=f" {key_hint} ", fg=ACCENT_CYAN if is_sel else TEXT_MUTED)
            r["title"].config(
                text=short_title if short_title.lower() != app_name.lower() else "",
                bg=fill,
            )
            r["outer"].pack(fill="x", pady=3)


if __name__ == "__main__":
    app = QuickSwitcher()

    def keep_alive():
        app.after(200, keep_alive)

    keep_alive()
    print("Quick Switcher running (0ms hook)! Press Alt + ^ to open. Press Ctrl+C to quit.")
    try:
        app.mainloop()
    finally:
        if app.hook_id:
            user32.UnhookWindowsHookEx(app.hook_id)