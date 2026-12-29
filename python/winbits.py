"""Exile Build Buddy - Windows extras: global hotkeys, tray icon, click-through.

Everything here is optional. If a call fails, the feature is switched off,
the reason is kept in `errors`, and the overlay keeps working.
These only control the overlay's own windows; nothing is sent to the game.
"""
import os
import queue
import threading
import traceback
import ctypes

IS_WIN = os.name == "nt"
events = queue.Queue()        # ("hotkey", name) / ("tray", "toggle") / ("menu", name)
errors = []

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
NAMED_KEYS = {"space": 0x20, "tab": 0x09, "home": 0x24, "end": 0x23, "insert": 0x2D,
              "delete": 0x2E, "pageup": 0x21, "pagedown": 0x22, "pause": 0x13}


def parse_hotkey(text):
    """'ctrl+alt+b' -> (modifiers, virtual key) or None."""
    mods, key = 0, None
    for part in (text or "").replace("-", "+").split("+"):
        p = part.strip().lower()
        if not p:
            continue
        if p in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif p == "alt":
            mods |= MOD_ALT
        elif p == "shift":
            mods |= MOD_SHIFT
        elif p in ("win", "windows"):
            mods |= MOD_WIN
        else:
            key = p
    if not key or not mods:
        return None
    if len(key) == 1 and key.isalnum():
        return mods, ord(key.upper())
    if key in NAMED_KEYS:
        return mods, NAMED_KEYS[key]
    if key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        return mods, 0x6F + int(key[1:])
    return None


def _err(what):
    errors.append(what + "\n" + traceback.format_exc())


if IS_WIN:
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    shell32 = ctypes.windll.shell32
    kernel32 = ctypes.windll.kernel32
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
                    ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE),
                    ("hbrBackground", wintypes.HBRUSH), ("lpszMenuName", wintypes.LPCWSTR),
                    ("lpszClassName", wintypes.LPCWSTR)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                    ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT),
                    ("hIcon", wintypes.HICON), ("szTip", ctypes.c_wchar * 128),
                    ("dwState", wintypes.DWORD), ("dwStateMask", wintypes.DWORD),
                    ("szInfo", ctypes.c_wchar * 256), ("uVersion", wintypes.UINT),
                    ("szInfoTitle", ctypes.c_wchar * 64), ("dwInfoFlags", wintypes.DWORD),
                    ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", wintypes.HICON)]

    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    user32.RegisterClassW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                       wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.RegisterHotKey.restype = wintypes.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = LRESULT
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DestroyWindow.argtypes = [wintypes.HWND]
    user32.PostQuitMessage.argtypes = [ctypes.c_int]
    user32.CreatePopupMenu.restype = wintypes.HMENU
    user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
    user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
    user32.TrackPopupMenu.restype = wintypes.BOOL
    user32.DestroyMenu.argtypes = [wintypes.HMENU]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                  ctypes.c_int, ctypes.c_int, wintypes.UINT]
    user32.LoadImageW.restype = wintypes.HANDLE
    user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
    user32.LoadIconW.restype = wintypes.HICON
    shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    shell32.Shell_NotifyIconW.restype = wintypes.BOOL
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE

    if ctypes.sizeof(ctypes.c_void_p) == 8:
        _get_ex = user32.GetWindowLongPtrW
        _set_ex = user32.SetWindowLongPtrW
    else:
        _get_ex = user32.GetWindowLongW
        _set_ex = user32.SetWindowLongW
    _get_ex.argtypes = [wintypes.HWND, ctypes.c_int]
    _get_ex.restype = ctypes.c_ssize_t
    _set_ex.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _set_ex.restype = ctypes.c_ssize_t

WM_CLOSE, WM_DESTROY, WM_HOTKEY, WM_NULL = 0x0010, 0x0002, 0x0312, 0x0000
WM_LBUTTONUP, WM_RBUTTONUP = 0x0202, 0x0205
WM_TRAY = 0x8000 + 1
MENU = [(1, "show", "Show / hide"), (2, "fold", "Fold to orb / unfold"),
        (3, "click", "Click-through on / off"), (4, "settings", "Settings"),
        (0, None, None), (9, "quit", "Quit")]


def set_click_through(hwnd, on):
    """Let mouse clicks pass through the window (to the game) or not."""
    if not IS_WIN or not hwnd:
        return False
    try:
        GWL_EXSTYLE, WS_EX_LAYERED, WS_EX_TRANSPARENT = -20, 0x80000, 0x20
        style = _get_ex(hwnd, GWL_EXSTYLE)
        style = (style | WS_EX_LAYERED | WS_EX_TRANSPARENT) if on else (style & ~WS_EX_TRANSPARENT)
        _set_ex(hwnd, GWL_EXSTYLE, style)
        return True
    except Exception:
        _err("click-through")
        return False


class Shell:
    """Hidden window on its own thread: owns the hotkeys and the tray icon.
    It only posts events to `events`; the overlay picks them up."""

    def __init__(self, icon_path, tooltip, hotkeys):
        self.icon_path = icon_path
        self.tooltip = tooltip
        self.hotkeys = hotkeys        # name -> "ctrl+alt+b"
        self.registered = {}          # id -> name
        self.failed = []              # hotkey names that couldn't be registered
        self.hwnd = None
        self.nid = None
        self.ready = threading.Event()
        if IS_WIN:
            threading.Thread(target=self._run, daemon=True).start()
        else:
            self.ready.set()

    # runs on the shell thread
    def _run(self):
        try:
            self._proc = WNDPROC(self._wndproc)       # keep a reference
            hinst = kernel32.GetModuleHandleW(None)
            wc = WNDCLASSW()
            wc.lpfnWndProc = self._proc
            wc.hInstance = hinst
            wc.lpszClassName = "ExileBuildBuddyShell"
            user32.RegisterClassW(ctypes.byref(wc))
            self.hwnd = user32.CreateWindowExW(0, "ExileBuildBuddyShell", "Exile Build Buddy shell", 0,
                                               0, 0, 0, 0, None, None, hinst, None)
            if not self.hwnd:
                raise OSError("CreateWindowExW failed")
        except Exception:
            _err("shell window")
            self.ready.set()
            return
        for i, (name, text) in enumerate(self.hotkeys.items(), start=1):
            parsed = parse_hotkey(text)
            ok = False
            if parsed:
                try:
                    ok = bool(user32.RegisterHotKey(self.hwnd, i, parsed[0] | MOD_NOREPEAT, parsed[1]))
                except Exception:
                    _err("hotkey " + name)
            if ok:
                self.registered[i] = name
            else:
                self.failed.append(name)
        try:
            self._add_tray()
        except Exception:
            _err("tray icon")
        self.ready.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

    def _add_tray(self):
        hicon = None
        if self.icon_path and os.path.isfile(self.icon_path):
            hicon = user32.LoadImageW(None, self.icon_path, 1, 16, 16, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
        if not hicon:
            hicon = user32.LoadIconW(None, 32512)                              # IDI_APPLICATION
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = 0x1 | 0x2 | 0x4                                           # message, icon, tip
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = hicon
        nid.szTip = self.tooltip[:127]
        if not shell32.Shell_NotifyIconW(0, ctypes.byref(nid)):                # NIM_ADD
            raise OSError("Shell_NotifyIconW failed")
        self.nid = nid

    def _menu(self):
        hmenu = user32.CreatePopupMenu()
        for cid, _name, label in MENU:
            if cid:
                user32.AppendMenuW(hmenu, 0, cid, label)                       # MF_STRING
            else:
                user32.AppendMenuW(hmenu, 0x800, 0, None)                      # MF_SEPARATOR
        pt = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pt))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(hmenu, 0x0100 | 0x0080 | 0x0002, pt.x, pt.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(hmenu)
        for cid, name, _label in MENU:
            if cid and cid == cmd:
                events.put(("menu", name))

    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_HOTKEY:
                name = self.registered.get(int(wparam))
                if name:
                    events.put(("hotkey", name))
                return 0
            if msg == WM_TRAY:
                code = lparam & 0xFFFF
                if code == WM_LBUTTONUP:
                    events.put(("tray", "toggle"))
                elif code == WM_RBUTTONUP:
                    self._menu()
                return 0
            if msg == WM_CLOSE:
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            _err("window message")
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    # called from the overlay thread
    def stop(self):
        if not IS_WIN:
            return
        try:
            if self.nid is not None:
                shell32.Shell_NotifyIconW(2, ctypes.byref(self.nid))           # NIM_DELETE
                self.nid = None
            if self.hwnd:
                user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
        except Exception:
            _err("shell stop")
