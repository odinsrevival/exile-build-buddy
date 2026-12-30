"""Exile Build Buddy - overlay window.

Get the .exe from github.com/odinsrevival/exile-build-buddy/releases, or run this with Python 3
(python.org, includes tkinter). It only READS the game's log file and reads the clipboard after
you press Ctrl+C on an item. It never sends keys or clicks to the game.

The look follows the style sheet of P4wny PoE2 Companion (MIT licence,
github.com/P4wnyhof/p4wny-poe2-companion): its colours, tabs, pills, cards
and numbered route list, rebuilt in tkinter. No game art is used.
"""
import os
import re
import sys
import ctypes
import functools
import shutil
import threading
import time
import traceback
from contextlib import contextmanager
import webbrowser
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog

FROZEN = bool(getattr(sys, "frozen", False))
if FROZEN:      # Exile Build Buddy.exe: the route, builds and rules are packed inside it
    ROOT_DIR = os.path.dirname(sys.executable)
    BUNDLE = getattr(sys, "_MEIPASS", ROOT_DIR)
    DATA_DIR = BUNDLE
    # your settings, progress and added builds: kept apart from the .exe, so updating it (or moving
    # it) never touches them
    SAVE_DIR = os.path.join(os.environ.get("APPDATA") or ROOT_DIR, "Exile Build Buddy")
    SAVE_SHOWN = "%APPDATA%\\Exile Build Buddy"
else:           # run from the source files: everything stays in this folder
    BUNDLE = os.path.dirname(os.path.abspath(__file__))
    ROOT_DIR = os.path.dirname(BUNDLE)
    DATA_DIR = ROOT_DIR
    SAVE_DIR = os.path.join(ROOT_DIR, "buddy_saves")
    SAVE_SHOWN = "buddy_saves"
    sys.path.insert(0, BUNDLE)
import buddy_core as C  # noqa: E402
import pob_import as P  # noqa: E402
import buddy_rules as R  # noqa: E402
import winbits as WB    # noqa: E402
import buddy_update as U  # noqa: E402
from buddy_version import VERSION  # noqa: E402

DATA_PATH = os.path.join(DATA_DIR, "exile_buddy_data.txt")
OLD_SAVES = os.path.join(ROOT_DIR, "buddy_saves")       # where the folder version kept them
MY_BUILDS = os.path.join(SAVE_DIR, "my_builds.txt")   # builds added from Path of Building
RULES_DIR = os.path.join(DATA_DIR, "poe2filter rules")   # the hand-made ones
MY_RULES_DIR = os.path.join(SAVE_DIR, "filter rules")  # the ones the buddy makes
ICON_PATH = os.path.join(BUNDLE, "buddy.ico")
TITLE = "Exile Build Buddy"
UPDATE_EVERY = 20 * 3600             # the start-up update check: at most this often (seconds)


def prepare_saves():
    """The .exe keeps your things in %APPDATA%\\Exile Build Buddy. The first time, it brings over the
    buddy_saves folder if the .exe sits where the folder version kept it. Gives a line saying so."""
    if not FROZEN:
        return ""
    U.clean_up(sys.executable)          # what an update left behind
    if os.path.isdir(SAVE_DIR) or not os.path.isdir(OLD_SAVES):
        return ""
    try:
        shutil.copytree(OLD_SAVES, SAVE_DIR)
    except OSError:
        return ""
    return "Brought over your settings, progress and added builds from buddy_saves."
HOTKEY_DEFAULTS = {"show": "ctrl+alt+b", "click": "ctrl+alt+t", "fold": "ctrl+alt+o"}
MAXROLL_URL = "https://maxroll.gg/poe2/getting-started/path-of-exile-2-campaign-guide"

# ------------------------------------------------------------- theme
KEY = "#010203"          # see-through colour: rounded corners and the orb
BG = "#14110e"           # window
PANEL = "#1e1a15"        # the open tab
CARD = "#171410"         # cards
NOTE = "#16130f"         # note boxes
INPUT = "#0d0b08"
LINE = "#3b3224"         # thin borders
BTN = "#241f18"
BTN_HOVER = "#2e271e"
BTN_ON = "#5a4120"
TEXT = "#e8e0d0"
MUTED = "#9a8f7c"
GOLD = "#d9a441"
GOLD2 = "#f3cf7a"
RED = "#d2553f"
GREEN = "#6cbf6a"
HILITE = "#33291b"       # the row you're on
ROW_HOVER = "#262019"
DARK_TEXT = "#1a1208"
HEADSUP = "#8fc7ff"       # zone heads-up: title
HEADSUP_BAR = "#4f7fa8"
XP_COLOURS = {"full": GREEN, "mild": GOLD2, "heavy": "#e89a3c", "severe": RED, "none": MUTED}
PILL = {"full": ("#24402a", "#9fe29c"), "mild": ("#4a3a14", GOLD2), "heavy": ("#4a3014", "#ffc08a"),
        "severe": ("#5a2018", "#ffb3a6"), "none": ("#3a2c16", GOLD2)}
XP_CARD = {"full": (CARD, "#3f6e3d"), "mild": (CARD, "#8a6a22"), "heavy": (CARD, "#8a6a22"),
           "severe": ("#2b1b15", "#8a3325"), "none": (CARD, LINE)}
XP_BAR = {"full": GREEN, "mild": GOLD, "heavy": GOLD, "severe": RED, "none": MUTED}
CHIP = {"perm": ("#3d2a1f", "#ffc08a"), "gem": ("#1f3326", "#9fe29c"), "done": ("#29402a", GREEN),
        "dim": ("#24201a", MUTED), "support": ("#2f2a3d", "#c6a7ff"), "newsup": ("#4a3a14", GOLD2)}
CIRCLE = {"todo": ("#3a2c16", GOLD2), "opt": ("#2a241b", MUTED), "here": ("#4a3412", GOLD2),
          "done": ("#29402a", GREEN), "skipped": ("#2a241b", MUTED)}
VERDICT = {"green": ("#24402a", "#9fe29c"), "red": ("#5a2018", "#ffb3a6"),
           "grey": ("#2e2922", "#d8cfbe"), "blue": ("#1c2a38", "#8fc7ff")}
KIND = {"unique": "#ffc08a", "warn": GOLD2, "bad": "#ff8a73", "info": MUTED, "good": GREEN,
        "neg": RED, "head": GOLD,
        # mod tiers (Ctrl+Alt+C): the top two tiers stand out, the low ones fade
        "tier_top": "#f2d27a", "tier_mid": "#d7cdb8", "tier_low": "#8f8573"}
RARITY = {"Normal": "#c8c8c8", "Magic": "#8888ff", "Rare": "#ffff77",
          "Unique": "#af6025", "Currency": "#aa9e82", "Gem": "#1ba29b"}
RARITY_BG = {"Normal": "#1b1915", "Magic": "#17182a", "Rare": "#221d10",
             "Unique": "#24170e", "Currency": CARD, "Gem": "#0e201d"}
UI = "Segoe UI"
F_BODY = (UI, 10)
F_BOLD = (UI, 10, "bold")
F_SMALL = (UI, 9)
F_TINY = (UI, 8)
F_TINY_BOLD = (UI, 8, "bold")
F_H3 = (UI, 9, "bold")
F_ZONE = (UI, 11, "bold")
F_NAME = (UI, 11, "bold")
F_BIG = (UI, 26, "bold")
F_STRIKE = (UI, 10, "overstrike")
F_BTN = (UI, 10)
F_BTN_SMALL = (UI, 9)
W = 400                  # text width inside the panel, at 100% Windows scaling
WIN_H = 720              # window height at 100% scaling (less on small screens); it never changes
THUMB = "#5b4a30"        # the slim scroll indicator on a page that holds more than fits
TABS = (("route", "Route"), ("xp", "XP"), ("skills", "Skills"), ("item", "Item check"), ("settings", "\u2699"))
SCALE = [1.0]

IS_WIN = os.name == "nt"
user32 = ctypes.windll.user32 if IS_WIN else None
if user32:
    from ctypes import wintypes
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    user32.GetClipboardSequenceNumber.restype = wintypes.DWORD
    user32.SendMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    user32.RedrawWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]

WM_SETREDRAW = 0x000B
# RDW_INVALIDATE | RDW_ERASE | RDW_ALLCHILDREN | RDW_UPDATENOW | RDW_FRAME
RDW_REPAINT_ALL = 0x0001 | 0x0004 | 0x0080 | 0x0100 | 0x0400


def painted_once(method):
    """Run a method that rebuilds widgets with the window's painting paused, then paint once.
    On Windows every Tk widget is its own little window, so a rebuild otherwise shows up
    as a flicker while each one is destroyed, created and painted in turn."""
    @functools.wraps(method)
    def wrapper(self, *args, **kw):
        with self.frozen():
            return method(self, *args, **kw)
    return wrapper


def px(n):
    """Pixels at the current Windows display scaling (text sizes scale by themselves)."""
    return int(round(n * SCALE[0]))


def clipboard_seq():
    try:
        return user32.GetClipboardSequenceNumber() if user32 else 0
    except Exception:
        return 0


def foreground():
    if not user32:
        return 0, "", ""
    hwnd = user32.GetForegroundWindow()
    t = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, t, 512)
    c = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, c, 256)
    return hwnd, t.value, c.value


def is_poe(title, cls):
    return cls == "POEWindowClass" or title.startswith("Path of Exile")


def frame_hwnd(win):
    try:
        return int(win.wm_frame(), 16)
    except Exception:
        return 0


def round_points(x1, y1, x2, y2, r, corners="1111"):
    """Points for a smooth canvas polygon: a rectangle with rounded corners.
    corners = top-left, top-right, bottom-right, bottom-left ("0" = square)."""
    tl, tr, br, bl = [r if c == "1" else 0 for c in corners]
    return [x1 + tl, y1, x1 + tl, y1,
            x2 - tr, y1, x2 - tr, y1, x2, y1, x2, y1 + tr, x2, y1 + tr,
            x2, y2 - br, x2, y2 - br, x2, y2, x2 - br, y2, x2 - br, y2,
            x1 + bl, y2, x1 + bl, y2, x1, y2, x1, y2 - bl, x1, y2 - bl,
            x1, y1 + tl, x1, y1 + tl, x1, y1]


def recolour_tree(widget, old, new):
    """Give every widget under 'widget' that used background 'old' the background 'new'."""
    for w in widget.winfo_children():
        try:
            if w.cget("bg") == old:
                w.config(bg=new)
        except tk.TclError:
            pass
        recolour_tree(w, old, new)


class RoundBox(tk.Frame):
    """A rounded panel; widgets go in .inner, which is packed normally, so the box
    always takes the size of what's inside it (or the width pack gives it).
    A canvas placed behind it only paints the rounded shape, filling the box."""

    def __init__(self, parent, fill, outline=LINE, radius=8, pad=(8, 6), outer=None,
                 corners="1111", top_line=True, **_unused):
        outer = outer if outer is not None else parent.cget("bg")
        super().__init__(parent, bg=outer)
        self.fill, self.outline, self.radius = fill, outline, radius
        self.corners, self.top_line = corners, top_line
        self.inset = max(1, int(px(radius) * 0.3) + 1)
        self.size = (0, 0)
        self.canvas = tk.Canvas(self, bg=outer, highlightthickness=0, bd=0)
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)    # behind; never sets the size
        self.canvas.bind("<Configure>", self._resized)
        self.inner = tk.Frame(self, bg=fill, padx=px(pad[0]), pady=px(pad[1]))
        self.inner.pack(fill="both", expand=True, padx=self.inset, pady=self.inset)

    def _resized(self, e):
        self.size = (e.width, e.height)
        self.redraw()

    def redraw(self):
        c = self.canvas
        c.delete("shape")
        w, h = self.size
        if w < 4 or h < 4:
            return
        c.create_polygon(round_points(0, 0, w - 1, h - 1, px(self.radius), self.corners), smooth=True,
                         fill=self.fill, outline=self.outline, tags=("shape",))
        if not self.top_line:
            c.create_line(1, 0, w - 1, 0, fill=self.fill, tags=("shape",))

    def recolour(self, fill=None, outline=None):
        if fill and fill != self.fill:
            old, self.fill = self.fill, fill
            self.inner.config(bg=fill)
            recolour_tree(self.inner, old, fill)
        if outline:
            self.outline = outline
        self.redraw()


class RButton(tk.Canvas):
    """Rounded button: dark fill, thin border that turns gold on hover.
    on=True draws it like the companion's active buttons (brown with a gold edge)."""

    def __init__(self, parent, text, command, small=False, on=False, width=None, bold=False):
        self.font = tkfont.Font(root=parent, family=UI, size=9 if small else 10,
                                weight="bold" if bold else "normal")
        self.h = px(22 if small else 26)
        self.fixed = width
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0, cursor="hand2",
                         width=1, height=self.h)
        self.text, self.command, self.on, self.hover = text, command, on, False
        self.set_text(text)
        self.bind("<Button-1>", lambda e: self.invoke())
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))

    def set_text(self, text):
        self.text = text
        self.w = px(self.fixed) if self.fixed else self.font.measure(text) + px(20)
        self.config(width=self.w, height=self.h)
        self.draw()

    def set_on(self, on):
        if on != self.on:
            self.on = on
            self.draw()

    def _hover(self, h):
        self.hover = h
        self.draw()

    def draw(self):
        self.delete("all")
        fill = BTN_ON if self.on else (BTN_HOVER if self.hover else BTN)
        edge = GOLD if (self.on or self.hover) else LINE
        self.create_polygon(round_points(1, 1, self.w - 2, self.h - 2, px(6)), smooth=True,
                            fill=fill, outline=edge)
        self.create_text(self.w // 2, self.h // 2, text=self.text, font=self.font,
                         fill=GOLD2 if self.on else TEXT)

    def invoke(self):
        self.command()


class Pill(tk.Canvas):
    """Small rounded label, like the companion's XP pill and tags."""

    def __init__(self, parent, bold=True, size=8):
        self.font = tkfont.Font(root=parent, family=UI, size=size, weight="bold" if bold else "normal")
        self.h = px(18)
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0, width=1, height=self.h)
        self.text = ""

    def set(self, text, bg, fg):
        if (text, bg, fg) == getattr(self, "shown", None):
            return                              # unchanged: don't touch the title bar's layout
        self.shown = (text, bg, fg)
        self.text = text
        self.delete("all")
        w = self.font.measure(text) + px(16)
        self.config(width=w, height=self.h)
        self.create_polygon(round_points(1, 1, w - 2, self.h - 2, self.h // 2), smooth=True, fill=bg, outline=bg)
        self.create_text(w // 2, self.h // 2, text=text, fill=fg, font=self.font)


# ------------------------------------------------------------ drawn pages
_FONTS = {}
_WIDTHS = {}
_LINES = {}


def font_of(widget, spec):
    f = _FONTS.get(spec)
    if f is None:
        f = _FONTS[spec] = tkfont.Font(root=widget, font=spec)
    return f


def text_width(widget, text, spec):
    key = (spec, text)
    w = _WIDTHS.get(key)
    if w is None:
        if len(_WIDTHS) > 50000:
            _WIDTHS.clear()
        w = _WIDTHS[key] = font_of(widget, spec).measure(text)
    return w


def line_height(widget, spec):
    h = _LINES.get(spec)
    if h is None:
        h = _LINES[spec] = font_of(widget, spec).metrics("linespace")
    return h


class Page(tk.Canvas):
    """One part of the overlay drawn on a single canvas: text, chips, notes, buttons and rows.

    Tk paints a canvas through an off-screen picture, so clearing a page and drawing it again
    is never seen half-done: ticking a step, a new zone or a level-up just redraws the page,
    with no window being created, destroyed or resized. A page never changes the overlay's
    size; when it holds more than fits, the mouse wheel scrolls it. fit=True pages are the
    exception: they take the height of what they show (the zone card, the route's notes).

    draw(page) draws the content from the top, moving page.y down as it goes."""

    def __init__(self, parent, draw, bg, scroll=True, fit=False, width=W, resize=None,
                 after=None, on_scroll=None):
        # scroll step of 1 pixel: Tk rounds the view to the step, and the route list must be able
        # to start exactly at a row
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, width=1, height=1,
                         yscrollincrement=1)
        self.draw_fn, self.bg, self.scroll, self.fit = draw, bg, scroll, fit
        self.resize, self.after_fn, self.on_scroll = resize, after, on_scroll
        self.w = px(width)                 # until the page has been laid out
        self.cw = self.w                   # width to draw in (the scroll indicator keeps the rest)
        self.y = 0
        self.content_h = 0
        self.height_now = 1
        self.named, self.rows, self.hits, self.hovers = {}, [], {}, {}
        self._bound = set()
        self.bind("<Configure>", self._configured)

    # ------------------------------------------------------------ drawing
    def render(self):
        """Clear the page and draw it again from the app's current state."""
        w = self.winfo_width()
        if w > 20:
            self.w = w
        self.cw = self.w - (px(10) if self.scroll else 0)
        self.delete("all")
        self.named, self.rows, self.hits, self.hovers = {}, [], {}, {}
        self.y = 0
        self.draw_fn(self)
        self.content_h = int(self.y)
        self.configure(scrollregion=(0, 0, self.w, max(1, self.content_h)))
        if self.fit and self.content_h != self.height_now:
            self.height_now = self.content_h
            if self.resize:                        # the parts below move: the app paints that once
                self.resize(self, self.content_h)
            else:
                self.configure(height=self.content_h)
        if self.after_fn:
            self.after_fn(self)
        self._thumb()

    def _configured(self, e):
        if e.width > 20 and e.width != self.w:
            self.render()                          # new width: the text wraps differently
        else:
            self._thumb()

    def ls(self, spec):
        return line_height(self, spec)

    def m(self, text, spec):
        return text_width(self, text, spec)

    def wrap(self, text, spec, width):
        """Split text into lines no wider than width (words longer than a line are cut)."""
        width = max(px(30), width)
        lines = []
        for para in str(text).split("\n"):
            line = ""
            for word in para.split(" "):
                trial = word if not line else line + " " + word
                if self.m(trial, spec) <= width:
                    line = trial
                    continue
                if line:
                    lines.append(line)
                line = word
                while len(line) > 1 and self.m(line, spec) > width:
                    cut = len(line) - 1
                    while cut > 1 and self.m(line[:cut], spec) > width:
                        cut -= 1
                    lines.append(line[:cut])
                    line = line[cut:]
            lines.append(line)
        return lines

    def text(self, x, y, text, spec=F_SMALL, fg=TEXT, width=None, tags=(), name=None,
             anchor="nw", justify="left"):
        """Wrapped text with its top-left corner at x, y. Returns (width, height, item)."""
        width = (self.cw - x) if width is None else width
        lines = self.wrap(text, spec, width)
        item = self.create_text(x, y, text="\n".join(lines), font=spec, fill=fg, anchor=anchor,
                                justify=justify, tags=tags)
        if name:
            self.named[name] = text
        return max(self.m(ln, spec) for ln in lines), len(lines) * self.ls(spec), item

    def para(self, text, spec=F_SMALL, fg=TEXT, x=0, before=0, after=0, width=None, tags=(), name=None):
        """Text on its own line(s) at the current place, moving the place down."""
        self.y += before
        _w, h, item = self.text(x, self.y, text, spec, fg, width=width, tags=tags, name=name)
        self.y += h + after
        return item

    def h3(self, text, before=0, after=px(3), width=None, name=None):
        """Small gold upper-case heading, like the companion's section titles."""
        return self.para(text.upper(), F_H3, GOLD, before=before, after=after, width=width, name=name)

    def chip(self, x, y, text, bg, fg, tags=(), spec=F_TINY_BOLD):
        """Small rounded label. Returns (width, height, background item)."""
        w = self.m(text, spec) + px(12)
        h = self.ls(spec) + px(2)
        box = self.create_polygon(round_points(x, y, x + w, y + h, px(4)), smooth=True, fill=bg,
                                  outline=bg, tags=tags)
        self.create_text(x + w // 2, y + h // 2, text=text, font=spec, fill=fg, tags=tags)
        return w, h, box

    def note(self, text, bar=GOLD, fg=TEXT, spec=F_SMALL, x=0, x1=None, right=0, tags=(),
             name=None, after=None):
        """Note with a coloured bar on its left, at the current place. right = room kept free
        on its right (for a close button). Returns the note's top and bottom."""
        x1 = self.cw if x1 is None else x1
        y0 = self.y
        box = self.create_rectangle(x, y0, x1, y0 + 1, fill=NOTE, outline="", tags=tags)
        strip = self.create_rectangle(x, y0, x + px(3), y0 + 1, fill=bar, outline="", tags=tags)
        tx = x + px(11)
        _w, h, _item = self.text(tx, y0 + px(3), text, spec, fg, width=x1 - tx - px(8) - right,
                                 tags=tags, name=name)
        y1 = y0 + h + px(6)
        self.coords(box, x, y0, x1, y1)
        self.coords(strip, x, y0, x + px(3), y1)
        self.y = y1 + (px(3) if after is None else after)
        return y0, y1

    def button(self, x, y, text, tag, command, on=False):
        """A small rounded button like RButton, drawn on the page; hover is one colour change."""
        h = px(22)
        w = self.m(text, F_BTN_SMALL) + px(20)
        fill, edge = (BTN_ON, GOLD) if on else (BTN, LINE)
        box = self.create_polygon(round_points(x + 1, y + 1, x + w - 2, y + h - 2, px(6)), smooth=True,
                                  fill=fill, outline=edge, tags=(tag,))
        self.create_text(x + w // 2, y + h // 2, text=text, font=F_BTN_SMALL, fill=GOLD2 if on else TEXT,
                         tags=(tag,))
        self.clickable(tag, command, [] if on else
                       [(box, {"fill": BTN, "outline": LINE}, {"fill": BTN_HOVER, "outline": GOLD})])
        return w, h

    def link(self, x, y, text, tag, command, fg=MUTED, spec=F_SMALL, anchor="nw"):
        """Clickable text that turns gold under the mouse."""
        item = self.create_text(x, y, text=text, font=spec, fill=fg, anchor=anchor, tags=(tag,))
        self.clickable(tag, command, [(item, {"fill": fg}, {"fill": GOLD2})])
        return self.m(text, spec), self.ls(spec)

    def _piece_size(self, piece, width):
        kind = piece[0]
        if kind == "text":
            text, spec = piece[1], piece[2]
            w = self.m(text, spec)
            if w <= width:
                return w, self.ls(spec)
            lines = self.wrap(text, spec, width)
            return max(self.m(ln, spec) for ln in lines), len(lines) * self.ls(spec)
        if kind == "chip":
            return self.m(piece[1], F_TINY_BOLD) + px(12), self.ls(F_TINY_BOLD) + px(2)
        return self.m(piece[1], F_BTN_SMALL) + px(20), px(22)          # button

    def flow(self, x, y, width, pieces, gap=None, row_gap=None):
        """Lay pieces out left to right from x, y, starting a new line when one is full;
        pieces on a line are centred on it. Returns the height used. A piece is one of
        ("text", text, font, colour, tags), ("chip", text, bg, fg, tags) or
        ("button", text, on, tag, command)."""
        gap = px(4) if gap is None else gap
        row_gap = px(3) if row_gap is None else row_gap
        lines, cur, used = [], [], 0
        for piece in pieces:
            pw, ph = self._piece_size(piece, width)
            if cur and used + gap + pw > width:
                lines.append(cur)
                cur, used = [], 0
            used += pw + (gap if cur else 0)
            cur.append((piece, pw, ph))
        if cur:
            lines.append(cur)
        top = y
        for n, line in enumerate(lines):
            lh = max(ph for _p, _w, ph in line)
            cx = x
            for piece, pw, ph in line:
                py = top + (lh - ph) // 2
                if piece[0] == "text":
                    self.text(cx, py, piece[1], piece[2], piece[3], width=width, tags=piece[4])
                elif piece[0] == "chip":
                    self.chip(cx, py, piece[1], piece[2], piece[3], tags=piece[4])
                else:
                    self.button(cx, py, piece[1], piece[3], piece[4], on=piece[2])
                cx += pw + gap
            top += lh + (row_gap if n < len(lines) - 1 else 0)
        return top - y

    # ------------------------------------------------------ mouse and scrolling
    def clickable(self, tag, command, hover=()):
        """Everything drawn with this tag runs command when clicked. hover: (item, normal
        options, hovered options) for the items that change colour under the mouse."""
        self.hits[tag] = command
        self.hovers[tag] = list(hover)
        if tag not in self._bound:              # the bindings stay; what they do is looked up
            self._bound.add(tag)
            self.tag_bind(tag, "<Button-1>", lambda e, t=tag: self.press(t))
            self.tag_bind(tag, "<Enter>", lambda e, t=tag: self._hover(t, True))
            self.tag_bind(tag, "<Leave>", lambda e, t=tag: self._hover(t, False))

    def press(self, tag):
        fn = self.hits.get(tag)
        if fn:
            fn()

    def _hover(self, tag, on):
        for item, normal, hot in self.hovers.get(tag, ()):
            self.itemconfigure(item, **(hot if on else normal))
        if tag in self.hits:
            self.configure(cursor="hand2" if on else "")

    def wheel(self, units):
        """Scroll by units of 16 pixels (a mouse-wheel notch is 3) when the page holds more than fits."""
        if not self.scroll or self.content_h <= self.winfo_height():
            return
        self.yview_scroll(int(units * px(16)), "units")
        self._thumb()
        if self.on_scroll:
            self.on_scroll(self)

    def scroll_to(self, y):
        self.yview_moveto(max(0.0, float(y)) / max(1, self.content_h))
        self._thumb()

    def top(self):
        return int(self.canvasy(0))

    def _thumb(self):
        """Slim bar on the right showing where you are, only when the page scrolls."""
        self.delete("thumb")
        vis = self.winfo_height()
        if not self.scroll or vis < 30 or self.content_h <= vis:
            return
        top = self.canvasy(0)
        a = top + vis * top / self.content_h
        b = top + vis * min(1.0, (top + vis) / float(self.content_h))
        x = self.w - px(3)
        self.create_line(x, a + px(2), x, b - px(2), fill=THUMB, width=px(3), capstyle="round",
                         tags=("thumb",))


class App:
    def __init__(self, root):
        self.root = root
        try:
            SCALE[0] = max(1.0, min(3.0, root.winfo_fpixels("1i") / 96.0))
        except Exception:
            SCALE[0] = 1.0
        moved = prepare_saves()
        self.data = C.load_data(DATA_PATH)
        self.load_my_builds()
        self.saves = C.Saves(SAVE_DIR)
        s = self.saves.load_settings()
        self.all_order = list(self.data.build_order)       # every build, before any are removed
        self.removed = {}                                  # included builds you removed: id -> build
        for bid in [x for x in s.get("removed_builds", "").split(",") if x]:
            if bid in self.data.builds and not self.data.builds[bid].get("imported") \
                    and len(self.data.build_order) > 1:
                self.removed[bid] = self.data.builds.pop(bid)
                self.data.build_order.remove(bid)
        s.setdefault("build", self.data.build_order[0])
        if s["build"] not in self.data.builds:
            s["build"] = self.data.build_order[0]
        for k, v in (("character", ""), ("my_characters", s.get("character", "")), ("character_since", ""),
                     ("client_path", ""), ("hide_unfocused", "1"), ("headsup", "1"),
                     ("pos", "20,120"),
                     ("orb_pos", ""), ("hotkey_show", HOTKEY_DEFAULTS["show"]), ("update_check", "1"),
                     ("update_last", "0"),
                     ("hotkey_click", HOTKEY_DEFAULTS["click"]), ("hotkey_fold", HOTKEY_DEFAULTS["fold"])):
            s.setdefault(k, v)
        self.settings = s
        self.state = self.new_state()
        self.tracker = C.RouteTracker(self.data)
        self.route_rewards = C.route_rewards(self.data)
        self.tail = None
        self.first_read = True
        self.done = set()
        self.gear = {}
        self.loaded_char = None
        self.last_item = None
        self.last_seq = clipboard_seq()
        self.auto_hidden = False
        self.user_hidden = False
        self.poe_seen = False
        self.folded = False
        self.click_through = False
        self.view_act = None
        self.route_offset = None
        self.tab = "route"
        self.error_shown = False
        self.popup = None
        self.tab_spans = []
        self.view_stage = None
        self.stage_pick = None              # the stage you chose to follow; None: it switches by itself
        self.banner_on = False
        self.banner_text = ""
        self.banner_tab = None
        self.wheel_rest = 0
        self.pending_sizes = None
        self.headsup_hidden = None          # the step whose heads-up you closed
        self.act_warning = ""               # rewards left behind in the act you just left
        self.settings_win = None
        self.pob_win = None
        self.update_job = None               # a check or download in progress
        self.update_found = None             # the newer release, once seen

        self.build_ui()
        self.build_orb()
        self.build_taskbar()
        if not s["client_path"] or not os.path.isfile(s["client_path"]):
            found = C.find_client_txt()
            if found:
                s["client_path"] = found
                self.saves.save_settings(s)
        self.open_log()
        self.load_character()
        self.refresh_all()
        self.show_message("Ready", ["Hover an item in the game and press Ctrl+C.",
                                    "First, Ctrl+C each item you wear and press its 'Save as' button."] +
                          ([moved] if moved else []), switch=False)
        if "--updated" in sys.argv:
            self.show_banner(["Updated to version %s. Click to see what's new." % VERSION], "update_notes")
        elif FROZEN and s["update_check"] == "1" and \
                time.time() - float(s["update_last"] or 0) > UPDATE_EVERY:
            self.root.after(4000, lambda: self.check_for_update(quiet=True))
        self.shell = WB.Shell(ICON_PATH, TITLE, {"show": s["hotkey_show"], "click": s["hotkey_click"],
                                                 "fold": s["hotkey_fold"]})
        self.root.after(300, self.poll_log)
        self.root.after(250, self.poll_clip)
        self.root.after(600, self.poll_focus)
        self.root.after(100, self.poll_events)
        self.root.after(1500, self.check_visible)
        if not self.tail:
            self.root.after(500, lambda: self.open_settings(
                "I couldn't find Client.txt. Pick it in the game's 'logs' folder."))

    def check_visible(self):
        """Safety net: if the rounded window came out tiny, use a plain square one and log it."""
        try:
            self.root.update_idletasks()
            w, h = self.root.winfo_width(), self.root.winfo_height()
            if not self.folded and (w < 100 or h < 100):
                os.makedirs(SAVE_DIR, exist_ok=True)
                with open(os.path.join(SAVE_DIR, "error_log.txt"), "a", encoding="utf-8") as f:
                    f.write("Window came out %dx%d (inner %dx%d); switched to the plain window.\n"
                            % (w, h, self.shell_box.inner.winfo_reqwidth(), self.shell_box.inner.winfo_reqheight()))
                try:
                    self.root.attributes("-transparentcolor", "")
                except tk.TclError:
                    pass
                self.root.configure(bg=BG)
                self.root.geometry("%dx%d" % (px(470), self.win_h))
        except Exception:
            self.report_error()

    def fix_size(self):
        """Give the window one size for good, so nothing it shows can make it grow or shrink
        (a window resizing itself is what made updates jumpy). The tabs scroll instead."""
        r = self.root
        sh = r.winfo_screenheight()
        self.win_h = max(px(420), min(px(WIN_H), sh - px(60)))
        # the tab bar is the widest thing: the window is that plus the margins
        w = px(W + 28) + 2 * px(8) + 2 * self.shell_box.inset
        w = max(w, self.shell_box.winfo_reqwidth())
        x, y = self.saved_pos("pos", 20, 120)
        y = max(0, min(y, sh - self.win_h))
        r.geometry("%dx%d+%d+%d" % (w, self.win_h, x, y))

    def on_wheel(self, e):
        """The mouse wheel scrolls whichever page is under the pointer."""
        try:
            w = self.root.winfo_containing(e.x_root, e.y_root)
        except Exception:
            w = None
        while w is not None and not isinstance(w, Page):
            w = getattr(w, "master", None)
        if w is None or not w.scroll:
            return
        num = getattr(e, "num", None)
        if num in (4, 5):                                   # Linux
            units = -3 if num == 4 else 3
        else:                                               # Windows: 120 per notch = 3 units
            self.wheel_rest -= getattr(e, "delta", 0) or 0
            units = int(self.wheel_rest / 40)
            self.wheel_rest -= units * 40
        if units:
            w.wheel(units)

    # ============================================================ helpers
    def label(self, parent, **kw):
        kw.setdefault("bg", parent.cget("bg"))
        kw.setdefault("fg", TEXT)
        kw.setdefault("font", F_BODY)
        kw.setdefault("justify", "left")
        kw.setdefault("anchor", "w")
        kw.setdefault("wraplength", px(W))
        return tk.Label(parent, **kw)

    def rich_label(self, parent, text, fg=MUTED, size=9, width=W):
        """Wrapped text where **words** between double stars are bold and stay on one line.
        A tk.Label has only one font, so this is drawn on a small canvas."""
        c = tk.Canvas(parent, bg=parent.cget("bg"), highlightthickness=0, bd=0)
        fonts = {False: (UI, size), True: (UI, size, "bold")}
        limit, step = px(width), max(line_height(c, f) for f in fonts.values())
        lines, x = [[]], 0                  # each line: [text, bold, x] pieces
        for i, part in enumerate(text.split("**")):
            bold = i % 2 == 1
            for word in ([part] if bold else re.findall(r" +|[^ ]+", part)):
                line = lines[-1]
                if x and word.strip() and x + text_width(c, word, fonts[bold]) > limit:
                    line, x = [], 0
                    lines.append(line)
                if not line and not word.strip():
                    continue                # no spaces at the start of a line
                if line and line[-1][1] == bold:
                    line[-1][0] += word
                else:
                    line.append([word, bold, x])
                x = line[-1][2] + font_of(c, fonts[bold]).measure(line[-1][0])
        for n, line in enumerate(lines):
            for piece, bold, left in line:
                c.create_text(left, n * step, text=piece, font=fonts[bold], fill=fg, anchor="nw")
        c.config(width=limit, height=len(lines) * step)
        return c

    def h3(self, parent, text):
        """Small gold upper-case heading, like the companion's section titles."""
        return self.label(parent, text=text.upper(), fg=GOLD, font=F_H3)

    def note_box(self, parent, bar=GOLD, fg=TEXT, font=F_SMALL):
        """Note with a coloured bar on its left."""
        f = tk.Frame(parent, bg=NOTE)
        tk.Frame(f, bg=bar, width=px(3)).pack(side="left", fill="y")
        lbl = tk.Label(f, bg=NOTE, fg=fg, font=font, justify="left", anchor="w",
                       wraplength=px(W - 24), padx=px(8), pady=px(3))
        lbl.pack(side="left", fill="x", expand=True)
        return f, lbl

    @contextmanager
    def frozen(self):
        """Pause painting of the overlay while its widgets change, then repaint it in one go.
        Nested calls only pause and repaint once."""
        self._freeze = getattr(self, "_freeze", 0) + 1
        hwnd = 0
        if self._freeze == 1 and user32:
            try:
                if self.root.winfo_ismapped():
                    hwnd = self.root.winfo_id()
                    user32.SendMessageW(hwnd, WM_SETREDRAW, 0, 0)
            except Exception:
                hwnd = 0
        try:
            yield
            if hwnd:
                self.root.update_idletasks()      # lay out and map the new widgets while hidden
        finally:
            self._freeze -= 1
            if hwnd:
                try:
                    user32.SendMessageW(hwnd, WM_SETREDRAW, 1, 0)
                    user32.RedrawWindow(hwnd, None, None, RDW_REPAINT_ALL)
                except Exception:
                    pass

    def link(self, parent, text, command, fg=MUTED):
        lbl = tk.Label(parent, text=text, bg=parent.cget("bg"), fg=fg, font=F_SMALL, cursor="hand2")
        lbl.bind("<Button-1>", lambda e: command())
        lbl.bind("<Enter>", lambda e: lbl.config(fg=GOLD2))
        lbl.bind("<Leave>", lambda e: lbl.config(fg=fg))
        return lbl

    def resize_page(self, page, height):
        """A card (zone card, route notes) needs another height: the parts below it move,
        so do it with painting paused, or after the other pages when one_paint() is on."""
        if self.pending_sizes is not None:
            self.pending_sizes[page] = height
            return
        with self.frozen():
            page.configure(height=height)

    @contextmanager
    def one_paint(self):
        """Redraw several pages, then apply any height changes they need in a single paint."""
        outer = self.pending_sizes is None
        if outer:
            self.pending_sizes = {}
        try:
            yield
        finally:
            if outer:
                sizes, self.pending_sizes = self.pending_sizes, None
                if sizes:
                    with self.frozen():
                        for page, height in sizes.items():
                            page.configure(height=height)

    # ============================================================ layout
    def build_ui(self):
        r = self.root
        r.title(TITLE)
        if IS_WIN and os.path.isfile(ICON_PATH):
            try:
                r.iconbitmap(default=ICON_PATH)          # every window, and the taskbar button
            except tk.TclError:
                pass
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        r.configure(bg=KEY)
        for attr, val in (("-transparentcolor", KEY), ("-alpha", 0.97)):
            try:
                r.attributes(attr, val)
            except tk.TclError:
                pass
        r.geometry("+%d+%d" % self.saved_pos("pos", 20, 120))

        self.shell_box = RoundBox(r, BG, outline=LINE, radius=10, pad=(0, 0), outer=KEY, fit=True)
        self.shell_box.pack(fill="both", expand=True)
        win = self.shell_box.inner
        # Windows sends <MouseWheel>; Linux sends buttons 4 and 5 (on Windows those are the
        # mouse's back and forward buttons, so they aren't bound there)
        for seq in ("<MouseWheel>",) if IS_WIN else ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            r.bind_all(seq, self.on_wheel, add="+")

        # title bar: drag to move; XP pill; click-through, fold, hide, close
        bar = tk.Frame(win, bg=BG, padx=px(8), pady=px(5))
        bar.pack(fill="x")
        ctrl = tk.Frame(bar, bg=BG)
        ctrl.pack(side="right")                 # packed first, so a long title never squeezes it
        self.ct_btn = RButton(ctrl, "\u21f1", self.toggle_click_through, small=True, width=28)
        for b in (self.ct_btn, RButton(ctrl, "\u25c9", self.toggle_fold, small=True, width=28),
                  RButton(ctrl, "\u2014", self.toggle_user_hidden, small=True, width=28),
                  RButton(ctrl, "\u2715", self.quit, small=True, width=28)):
            b.pack(side="left", padx=(px(4), 0))
        gem = tk.Label(bar, text="\u25c6", bg=BG, fg=GOLD, font=F_BODY)
        gem.pack(side="left")
        self.title_lbl = tk.Label(bar, text=TITLE, bg=BG, fg=TEXT, font=F_BOLD, padx=px(4))
        self.title_lbl.pack(side="left")
        self.pill = Pill(bar)
        self.pill.pack(side="left", padx=(px(2), 0))
        for w in (bar, gem, self.title_lbl):
            w.bind("<ButtonPress-1>", self.start_drag)
            w.bind("<B1-Motion>", self.on_drag)
            w.bind("<ButtonRelease-1>", self.end_drag)
        tk.Frame(win, bg=LINE, height=1).pack(fill="x")

        body = tk.Frame(win, bg=BG, padx=px(8), pady=px(6))
        body.pack(fill="both", expand=True)

        # build picker
        pick = tk.Frame(body, bg=BG)
        pick.pack(fill="x")
        RButton(pick, "\u2039", lambda: self.cycle_build(-1), small=True, width=26).pack(side="left")
        RButton(pick, "\u203a", lambda: self.cycle_build(1), small=True, width=26).pack(side="right")
        self.build_lbl = tk.Label(pick, text="", bg=BG, fg=GOLD2, font=F_BOLD, cursor="hand2")
        self.build_lbl.pack(side="left", fill="x", expand=True)
        self.build_lbl.bind("<Button-1>", lambda e: self.open_build_list())

        # links and buttons at the bottom: packed before the parts above them, so they always
        # keep their place and the open tab takes whatever height is left
        foot = tk.Frame(body, bg=BG)
        foot.pack(side="bottom", pady=(px(6), 0))
        self.link(foot, "\u25cf Build guide", self.open_guide, fg="#b58cff").pack(side="left", padx=px(6))
        self.link(foot, "\u25b6 Maxroll route", lambda: webbrowser.open(MAXROLL_URL)).pack(side="left", padx=px(6))
        bottom = tk.Frame(body, bg=BG)
        bottom.pack(side="bottom", fill="x", pady=(px(8), 0))
        for text, cmd in (("Check item", self.check_clipboard), ("Vendor regex", self.copy_regex),
                          ("My gear", self.show_gear), ("Build info", self.show_build_info)):
            RButton(bottom, text, cmd).pack(side="left", padx=(0, px(4)))

        # where you are (always visible): zone, character, XP, warnings and reminders,
        # all drawn on one canvas. Click a reminder to open its tab, x to close it.
        self.now = Page(body, self.draw_now, BG, scroll=False, fit=True, width=W + 28, resize=self.resize_page)
        self.now.pack(fill="x", pady=(px(6), 0))

        # tabs
        self.tabbar = tk.Canvas(body, width=px(W + 28), height=px(28), bg=BG, highlightthickness=0)
        self.tabbar.pack(fill="x", pady=(px(8), 0))
        self.tabbar.bind("<Button-1>", lambda e: self.tab_click(e.x))
        self.panel = RoundBox(body, PANEL, radius=8, pad=(10, 8), corners="0011", top_line=False)
        self.panel.pack(fill="both", expand=True)
        p = self.panel.inner
        self.tabs = {"route": tk.Frame(p, bg=PANEL), "xp": tk.Frame(p, bg=PANEL), "skills": tk.Frame(p, bg=PANEL),
                     "item": tk.Frame(p, bg=PANEL)}
        self.build_route_tab(self.tabs["route"])
        self.build_xp_tab(self.tabs["xp"])
        self.build_skills_tab(self.tabs["skills"])
        self.build_item_tab(self.tabs["item"])
        self.tab_pages = {"route": [self.route_head, self.route_page], "xp": [self.xp_page],
                          "skills": [self.skills_page], "item": []}
        self.update_build_label()
        self.fix_size()
        self.show_tab("route")

    def build_route_tab(self, f):
        acts = tk.Frame(f, bg=PANEL)
        acts.pack(fill="x")
        self.act_btns = {}
        for a in sorted(self.data.acts):
            b = RButton(acts, "Act %d" % a, lambda a=a: self.pick_act(a), small=True)
            b.pack(side="left", padx=(0, px(4)))
            self.act_btns[a] = b
        # the act's heading, the build's notes for it and the missed-rewards warning (stay put)
        self.route_head = Page(f, self.draw_route_head, PANEL, scroll=False, fit=True, width=W + 2,
                               resize=self.resize_page)
        self.route_head.pack(fill="x", pady=(px(8), 0))
        # the act's steps: scrolls with the mouse wheel, and follows where you are in the game
        self.route_page = Page(f, self.draw_route, PANEL, width=W + 2, after=self.follow_route,
                               on_scroll=self.route_scrolled)
        self.route_page.pack(fill="both", expand=True)

    def build_xp_tab(self, f):
        self.xp_card_colours = XP_CARD["none"]
        self.xp_page = Page(f, self.draw_xp, PANEL, width=W + 2)
        self.xp_page.pack(fill="both", expand=True)

    def build_skills_tab(self, f):
        self.skills_page = Page(f, self.draw_skills, PANEL, width=W + 2)
        self.skills_page.pack(fill="both", expand=True)

    def build_item_tab(self, f):
        self.slot_btns = tk.Frame(f, bg=PANEL)
        self.slot_btns.pack(side="bottom", fill="x", pady=(px(6), 0))
        self.tip_card = RoundBox(f, RARITY_BG["Currency"], radius=8, pad=(10, 8))
        self.tip_card.pack(fill="both", expand=True)
        t = self.tip_card.inner
        self.tip_name = tk.Label(t, text="", font=F_NAME, bg=RARITY_BG["Currency"], fg=RARITY["Currency"])
        self.tip_name.pack(fill="x")
        self.tip_base = tk.Label(t, text="", font=F_BODY, bg=RARITY_BG["Currency"], fg=RARITY["Currency"])
        self.tip_base.pack(fill="x")
        self.tip_cls = tk.Label(t, text="", font=F_TINY, bg=RARITY_BG["Currency"], fg=MUTED)
        self.tip_cls.pack(fill="x")
        self.tip_sep = tk.Frame(t, bg=LINE, height=1)
        self.tip_sep.pack(fill="x", pady=(px(6), px(6)))
        self.tip_verdict = Pill(t, size=9)
        self.tip_verdict.pack()
        # fills the card and scrolls with the wheel; its size never follows the item, so a new
        # item doesn't resize the window
        self.tip_text = tk.Text(t, height=3, width=30, bg=RARITY_BG["Currency"], fg=TEXT, relief="flat",
                                bd=0, wrap="word", font=F_SMALL, padx=px(4), pady=px(4), cursor="arrow",
                                highlightthickness=0)
        self.tip_text.pack(fill="both", expand=True)
        self.tip_text.tag_configure("center", justify="center")
        for kind, colour in KIND.items():
            self.tip_text.tag_configure(kind, foreground=colour)
        self.tip_text.tag_configure("head", font=F_H3, spacing1=px(6))
        self.tip_text.configure(state="disabled")

    def build_orb(self):
        """Small round window the overlay folds into. Click it to unfold."""
        o = tk.Toplevel(self.root)
        o.title(TITLE + " - orb")
        o.overrideredirect(True)
        o.attributes("-topmost", True)
        o.configure(bg=KEY)
        try:
            o.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        o.geometry("+%d+%d" % self.saved_pos("orb_pos", 20, 120))
        s = px(60)
        c = tk.Canvas(o, width=s, height=s, bg=KEY, highlightthickness=0, cursor="hand2")
        c.pack()
        self.orb, self.orb_canvas = o, c
        for seq, fn in (("<ButtonPress-1>", self.orb_press), ("<B1-Motion>", self.orb_drag),
                        ("<ButtonRelease-1>", self.orb_release)):
            c.bind(seq, fn)
        self.draw_orb(None)
        o.withdraw()

    def build_taskbar(self):
        """The buddy's taskbar button. The overlay and the orb are frameless windows, which Windows
        keeps off the taskbar, so this window carries the button. It's never seen: fully
        see-through, clicks pass through it, and it starts minimised. Click the button to bring
        the buddy up; click it again while the buddy is in front to hide it, like any app.
        Closing it from the taskbar quits."""
        t = tk.Toplevel(self.root)
        self.taskbar = t
        self.taskbar_focus = False
        self.taskbar_left = 0.0
        t.title(TITLE)
        t.geometry("1x1+%d+%d" % self.saved_pos("pos", 20, 120))
        t.resizable(False, False)
        try:
            t.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        t.protocol("WM_DELETE_WINDOW", self.quit)
        for seq in ("<FocusIn>", "<Activate>"):
            t.bind(seq, self.taskbar_shown)
        for seq in ("<FocusOut>", "<Deactivate>"):
            t.bind(seq, self.taskbar_left_focus)
        t.bind("<Unmap>", self.taskbar_minimised)
        t.iconify()
        try:
            t.update_idletasks()
        except tk.TclError:
            pass
        WB.set_click_through(frame_hwnd(t), True)

    def taskbar_shown(self, event=None):
        """The taskbar button (or Alt+Tab) picked the buddy: show it."""
        try:
            if (event is not None and event.widget is not self.taskbar) or self.taskbar.state() != "normal":
                return
            self.taskbar_focus = True
            WB.set_click_through(frame_hwnd(self.taskbar), True)
            if self.user_hidden or self.auto_hidden:
                self.user_hidden = self.auto_hidden = False
                self.apply_visibility()
        except Exception:
            self.report_error()

    def taskbar_left_focus(self, event=None):
        if event is None or event.widget is self.taskbar:
            if self.taskbar_focus:
                self.taskbar_left = time.monotonic()
            self.taskbar_focus = False

    def taskbar_minimised(self, event=None):
        """The button was clicked while the buddy was in front: hide the buddy too. Minimising
        everything (Win+D, Win+M) leaves it alone, since the buddy wasn't in front then."""
        try:
            if (event is not None and event.widget is not self.taskbar) or self.taskbar.state() != "iconic":
                return
            if (self.taskbar_focus or time.monotonic() - self.taskbar_left < 1.5) and not self.user_hidden:
                self.user_hidden = True
                self.close_popup()
                self.apply_visibility()
            self.taskbar_focus = False
            self.taskbar_left = 0.0
        except Exception:
            self.report_error()

    def draw_orb(self, mult):
        """Brown-gold bubble with a gold rim, like the companion's collapsed icon, plus your XP %."""
        c = self.orb_canvas
        c.delete("all")
        s = px(60)
        c.create_oval(px(3), px(3), s - px(3), s - px(3), fill="#1a140c", outline=GOLD, width=px(2))
        cx, cy = px(26), px(24)                       # soft glow towards the top-left
        for rad, col in ((18, "#241b10"), (13, "#2f2314"), (8, "#3d2d18"), (4, "#4b371c")):
            c.create_oval(cx - px(rad), cy - px(rad), cx + px(rad), cy + px(rad), fill=col, outline="")
        key = C.xp_colour_key(mult)
        c.create_text(s // 2, px(21), text="\u25c6", fill=GOLD2, font=(UI, 9))
        if getattr(self, "banner_on", False):             # a reminder is waiting
            c.create_oval(s - px(17), px(5), s - px(7), px(15), fill=GOLD2, outline="#1a140c", tags=("alert",))
        c.create_text(s // 2, px(38), text=("%d%%" % round(mult * 100)) if mult is not None else "XP",
                      fill=PILL[key][1] if key != "none" else GOLD2, font=(UI, 9, "bold"))

    def draw_tabs(self):
        c = self.tabbar
        c.delete("all")
        total = int(c.cget("width"))
        h = px(28)
        gap = px(2)
        gear_w = px(40)
        n = len(TABS) - 1
        tab_w = (total - gear_w - gap * n) / float(n)
        x = 0.0
        self.tab_spans = []
        for name, text in TABS:
            w = gear_w if name == "settings" else tab_w
            on = name == self.tab
            c.create_polygon(round_points(int(x), 1, int(x + w) - 1, h + px(8), px(6), "1100"), smooth=True,
                             fill=PANEL if on else BG, outline=LINE)
            c.create_text(int(x + w / 2), h // 2 + 1, text=text, fill=GOLD2 if on else MUTED,
                          font=(UI, 10 if name != "settings" else 11))
            self.tab_spans.append((x, x + w, name))
            x += w + gap

    def tab_click(self, x):
        for x0, x1, name in self.tab_spans:
            if x0 <= x <= x1:
                if name == "settings":
                    self.open_settings()
                else:
                    self.show_tab(name)
                return

    # ======================================================= window bits
    def saved_pos(self, key, dx, dy):
        try:
            x, y = [int(v) for v in self.settings.get(key, "").split(",")]
        except ValueError:
            x, y = dx, dy
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        return max(0, min(x, sw - 80)), max(0, min(y, sh - 60))

    def start_drag(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def on_drag(self, e):
        self.root.geometry("+%d+%d" % (e.x_root - self._dx, e.y_root - self._dy))

    def end_drag(self, _e=None):
        self.settings["pos"] = "%d,%d" % (self.root.winfo_x(), self.root.winfo_y())
        self.saves.save_settings(self.settings)

    def orb_press(self, e):
        self._ox, self._oy = e.x_root - self.orb.winfo_x(), e.y_root - self.orb.winfo_y()
        self._omoved = False
        self._ostart = (e.x_root, e.y_root)

    def orb_drag(self, e):
        if abs(e.x_root - self._ostart[0]) + abs(e.y_root - self._ostart[1]) > 4:
            self._omoved = True
        if self._omoved:
            self.orb.geometry("+%d+%d" % (e.x_root - self._ox, e.y_root - self._oy))

    def orb_release(self, _e=None):
        if getattr(self, "_omoved", False):
            self.settings["orb_pos"] = "%d,%d" % (self.orb.winfo_x(), self.orb.winfo_y())
            self.saves.save_settings(self.settings)
        else:
            self.toggle_fold()

    def toggle_fold(self):
        self.close_popup()
        self.folded = not self.folded
        if self.folded:
            if not self.settings.get("orb_pos"):
                self.orb.geometry("+%d+%d" % (self.root.winfo_x(), self.root.winfo_y()))
            self.root.withdraw()
            self.orb.deiconify()
            self.orb.lift()
        else:
            self.orb.withdraw()
            self.root.deiconify()
            self.root.lift()
            if self.click_through:
                WB.set_click_through(frame_hwnd(self.root), True)

    def toggle_click_through(self):
        self.click_through = not self.click_through
        WB.set_click_through(frame_hwnd(self.root), self.click_through)
        try:
            self.root.attributes("-alpha", 0.85 if self.click_through else 0.97)
        except tk.TclError:
            pass
        hk = self.settings.get("hotkey_click", "").upper()
        self.title_lbl.config(text=("Click-through on (%s)" % hk) if self.click_through else TITLE,
                              fg=GOLD2 if self.click_through else TEXT)
        self.ct_btn.set_on(self.click_through)
        self.shell_box.recolour(outline=GOLD if self.click_through else LINE)

    def toggle_user_hidden(self):
        self.user_hidden = not self.user_hidden
        self.apply_visibility()

    def target(self):
        return self.orb if self.folded else self.root

    def apply_visibility(self):
        """Show or hide the overlay (or the orb) without taking focus from the game."""
        h = frame_hwnd(self.target())
        show = not self.user_hidden and not self.auto_hidden
        if IS_WIN and h:
            if show:
                user32.ShowWindow(h, 4)                       # show, don't activate
                user32.SetWindowPos(h, -1, 0, 0, 0, 0, 0x13)  # keep on top
            else:
                user32.ShowWindow(h, 0)
        elif not IS_WIN:
            (self.target().deiconify if show else self.target().withdraw)()

    def quit(self):
        self.end_drag()
        try:
            self.shell.stop()
        except Exception:
            pass
        self.root.destroy()

    def close_popup(self):
        if self.popup is not None:
            try:
                self.popup.destroy()
            except tk.TclError:
                pass
            self.popup = None

    def make_popup(self, title, width=W):
        """Rounded window next to the overlay, in the same style."""
        self.close_popup()
        top = tk.Toplevel(self.root)
        top.title(TITLE + " - " + title)
        top.overrideredirect(True)
        top.attributes("-topmost", True)
        top.configure(bg=KEY)
        try:
            top.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        x = self.root.winfo_x() + self.root.winfo_width() + px(6)
        if x + px(width) > self.root.winfo_screenwidth():
            x = max(0, self.root.winfo_x() - px(width) - px(30))
        top.geometry("+%d+%d" % (x, self.root.winfo_y()))
        box = RoundBox(top, BG, radius=10, pad=(0, 0), outer=KEY, fit=True)
        box.pack()
        self.title_bar(top, box.inner, title, ("\u2715", self.close_popup))
        body = tk.Frame(box.inner, bg=BG, padx=px(12), pady=px(8))
        body.pack(fill="both", expand=True)
        self.popup = top
        return body

    def title_bar(self, win, parent, title, *buttons):
        """The buddy's own title bar for a frameless window: drag it to move the window.
        buttons = (text, command), left to right. Returns the line under the bar."""
        bar = tk.Frame(parent, bg=BG, padx=px(8), pady=px(5))
        bar.pack(fill="x")
        ctrl = tk.Frame(bar, bg=BG)
        ctrl.pack(side="right")                 # packed first, so a long title never squeezes it
        for text, command in buttons:
            RButton(ctrl, text, command, small=True, width=28).pack(side="left", padx=(px(4), 0))
        gem = tk.Label(bar, text="\u25c6", bg=BG, fg=GOLD, font=F_BODY)
        gem.pack(side="left")
        name = tk.Label(bar, text=title, bg=BG, fg=TEXT, font=F_BOLD, padx=px(4))
        name.pack(side="left")
        grab = {"x": 0, "y": 0}

        def press(e):
            grab.update(x=e.x_root - win.winfo_x(), y=e.y_root - win.winfo_y())

        def drag(e):
            win.geometry("+%d+%d" % (e.x_root - grab["x"], e.y_root - grab["y"]))

        for w in (bar, gem, name):
            w.bind("<ButtonPress-1>", press)
            w.bind("<B1-Motion>", drag)
        line = tk.Frame(parent, bg=LINE, height=1)
        line.pack(fill="x")
        return line

    def make_window(self, title, close):
        """A window that stays open until you close it (Settings, Add a build), in the overlay's
        style. It starts hidden: fill .body, then call place_window. The dash rolls it up to its
        title bar, since a frameless window has no taskbar button to minimise to."""
        win = tk.Toplevel(self.root)
        win.withdraw()
        win.title(TITLE + " - " + title)        # not shown, but poll_focus knows our windows by it
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=KEY)
        try:
            win.attributes("-transparentcolor", KEY)
        except tk.TclError:
            pass
        win.protocol("WM_DELETE_WINDOW", close)     # Alt+F4
        box = RoundBox(win, BG, radius=10, pad=(0, 0), outer=KEY, fit=True)
        box.pack()
        win.rolled = False

        def roll(up=None):
            up = not win.rolled if up is None else up
            if up == win.rolled:
                return
            win.rolled = up
            if up:
                line.configure(width=win.body.winfo_width())    # the bar keeps the window's width
                win.body.pack_forget()
            else:
                win.body.pack(fill="both", expand=True)
                line.configure(width=1)

        win.roll = roll
        line = self.title_bar(win, box.inner, title, ("\u2014", roll), ("\u2715", close))
        win.body = tk.Frame(box.inner, bg=BG, padx=px(14), pady=px(10))
        win.body.pack(fill="both", expand=True)
        return win

    def place_window(self, win):
        """Show a make_window window beside the overlay, and keep its bottom edge on the screen
        when it grows (its Save and Add buttons are down there)."""
        win.update_idletasks()
        width, height = win.winfo_reqwidth(), win.winfo_reqheight()
        x = self.root.winfo_x() + self.root.winfo_width() + px(6)
        if x + width > self.root.winfo_screenwidth():
            x = max(0, self.root.winfo_x() - width - px(6))
        bottom = self.root.winfo_screenheight() - px(48)        # clear of the taskbar
        win.geometry("+%d+%d" % (x, max(0, min(self.root.winfo_y(), bottom - height))))
        last = {"h": height}

        def resized(e):
            if e.widget is not win or e.height == last["h"]:
                return
            grew, last["h"] = e.height > last["h"], e.height
            if grew and 0 < win.winfo_y() < bottom < win.winfo_y() + e.height:
                win.geometry("+%d+%d" % (win.winfo_x(), max(0, bottom - e.height)))

        win.bind("<Configure>", resized)
        win.deiconify()
        win.lift()

    def info_popup(self, title, rows, links=()):
        body = self.make_popup(title)
        for colour, text in rows:
            if colour == "h3":
                self.h3(body, text).pack(fill="x", pady=(px(8), px(2)))
            else:
                self.label(body, text=text, fg=colour).pack(fill="x", anchor="w")
        for text, command in links:
            lk = self.link(body, text, command, fg=GOLD2)
            lk.config(font=F_BODY, anchor="w")
            lk.pack(fill="x", pady=(px(8), 0))
        RButton(body, "Close", self.close_popup).pack(anchor="e", pady=(px(10), 0))

    @painted_once
    def show_tab(self, name):
        # a tab shown for the first time: draw its pages at the panel's width now, so they
        # aren't drawn again a moment after they appear
        width = self.tabs[self.tab].winfo_width() if self.tab in self.tabs else 0
        if width > 20:
            for pg in self.tab_pages.get(name, ()):
                if pg.winfo_width() <= 20 and pg.w != width:
                    pg.w = width
                    pg.render()
        self.tab = name
        for n, f in self.tabs.items():
            if n == name:
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()
        self.draw_tabs()

    def open_guide(self):
        url = self.build()["guide"]
        if url:
            webbrowser.open(url if url.startswith("http") else "https://" + url)

    # ============================================================= state
    def build(self):
        return self.data.builds[self.settings["build"]]

    def char_key(self):
        return self.state.character or ""

    def new_state(self):
        s = self.settings
        return C.LogState(self.data, s["character"], [n for n in s["my_characters"].split(",") if n],
                          s["character_since"])

    def remember_character(self, name, since):
        """Keep the character in use, and that it's yours: its level-ups can switch to it later."""
        s = self.settings
        s["character"], s["character_since"] = name, since
        mine = [n for n in s["my_characters"].split(",") if n]
        if name and name.lower() not in [n.lower() for n in mine]:
            mine.append(name)
        s["my_characters"] = ",".join(mine)
        self.saves.save_settings(s)

    def switch_character(self, name):
        """You picked a character on the main window (empty: follow whoever levels up last). Its route
        waits for the next zone: at character select the last zone is still the other character's."""
        since = time.strftime("%Y/%m/%d %H:%M:%S")
        self.remember_character(name, since)
        self.state.choose(name, since)
        with self.one_paint():
            self.load_character()
            self.refresh_all()

    def place_on_route(self):
        """After a level-up switched character: put its route at the zone you're in now."""
        st = self.state
        if st.zone and self.tracker.on_area(st.zone, st.act if st.in_campaign() else 0, remember=False):
            self.save_route()
            self.view_act = None

    def open_character_list(self):
        body = self.make_popup("Choose character")
        recent = self.state.recent_characters()
        current = self.state.fixed.lower()
        rows = [(n, "%s  (%s, level %d)" % (n, c, l)) for n, c, l in recent]
        if self.state.fixed and current not in [n.lower() for n, _c, _l in recent]:
            rows.insert(0, (self.state.fixed, self.state.fixed))
        rows.append(("", "Follow whoever levels up last"))
        for name, text in rows:
            on = name.lower() == current
            self.link(body, ("\u25c6  " if on else "\u25c7  ") + text,
                      lambda n=name: (self.close_popup(), self.switch_character(n)),
                      fg=GOLD2 if on else TEXT).pack(anchor="w", pady=px(3))
        self.label(body, text="The game log doesn't say who you log in with, only who levels up. So pick your "
                   "character here when you change. Characters you've picked before also switch by themselves "
                   "when they level up. Not listed? Level up once, or type the name in Settings (\u2699).",
                   fg=MUTED, font=F_SMALL).pack(fill="x", pady=(px(8), 0))

    def open_log(self):
        p = self.settings.get("client_path", "")
        self.tail = C.LogTail(p) if p and os.path.isfile(p) else None
        self.first_read = True

    def load_character(self):
        ch = self.char_key()
        if ch != self.loaded_char:
            self.loaded_char = ch
            self.done = self.saves.load_progress(ch)
            self.gear = self.saves.load_gear(ch)
            self.tracker = C.RouteTracker(self.data)
            self.tracker.load(self.saves.load_route(ch))
            self.route_offset = None
            self.view_stage = None
            self.load_stage_pick()
            self.pick_build_for(ch)

    def pick_build_for(self, ch):
        """Use the build you chose for this character before; if none, the one made for its class."""
        if not ch:
            return
        saved = self.saves.load_char_build(ch)
        if saved in self.data.builds:
            if saved != self.settings["build"]:
                self.apply_build(saved)
            return
        cls = self.state.char_class or self.state.seen.get(ch, ("", 0))[0]
        fits = C.builds_for_class(self.data, cls)
        if len(fits) == 1:
            self.saves.save_char_build(ch, fits[0])
            if fits[0] != self.settings["build"]:
                self.apply_build(fits[0])
                self.show_banner(["Using %s for %s (%s). Change it with \u2039 \u203a; each character "
                                  "remembers its own build." % (self.build()["name"], ch, cls)], None)
        elif len(fits) > 1:
            names = ", ".join(self.data.builds[b]["name"] for b in fits)
            self.show_banner(["Builds for a %s: %s. Pick one with \u2039 \u203a; each character remembers "
                              "its own build." % (cls, names)], None)

    def save_route(self):
        self.saves.save_route(self.char_key(), self.tracker.to_dict())

    def update_build_label(self):
        self.build_lbl.config(text=self.build()["name"])

    def apply_build(self, bid):
        self.settings["build"] = bid
        self.saves.save_settings(self.settings)
        self.view_stage = None
        self.load_stage_pick()
        self.update_build_label()
        self.refresh_all()
        if self.last_item:
            self.show_item(switch=False)

    def set_build(self, bid):
        """You picked a build: use it, and remember it for this character."""
        self.saves.save_char_build(self.char_key(), bid)
        self.apply_build(bid)

    def cycle_build(self, d):
        order = self.data.build_order
        i = order.index(self.settings["build"])
        self.set_build(order[(i + d) % len(order)])

    def open_build_list(self):
        body = self.make_popup("Choose build")
        for bid in self.data.build_order:
            b = self.data.builds[bid]
            current = bid == self.settings["build"]
            line = tk.Frame(body, bg=BG)
            line.pack(fill="x")
            row = tk.Label(line, text=("\u25c6  " if current else "\u25c7  ") + b["name"], bg=BG,
                           fg=GOLD2 if current else TEXT, font=F_BODY, anchor="w", cursor="hand2",
                           pady=px(3), padx=px(6))
            if len(self.data.build_order) > 1:
                # any build can be removed (one always stays): click x, then "Remove?" to confirm
                x = tk.Label(line, text="\u2715", bg=BG, fg=MUTED, font=F_SMALL, cursor="hand2", padx=px(6))
                x.pack(side="right")
                x.bind("<Button-1>", lambda e, bid=bid, x=x: self.remove_build_click(bid, x))
            if b.get("imported"):
                up = self.link(line, "update", lambda bid=bid: self.open_pob_import(update=bid))
                up.config(font=F_TINY, padx=px(4))
                up.pack(side="right")
                tk.Label(line, text="added  \u00b7", bg=BG, fg="#b58cff", font=F_TINY).pack(side="right")
            row.pack(side="left", fill="x", expand=True)
            row.bind("<Button-1>", lambda e, bid=bid: (self.close_popup(), self.set_build(bid)))
            row.bind("<Enter>", lambda e, w=row: w.config(bg=BTN_HOVER))
            row.bind("<Leave>", lambda e, w=row: w.config(bg=BG))
        tk.Frame(body, bg=LINE, height=1).pack(fill="x", pady=(px(6), px(4)))
        add = self.link(body, "+  Add a build from Path of Building, Maxroll or a file", self.open_pob_import,
                        fg=GOLD2)
        add.config(font=F_BODY, anchor="w", padx=px(6), pady=px(3))
        add.pack(fill="x")
        if self.removed:
            self.h3(body, "Removed").pack(fill="x", padx=px(6), pady=(px(10), px(2)))
            for bid in [x for x in self.all_order if x in self.removed]:
                line = tk.Frame(body, bg=BG)
                line.pack(fill="x")
                tk.Label(line, text=self.removed[bid]["name"], bg=BG, fg=MUTED, font=F_SMALL, anchor="w",
                         padx=px(6), pady=px(2)).pack(side="left", fill="x", expand=True)
                back = self.link(line, "bring back", lambda bid=bid: self.restore_build(bid), fg=GOLD2)
                back.config(padx=px(6))
                back.pack(side="right")

    def remove_build_click(self, bid, label):
        if getattr(label, "armed", False):
            if self.data.builds.get(bid, {}).get("imported"):
                self.remove_imported_build(bid)
            else:
                self.remove_included_build(bid)
            return
        label.armed = True
        label.config(text="Remove?", fg=RED)

    def save_removed(self):
        self.settings["removed_builds"] = ",".join(x for x in self.all_order if x in self.removed)
        self.saves.save_settings(self.settings)

    def fallback_build(self):
        """A build to switch to when yours was removed: one for your class if there is one."""
        cls = self.state.char_class or self.state.seen.get(self.settings["character"], ("", 0))[0]
        fits = C.builds_for_class(self.data, cls)
        return fits[0] if fits else self.data.build_order[0]

    def remove_included_build(self, bid):
        """Hide a build that came with the buddy. It stays in exile_buddy_data.txt, and the
        build list's Removed section brings it back."""
        if bid not in self.data.builds or len(self.data.build_order) < 2:
            return
        self.removed[bid] = self.data.builds.pop(bid)
        self.data.build_order.remove(bid)
        self.save_removed()
        self.close_popup()
        if self.settings["build"] == bid:
            self.set_build(self.fallback_build())
        self.open_build_list()

    def restore_build(self, bid):
        """Put a removed build back in its place in the list."""
        if bid not in self.removed:
            return
        self.data.builds[bid] = self.removed.pop(bid)
        self.data.build_order[:] = [x for x in self.all_order if x in self.data.builds] + \
            [x for x in self.data.build_order if x not in self.all_order]
        self.save_removed()
        self.close_popup()
        self.open_build_list()

    def remove_imported_build(self, bid):
        """Take a build you added out of the list and out of my_builds.txt."""
        try:
            P.remove(MY_BUILDS, bid)
        except OSError:
            self.report_error()
            return
        self.data.builds.pop(bid, None)
        if bid in self.data.build_order:
            self.data.build_order.remove(bid)
        self.close_popup()
        if self.settings["build"] == bid:
            self.set_build(self.fallback_build())
        self.open_build_list()

    # ======================================================= Path of Building
    def load_my_builds(self):
        """Builds you added live in my_builds.txt in your saves folder."""
        try:
            P.load_into(self.data, MY_BUILDS)
        except Exception:
            try:
                os.makedirs(SAVE_DIR, exist_ok=True)
                with open(os.path.join(SAVE_DIR, "error_log.txt"), "a", encoding="utf-8") as f:
                    f.write("Couldn't read my_builds.txt:\n" + traceback.format_exc() + "\n")
            except OSError:
                pass

    def open_pob_import(self, update=None):
        """Window to add a build from a Path of Building code or share link. With update (an
        added build's id) it reads that build's link again and shows what changed."""
        self.close_popup()
        old = self.data.builds.get(update) if update else None
        if update and not old:
            return
        if self.pob_win is not None:
            try:
                if update is None and getattr(self.pob_win, "update_id", None) is None:
                    self.pob_win.roll(False)        # the add window: keep what you typed
                    self.pob_win.deiconify()
                    self.pob_win.lift()
                    return
                self.pob_win.destroy()
            except tk.TclError:
                pass
            self.pob_win = None
        link0 = old["guide"] if old and P.find_link(old["guide"] or "") else ""
        from_file = bool(old and not link0 and (P.mobalytics_hint(old["guide"] or "") or
                                                "build file" in (old.get("skills_note") or "")))
        heading = ("Check for updates: " + old["name"]) if old else "Add a build"

        def closed():
            self.pob_win = None
            win.destroy()

        win = self.pob_win = self.make_window(heading, closed)
        win.update_id = update
        body = win.body
        if old and link0:
            intro = ("Reading the build again from its link, to show what changed since you added it. "
                     "Nothing changes until you click Update build.")
        elif from_file:
            intro = ("This build came from a build file, and Mobalytics pages can't be read. On the guide, "
                     "click Download Build File again, then click **\"From a file\"** here and pick it to see what "
                     "changed. Nothing changes until you click Update build.")
        elif old:
            intro = ("This build came from a Path of Building code, so there's no link to check. Paste its "
                     "newest code (or a link to it) and click Read build to see what changed.")
        else:
            intro = ("Paste a Maxroll guide or planner link, or a Path of Building code (in Path of "
                     "Building 2: Import/Export Build > Generate > Copy), or a pobb.in, poe.ninja, "
                     "pob.codes or poe2db link. Or click **\"From a file\"** for a build file: Mobalytics' "
                     "Download Build File, or one from the game's Build Planner.")
        self.rich_label(body, intro).pack(anchor="w", pady=(px(8), px(4)))
        box = tk.Text(body, height=4, width=60, bg=INPUT, fg=TEXT, insertbackground=GOLD2, relief="flat",
                      wrap="char", font=(UI, 9), highlightthickness=1, highlightbackground=LINE,
                      highlightcolor=GOLD, padx=px(4), pady=px(3))
        box.pack(fill="x")
        buttons = tk.Frame(body, bg=BG)
        buttons.pack(fill="x", pady=(px(6), 0))
        status = self.label(body, text="", fg=MUTED, font=F_SMALL)
        status.pack(fill="x", pady=(px(4), 0))
        result = tk.Frame(body, bg=BG)
        result.pack(fill="x")
        st = {"link": "", "job": None}

        def say(text, colour=MUTED):
            status.config(text=text, fg=colour)

        def paste():
            box.delete("1.0", "end")
            box.insert("1.0", self.read_clipboard().strip())

        def read_it():
            text = box.get("1.0", "end").strip()
            for w in result.winfo_children():
                w.destroy()
            if not text:
                say("Paste a code or a link first.", GOLD2)
                return
            link = P.find_link(text)
            if not link and P.mobalytics_hint(text):
                say(P.mobalytics_hint(text), GOLD2)
                return
            if not link:
                st["link"] = ""
                show(text)
                return
            site = link[0]
            st["link"] = (text if "://" in text else "https://" + text).split()[0]
            say("Getting the build from %s ..." % site)
            job = st["job"] = {"site": site}

            def work():
                try:
                    job["info"] = P.read_link(link)
                except P.ImportError_ as e:
                    job["problem"] = str(e)
                except Exception as e:      # shown to you below; nothing else is tried
                    job["error"] = str(e) or e.__class__.__name__

            threading.Thread(target=work, daemon=True).start()
            self.root.after(150, lambda: wait(job))

        def wait(job):
            if st["job"] is not job or not win.winfo_exists():
                return
            if "info" in job:
                form(job["info"])
            elif "problem" in job:
                say("%s (%s)" % (job["problem"], job["site"]), RED)
            elif "error" in job:
                say(("Couldn't get the build from %s (%s). Check that the link opens in your browser and try "
                     "again." % (job["site"], job["error"][:80])) + (
                    "" if job["site"] == "Maxroll" else " You can also copy the build code there and paste that."), RED)
            else:
                self.root.after(150, lambda: wait(job))

        def show(code, site=""):
            try:
                info = P.read(P.decode(code))
            except P.ImportError_ as e:
                say(str(e) + ((" (from %s)" % site) if site else ""), RED)
                return
            except Exception:
                say("That couldn't be read as a Path of Building build.", RED)
                return
            form(info)

        def from_files():
            paths = self.pick_build_files(win)
            if not paths:
                return
            for w in result.winfo_children():
                w.destroy()
            st["job"] = None
            try:
                info = P.read_build_files(P.build_files_from(paths))
            except P.ImportError_ as e:
                say(str(e), RED)
                return
            except Exception:
                say("That couldn't be read as a build file.", RED)
                return
            st["link"] = info.get("link") or ""
            form(info)

        def form(info):
            if old:
                self.pob_update_form(win, result, info, st["link"], say, update)
            else:
                self.pob_form(win, result, info, st["link"], say)

        RButton(buttons, "Paste", paste, small=True).pack(side="left")
        RButton(buttons, "Read build", read_it, small=True, on=not from_file, bold=True).pack(
            side="left", padx=(px(6), 0))
        RButton(buttons, "From a file", from_files, small=True, on=from_file, bold=from_file).pack(
            side="left", padx=(px(6), 0))
        if from_file and old["guide"].startswith("http"):
            self.link(buttons, "Open the guide", lambda: webbrowser.open(old["guide"])).pack(
                side="left", padx=(px(8), 0))
        RButton(buttons, "Cancel", closed, small=True).pack(side="right")
        self.place_window(win)
        box.focus_force()       # Windows doesn't give a frameless window the keyboard by itself
        win.pob = {"box": box, "read": read_it, "paste": paste, "status": status, "result": result, "state": st,
                   "from_files": from_files}
        if link0:
            box.insert("1.0", link0)
            read_it()
        return win

    def pick_build_files(self, win):
        """Ask which .build files (or zip) to read. Opens the game's BuildPlanner folder if it's there."""
        start = P.build_file_folder() or os.path.join(os.path.expanduser("~"), "Downloads")
        paths = filedialog.askopenfilenames(
            parent=win, title="Pick a build's .build files, or the zip Mobalytics downloads",
            initialdir=start if os.path.isdir(start) else os.path.expanduser("~"),
            filetypes=[("Build files", "*.build *.zip"), ("All files", "*.*")])
        return list(paths or [])

    def when_grid(self, result, info, values, new=()):
        """Rows of 'part name  [when]  n skills', one per skill set or planner variant."""
        grid = tk.Frame(result, bg=BG)
        grid.pack(fill="x")
        when_vars = []
        for i, s in enumerate(info["sets"]):
            v = tk.StringVar(value=values[i])
            when_vars.append(v)
            tk.Label(grid, text=s["title"][:34], bg=BG, fg=TEXT, font=F_BODY, anchor="w",
                     width=26).grid(row=i, column=0, sticky="w")
            tk.Entry(grid, textvariable=v, width=12, bg=INPUT, fg=TEXT, insertbackground=GOLD2, relief="flat",
                     font=F_BODY, highlightthickness=1, highlightbackground=LINE,
                     highlightcolor=GOLD).grid(row=i, column=1, sticky="w", pady=px(1), ipady=px(2))
            n = len(s["skills"])
            tk.Label(grid, text="%d skill%s%s" % (n, "" if n == 1 else "s", "  \u00b7  new" if i in new else ""),
                     bg=BG, fg=GOLD2 if i in new else MUTED, font=F_SMALL).grid(row=i, column=2, sticky="w",
                                                                               padx=(px(8), 0))
        self.label(result, text="Write start, level 30, act 3 or endgame (or skip to leave one out). The "
                                "Skills tab switches to each one by itself when it starts.",
                   fg=MUTED, font=F_SMALL).pack(fill="x", pady=(px(4), 0))
        self.label(result, text="Not sure? Leave the box empty. You can pick that one yourself on the Skills "
                                "tab whenever you're ready for it.",
                   fg=GOLD2, font=F_SMALL).pack(fill="x", pady=(px(2), 0))
        return when_vars

    def pob_update_form(self, win, result, info, link, say, bid):
        """After reading an added build again: what changed, and Update build."""
        for w in result.winfo_children():
            w.destroy()
        old = self.data.builds.get(bid)
        if old is None:
            say("That build isn't in the list any more.", RED)
            return
        whens = P.update_whens(old, info)
        try:
            new = P.update_build(self.data, old, info, whens, link)
        except P.ImportError_ as e:
            say(str(e), RED)
            return
        diff = P.changes(self.data, old, new)
        win.pob.update({"info": info, "changes": diff})
        row = tk.Frame(result, bg=BG)
        if not diff:
            say("Up to date: nothing has changed since you added it.", GREEN)
            row.pack(fill="x", pady=(px(10), 0))
            RButton(row, "Close", lambda: (setattr(self, "pob_win", None), win.destroy()), on=True).pack(side="right")
            return
        say("%d change%s since you added it. Check when each part starts, then Update build." % (
            len(diff), "" if len(diff) == 1 else "s"), GREEN)
        self.h3(result, "What changed").pack(fill="x", pady=(px(10), px(3)))
        for line in diff[:12]:
            self.label(result, text="\u2022 " + line, fg=TEXT, font=F_SMALL).pack(fill="x")
        if len(diff) > 12:
            self.label(result, text="...and %d more" % (len(diff) - 12), fg=MUTED, font=F_SMALL).pack(fill="x")
        names = {st["name"] for st in old["stages"]}
        when_vars = []
        if info["sets"]:
            self.h3(result, "When each part starts").pack(fill="x", pady=(px(10), px(3)))
            when_vars = self.when_grid(result, info, whens,
                                       new={i for i, s in enumerate(info["sets"]) if s["title"] not in names})

        def do_update():
            try:
                nb = P.update_build(self.data, old, info, [v.get() for v in when_vars], link)
                P.replace(MY_BUILDS, nb)
            except P.ImportError_ as e:
                say(str(e), RED)
                return
            except OSError as e:
                say("Couldn't save it: %s" % e, RED)
                return
            self.data.builds[bid] = nb
            self.pob_win = None
            win.destroy()
            if self.settings["build"] == bid:
                self.apply_build(bid)
            self.show_banner(["Updated %s: %d change%s. Your start points were kept for the parts that "
                              "are still there." % (nb["name"], len(diff), "" if len(diff) == 1 else "s")],
                             "skills")

        row.pack(fill="x", pady=(px(12), 0))
        RButton(row, "Update build", do_update, on=True, bold=True).pack(side="right")
        RButton(row, "Not now", lambda: (setattr(self, "pob_win", None), win.destroy())).pack(
            side="right", padx=(0, px(6)))
        win.pob.update({"whens": when_vars, "update": do_update})

    def pob_form(self, win, result, info, link, say):
        """After reading a build: its name, what was found, and when each skill set starts."""
        for w in result.winfo_children():
            w.destroy()
        n_sets = len(info["sets"])
        names = {"ar": "Armour", "ev": "Evasion", "es": "Energy Shield"}
        armour = " or ".join(" / ".join(names[p] for p in k.split("_")) for k in info["armour"]) or "not found"
        bits = [x for x in (info["class"], info["ascendancy"]) if x]
        part = "variant" if info.get("title") or info.get("from_file") else "skill set"
        found = "%s%s  \u00b7  %d %s%s  \u00b7  %d unique%s  \u00b7  armour: %s" % (
            " / ".join(bits) or "Class not given", ("  \u00b7  level %d" % info["level"]) if info["level"] else "",
            n_sets, part, "" if n_sets == 1 else "s", len(info["uniques"]), "" if len(info["uniques"]) == 1 else "s",
            armour)
        say("Read it. Check the name and when each %s starts, then Add build." % part, GREEN)

        def entry(parent, var, width):
            return tk.Entry(parent, textvariable=var, width=width, bg=INPUT, fg=TEXT, insertbackground=GOLD2,
                            relief="flat", font=F_BODY, highlightthickness=1, highlightbackground=LINE,
                            highlightcolor=GOLD)

        self.h3(result, "Name (from %s)" % (info.get("source") or "Path of Building")).pack(
            fill="x", pady=(px(10), px(3)))
        name_var = tk.StringVar(value=P.default_name(info))
        entry(result, name_var, 50).pack(fill="x", ipady=px(3))
        self.label(result, text=found, fg=MUTED, font=F_SMALL).pack(fill="x", pady=(px(4), 0))
        when_vars = []
        if n_sets:
            self.h3(result, "When each %s starts" % ("planner variant" if info.get("title") and not info.get(
                "from_file") else part)).pack(
                fill="x", pady=(px(10), px(3)))
            when_vars = self.when_grid(result, info, [P.first_when(info, i) for i in range(n_sets)])
        else:
            self.label(result, text="This build has no skills in it, so the Skills tab will be empty. The item "
                                    "check still works.", fg=GOLD2, font=F_SMALL).pack(fill="x", pady=(px(6), 0))

        def add():
            try:
                b = P.make_build(self.data, info, name_var.get(), [v.get() for v in when_vars], link)
                P.save(MY_BUILDS, b)
            except P.ImportError_ as e:
                say(str(e), RED)
                return
            except OSError as e:
                say("Couldn't save it: %s" % e, RED)
                return
            self.data.builds[b["id"]] = b
            self.data.build_order.append(b["id"])
            self.pob_win = None
            win.destroy()
            self.saves.save_stage_pick(self.char_key(), b["id"], None)     # left from a removed build of that name
            self.set_build(b["id"])
            self.show_banner(["Added %s. Skills come from its %s; the item check values the stats on its "
                              "gear. Each character remembers its build." % (
                                  b["name"], "variants" if info.get("from_file") else
                                  "planner variants" if info.get("title") else "PoB skill sets")],
                             "skills")

        row = tk.Frame(result, bg=BG)
        row.pack(fill="x", pady=(px(12), 0))
        RButton(row, "Add build", add, on=True, bold=True).pack(side="right")
        win.pob.update({"name": name_var, "whens": when_vars, "add": add, "info": info})

    # ===================================================== status and XP
    def refresh_all(self):
        """Redraw everything that follows the game (a new zone, a level-up, another build).
        Each part is one canvas redrawn in one go: no widget is created, destroyed or resized,
        except when a card needs more or fewer lines; those are all applied in one paint."""
        with self.one_paint():
            self.refresh_status()
            self.refresh_route()
            self.refresh_xp()
            self.refresh_skills()

    def xp_now(self):
        st = self.state
        if st.is_town_or_hideout():
            return None
        return C.xp_multiplier(st.char_level, st.area_level)

    def xp_key(self):
        """Colour of your XP here: full, mild, heavy, severe, or none (no XP, or not known)."""
        st = self.state
        if st.is_town_or_hideout() and st.area_code:
            return "none"
        return C.xp_colour_key(self.xp_now())

    def xp_line(self):
        """The zone card's XP line, and its warning when this zone costs you XP."""
        st = self.state
        mult = self.xp_now()
        if st.is_town_or_hideout() and st.area_code:
            return "Town / hideout: no monsters, no XP", ""
        if mult is None:
            return ("XP: pick your character in Settings (\u2699)" if not st.char_level
                    else "XP: enter a zone to see it"), ""
        lo, hi = C.full_xp_range(st.char_level)
        line = "XP here %d%%  \u00b7  full XP in area levels %d\u2013%d" % (round(mult * 100), lo, hi)
        if mult >= 0.9:
            return line, ""
        gap = st.area_level - st.char_level
        why = ("zone is %d levels above you" % gap) if gap > 0 else ("you are %d levels above the zone" % -gap)
        return line, "\u26a0 This zone costs XP: %d%% (%s)" % (round(mult * 100), why)

    def refresh_status(self):
        mult = self.xp_now()
        key = C.xp_colour_key(mult)
        self.pill.set(("XP %d%%" % round(mult * 100)) if mult is not None else "XP \u2013", *PILL[key])
        self.now.render()
        self.draw_orb(mult)

    def draw_now(self, p):
        """The zone card: where you are, your character, XP here, then any warning or reminder."""
        st = self.state
        pad_x, pad_y = px(10), px(6)
        x1 = p.cw - pad_x
        inner = x1 - pad_x
        card = p.create_polygon(round_points(0, 0, p.cw - 1, px(20), px(8)), smooth=True, fill=CARD,
                                outline=LINE)
        zone, meta = st.where_parts()
        zone = zone or "Enter a zone in the game"
        pieces = [("text", zone, F_ZONE, GOLD2, ())]
        if meta:
            pieces.append(("text", meta, F_SMALL, MUTED, ()))
        p.named["zone"], p.named["meta"] = zone, meta
        y = pad_y + p.flow(pad_x, pad_y, inner, pieces, gap=px(8))
        who = (st.character or "Waiting for your character") + \
            (("  \u00b7  Level %d" % st.char_level) if st.char_level else "")
        w, h, _item = p.text(pad_x, y, who, F_SMALL, TEXT, width=inner - px(60), name="status")
        p.link(pad_x + w + px(10), y, "switch", "switch_char", self.open_character_list, fg=GOLD)
        y += h
        line, warn = self.xp_line()
        y += p.text(pad_x, y, line, F_SMALL, XP_COLOURS[self.xp_key()], width=inner, name="xp")[1]
        p.y = y
        if warn:
            p.y += px(4)
            p.note(warn, RED, fg="#ffb3a6", x=pad_x, x1=x1, name="warn", after=0)
        hu = self.headsup()
        if hu:
            p.y += px(4)
            self.draw_headsup(p, hu, pad_x, x1)
        if self.banner_on:
            # reminders and build suggestions: click to open the tab they're about, x to close
            p.y += px(4)
            y0, _y1 = p.note(self.banner_text, GOLD, fg=GOLD2, x=pad_x, x1=x1, right=px(14),
                             tags=("banner",), name="banner", after=0)
            p.clickable("banner", self.open_banner)
            p.link(x1 - px(5), y0 + px(2), "\u2715", "banner_x", self.hide_banner, anchor="ne")
        p.y += pad_y
        p.coords(card, *round_points(0, 0, p.cw - 1, p.y - 1, px(8)))

    # ======================================================= zone heads-up
    def headsup(self):
        """What the route says about the zone you're in: what to do there, its rewards (ticked
        or not), the gem you're given and where to go next; plus rewards you left behind
        in the act you just left. None when there's nothing to say (or heads-ups are off)."""
        if self.settings.get("headsup", "1") != "1":
            return None
        route, pos = self.data.route, self.tracker.pos
        step = route[pos] if 0 <= pos < len(route) else None
        if step and step["key"] != C.norm_zone(self.state.zone):
            step = None                              # not on the route (hideout, maps...)
        key = step["id"] if step else "act"
        if self.headsup_hidden == key:
            return None
        lines = []
        if self.act_warning:
            lines.append(("missed", self.act_warning, None))
        if step:
            if step["note"]:
                lines.append(("do", step["note"], None))
            for rw in self.route_rewards.get(step["id"], []):
                got = rw["id"] in self.done
                lines.append(("got" if got else "reward", "%s %s  \u00b7  %s" % (
                    "\u2713" if got else "\u2605", rw["gives"], rw["task"]), rw["id"]))
            if step["gift"]:
                lines.append(("gift", "\u25c6 " + step["gift"], None))
            nxt = route[pos + 1] if pos + 1 < len(route) else None
            if nxt and any(k in ("do", "reward", "got", "gift") for k, _t, _r in lines):
                lines.append(("next", "Then: %s%s" % (nxt["zone"], (" (Act %d)" % nxt["act"])
                                                      if nxt["act"] != step["act"] else ""), None))
        if not lines:
            return None
        return {"key": key, "zone": step["zone"] if step else "", "lines": lines}

    def draw_headsup(self, p, hu, x0, x1):
        """The heads-up box in the zone card: blue bar, a title, its lines. Click a reward to
        tick it; x hides the heads-up until you move on."""
        colour = {"missed": "#ffb3a6", "do": TEXT, "reward": "#ffc08a", "got": GREEN, "gift": "#9fe29c",
                  "next": MUTED}
        y0 = p.y
        box = p.create_rectangle(x0, y0, x1, y0 + 1, fill=NOTE, outline="")
        strip = p.create_rectangle(x0, y0, x0 + px(3), y0 + 1, fill=HEADSUP_BAR, outline="")
        tx = x0 + px(11)
        width = x1 - tx - px(8)
        title = "HEADS-UP" + ("  \u00b7  " + hu["zone"].upper() if hu["zone"] else "")
        y = y0 + px(3) + p.text(tx, y0 + px(3), title, F_TINY_BOLD, HEADSUP, width=width - px(14))[1]
        p.link(x1 - px(5), y0 + px(1), "\u2715", "hu_x", self.hide_headsup, anchor="ne")
        for kind, text, rid in hu["lines"]:
            tags = ("hu_rw:%s" % rid,) if rid else ()
            _w, h, item = p.text(tx, y, text, F_SMALL, colour[kind], width=width, tags=tags)
            if rid:
                p.clickable(tags[0], lambda r=rid: self.toggle_reward(r),
                            [(item, {"fill": colour[kind]}, {"fill": GOLD2})])
            y += h
        y1 = y + px(4)
        p.coords(box, x0, y0, x1, y1)
        p.coords(strip, x0, y0, x0 + px(3), y1)
        p.y = y1
        p.named["headsup"] = [(k, t) for k, t, _r in hu["lines"]]

    def hide_headsup(self):
        hu = self.headsup()
        self.headsup_hidden = hu["key"] if hu else None
        self.act_warning = ""
        self.now.render()

    def note_act_change(self, old_act):
        """You moved on to a later act: warn about the rewards still unticked in the one you left."""
        new_act = self.tracker.current_act()
        if old_act and new_act > old_act:
            left = [r for r in C.rewards_for_act(self.data, old_act) if r["id"] not in self.done]
            self.act_warning = ("\u26a0 You left Act %d with %d reward%s not ticked: %s." % (
                old_act, len(left), "" if len(left) == 1 else "s",
                "; ".join("%s (%s)" % (r["gives"], r["zone"]) for r in left[:3]) + (" ..." if len(left) > 3 else "")
            )) if left else ""
        else:
            self.act_warning = ""

    def refresh_xp(self):
        self.xp_page.render()

    def draw_xp(self, p):
        """XP tab: a card with your XP here, then XP by area level around the zone you're in."""
        st = self.state
        mult = self.xp_now()
        key = self.xp_key()
        fill, edge = self.xp_card_colours = XP_CARD[key]
        card = p.create_polygon(round_points(0, 0, p.cw - 1, px(20), px(8)), smooth=True, fill=fill,
                                outline=edge)
        pad, col = px(10), px(92)
        big = ("%d%%" % round(mult * 100)) if mult is not None else "\u2013"
        p.named["big"] = big
        p.create_text(pad + col // 2, pad, text=big, font=F_BIG, fill=XP_COLOURS[key], anchor="n")
        p.create_text(pad + col // 2, pad + p.ls(F_BIG), text="XP HERE", font=F_TINY, fill=MUTED, anchor="n")
        left_h = p.ls(F_BIG) + p.ls(F_TINY)
        rx = pad + col + px(12)
        zone, _meta = st.where_parts()
        if not st.char_level:
            rows = [("meta", "Your level isn't known yet.", TEXT),
                    ("desc", "Pick your character in Settings (\u2699), or level up once.", TEXT)]
        else:
            lo, hi = C.full_xp_range(st.char_level)
            rows = [("meta", ("Area level %d  \u00b7  you are level %d" % (st.area_level, st.char_level))
                     if st.area_level else "You are level %d" % st.char_level, TEXT),
                    ("desc", "Full XP in area levels %d\u2013%d" % (lo, hi), GREEN)]
        rows.append(("zone", zone, MUTED))
        ry = pad
        for name, text, fg in rows:
            if text:
                ry += p.text(rx, ry, text, F_SMALL, fg, width=p.cw - rx - pad, name=name)[1] + px(2)
        h = max(pad + left_h, ry - px(2)) + pad
        p.coords(card, *round_points(0, 0, p.cw - 1, h, px(8)))
        p.y = h + 1
        if not st.char_level:
            return
        p.h3("XP by area level", before=px(10), after=px(4))
        centre = st.area_level if (mult is not None and st.area_level) else st.char_level
        n_rows = 13
        first = max(1, centre - n_rows // 2)
        rh = px(16)
        width = p.cw
        x_track, x_end = px(34), width - px(44)
        for i, lvl in enumerate(range(first, first + n_rows)):
            y = p.y + i * rh
            m = C.xp_multiplier(st.char_level, lvl)
            k = C.xp_colour_key(m)
            cur = lvl == st.area_level and mult is not None
            if cur:
                p.create_polygon(round_points(0, y + 1, width - 1, y + rh - 1, px(4)), smooth=True,
                                 fill=HILITE, outline=HILITE)
            p.create_text(px(26), y + rh // 2, text=str(lvl), anchor="e", font=(UI, 8, "bold" if cur else "normal"),
                          fill=GOLD2 if cur else MUTED)
            ty0, ty1 = y + rh // 2 - px(4), y + rh // 2 + px(4)
            p.create_polygon(round_points(x_track, ty0, x_end, ty1, px(4)), smooth=True,
                             fill="#29251f", outline="#29251f")
            fill_to = x_track + max(px(4), int((x_end - x_track) * m))
            p.create_polygon(round_points(x_track, ty0, fill_to, ty1, px(4)), smooth=True,
                             fill=XP_BAR[k], outline=XP_BAR[k])
            p.create_text(width - px(4), y + rh // 2, text="%d%%" % round(m * 100), anchor="e",
                          font=(UI, 8, "bold" if cur else "normal"), fill=GOLD2 if cur else MUTED)
            p.rows.append({"level": lvl, "pct": round(m * 100), "current": cur})
        p.y += n_rows * rh
        p.para("Full XP while the area level is within %d of yours (3 + 1 per 16 levels); past that it "
               "drops fast. Towns and hideouts give none." % C.xp_safe(st.char_level),
               F_TINY, MUTED, before=px(8), after=px(4), name="help")

    # ============================================================ skills
    def load_stage_pick(self):
        """The stage you chose to follow with this character and build (None: it switches by itself)."""
        self.stage_pick = self.saves.load_stage_pick(self.char_key(), self.settings["build"])

    def stage_picked(self):
        """Index of the stage you chose to follow, or None."""
        return C.find_stage(self.build(), self.stage_pick)

    def stage_now(self):
        """The stage you're following: the one you picked, otherwise the one for where you are."""
        picked = self.stage_picked()
        return self.stage_auto() if picked is None else picked

    def stage_auto(self):
        b = self.build()
        if not b["stages"]:
            return 0
        act = self.tracker.current_act() or self.state.act or 1
        endgame = self.tracker.endgame or self.state.in_endgame_area()
        return C.current_stage(b, self.state.char_level, act, endgame)

    def pick_stage(self, i):
        self.view_stage = i
        self.refresh_skills()

    def set_stage_pick(self, i):
        """Follow stage i until you change it, or (None) let it switch by itself again."""
        self.stage_pick = None if i is None else (i, C.plain_name(self.build()["stages"][i]["name"]))
        self.saves.save_stage_pick(self.char_key(), self.settings["build"], self.stage_pick)
        self.follow_stage()

    def follow_stage(self):
        self.view_stage = None
        self.refresh_skills()

    def refresh_skills(self):
        self.skills_page.render()

    def draw_skills(self, p):
        """Skills tab: the guide's stages as buttons, then the skills and supports of the one
        you're at (or picked), its rotation, and when the next setup starts."""
        b = self.build()
        stages = b["stages"]
        if not stages:
            p.h3("Skills", name="title")
            p.para("This build has no skill stages yet. They're 'stage' and 'skill' lines in "
                   "exile_buddy_data.txt (see the README), or ask for them to be added.",
                   F_SMALL, MUTED, name="sub")
            if b["skills_note"]:
                p.para(b["skills_note"], F_TINY, MUTED, before=px(6), after=px(4), name="src")
            return
        now, picked = self.stage_now(), self.stage_picked()
        idx = self.view_stage if self.view_stage is not None and self.view_stage < len(stages) else now
        st = stages[idx]
        buttons = [("button", sg["name"] + ("  \u25cf" if (i == now and i != idx) else ""), i == idx,
                    "stage:%d" % i, lambda i=i: self.pick_stage(i)) for i, sg in enumerate(stages)]
        p.y += p.flow(0, 0, p.cw, buttons) + px(8)
        title_w = None
        if idx != now:
            lw, _lh = p.link(p.cw, p.y, "\u21ba Back to my stage", "back", self.follow_stage, fg=GOLD2,
                             anchor="ne")
            title_w = p.cw - lw - px(8)
        p.h3(st["name"] + " setup", width=title_w, after=px(1), name="title")
        lvl = self.state.char_level
        if idx == now and picked is not None:
            sub = "You picked this one, so it stays until you change it. Gold = new in this stage."
        elif idx == now and st["cond"][0] == "pick":
            sub = "This one has no start, so pick the one you're on. Gold = new in this stage."
        elif idx == now:
            sub = "Your stage now (%s%s). Gold = new in this stage." % (
                C.stage_start(st), (", you're level %d" % lvl) if lvl else "")
        else:
            sub = "Looking at another stage (%s). Gold = new in this stage." % C.stage_start(st)
        p.para(sub, F_SMALL, MUTED, after=px(6), name="sub")
        follow = []
        if idx != now:
            follow.append(("button", "Follow this one", False, "follow", lambda: self.set_stage_pick(idx)))
        if picked is not None:
            follow.append(("button", "Switch automatically", False, "auto", lambda: self.set_stage_pick(None)))
        if follow:
            p.y += p.flow(0, p.y, p.cw, follow) + px(8)
        elif len(stages) > 1:
            later = {sg["cond"][0] for sg in stages[now + 1:]}
            how = "The next ones have no start, so click the one you're on above when you're ready." \
                if later == {"pick"} else "Switches by itself as you level. To follow another one, click it above."
            p.para(how, F_TINY, MUTED, after=px(6), name="how")
        new_sk, new_sup = C.stage_changes(b, idx)
        for sk in st["skills"]:
            key = sk["name"].lower()
            new = key in new_sk
            pieces = [("text", sk["name"], F_BOLD, GOLD2 if new else TEXT, ())]
            if new:
                pieces.append(("chip", "NEW", GOLD, DARK_TEXT, ()))
            if sk["tag"]:
                pieces.append(("text", sk["tag"], F_TINY, MUTED, ()))
            sups = []
            for sup in sk["supports"]:
                kind = "newsup" if (new or sup.lower() in new_sup.get(key, set())) else "support"
                sups.append((sup, kind))
                pieces.append(("chip", sup, CHIP[kind][0], CHIP[kind][1], ()))
            p.y += p.flow(0, p.y, p.cw, pieces) + px(5)
            p.rows.append({"skill": sk["name"], "new": new, "supports": sups})
        if st["rotation"]:
            p.h3("Rotation", before=px(4), after=px(4), name="rot_title")
            for n, step in enumerate(st["rotation"], 1):
                p.note("%d.  %s" % (n, step), GOLD)
            p.named["rotation"] = list(st["rotation"])
        if idx == now and picked is None and now + 1 < len(stages):
            nxt = stages[now + 1]
            p.para("Next setup: %s (%s)." % (nxt["name"], C.stage_start(nxt)), F_SMALL, MUTED,
                   before=px(4), name="next")
        if b["skills_note"]:
            p.para(b["skills_note"], F_TINY, MUTED, before=px(6), after=px(4), name="src")

    # ============================================================ banner
    def show_banner(self, lines, tab="skills"):
        self.banner_text = "\n".join(lines)
        self.banner_tab = tab
        self.banner_on = True
        self.now.render()
        self.draw_orb(self.xp_now())

    def hide_banner(self):
        self.banner_on = False
        self.now.render()
        self.draw_orb(self.xp_now())

    def open_banner(self):
        with self.frozen():                     # new tab and smaller card: one paint
            if self.banner_tab in ("update", "update_notes"):
                self.hide_banner()
                if self.banner_tab == "update":
                    self.open_settings()
                else:
                    webbrowser.open(U.PAGE)
                return
            if self.banner_tab:
                if self.banner_tab == "skills":
                    self.view_stage = None
                    self.refresh_skills()
                self.show_tab(self.banner_tab)
            self.hide_banner()

    # ============================================================= route
    def current_act(self):
        return self.view_act or self.tracker.current_act() or self.state.act or 1

    def pick_act(self, a):
        self.view_act = a
        self.route_offset = None
        self.refresh_route()

    def step_act(self, d):
        acts = sorted(self.data.acts)
        self.pick_act(min(max(self.current_act() + d, acts[0]), acts[-1]))

    def scroll_route(self, units):
        """Scroll the route list (the mouse wheel does the same: 3 units a notch)."""
        self.route_page.wheel(units)

    def route_scrolled(self, page):
        self.route_offset = page.top()          # you scrolled: keep your place until you move zone

    def follow_route(self, page):
        """After the list is drawn: keep the place you scrolled to, or else show the step
        you're on in the game with one step above it."""
        if self.route_offset is not None:
            page.scroll_to(self.route_offset)
            return
        rows = page.rows
        here = [i for i, r in enumerate(rows) if r["idx"] == self.tracker.pos]
        page.scroll_to(rows[here[0] - 1]["y0"] if here and here[0] > 0 else 0)

    def refresh_route(self):
        act = self.current_act()
        for a, b in self.act_btns.items():
            b.set_on(a == act)
        self.route_head.render()
        self.route_page.render()

    def draw_route_head(self, p):
        """Above the list: the act's name, the build's notes for it, and rewards you missed."""
        act = self.current_act()
        name = self.data.acts.get(act, {}).get("name", "Act %d" % act)
        p.h3(name + " route", after=px(4), name="title")
        for text in C.build_notes(self.build(), act):
            p.note(text, GOLD)
        missed = C.missed_rewards(self.data, self.state.act or self.tracker.current_act() or 1, self.done)
        if missed:
            f = missed[0]
            p.note("\u26a0 %d reward%s from earlier acts not ticked (e.g. Act %d %s: %s)" % (
                len(missed), "" if len(missed) == 1 else "s", f["act"], f["zone"], f["gives"]),
                RED, fg="#ffb3a6", name="missed")

    def draw_route(self, p):
        act = self.current_act()
        for n, st in enumerate(C.route_for_act(self.data, act), 1):
            self.draw_step(p, st, n)
        p.para("Acts 5\u20136: Maxroll hasn't written these yet, so this route follows other 1.0 guides."
               if act >= 5 else
               "Route: Maxroll's campaign walkthrough. Click a zone or a \u2605 reward to tick it.",
               F_TINY, MUTED, before=px(6), after=px(4), name="source")

    def draw_step(self, p, st, number):
        """One step of the route: a numbered circle (a tick when done), the zone, its note,
        the gem you're given and the rewards to pick up. Click the step to tick it, or a
        reward to tick that; under the mouse the row lights up (one colour change)."""
        status = self.tracker.status(st)
        here, done = status == "here", status in ("done", "skipped")
        optional = "opt" in st["flags"]
        tag = "step:%s" % st["id"]
        pad, size = px(4), px(22)
        tx = pad + size + px(6)
        width = p.cw - tx - pad
        y0 = p.y
        back = p.create_rectangle(0, y0, p.cw, y0 + 1, fill=HILITE if here else PANEL, outline="", tags=(tag,))
        look = "opt" if (status == "todo" and optional) else status
        fill, fg = CIRCLE[look]
        cy = y0 + pad
        p.create_oval(pad + px(1), cy + px(1), pad + size - px(1), cy + size - px(1), fill=fill,
                      outline=GOLD2 if here else fill, width=px(2) if here else 1, tags=(tag,))
        glyph = {"done": "\u2713", "skipped": "\u21b7"}.get(status, str(number))
        p.create_text(pad + size // 2, cy + size // 2, text=glyph, fill=fg, font=(UI, 8, "bold"), tags=(tag,))
        pieces = [("text", st["zone"], F_BOLD if here else (F_STRIKE if done else F_BODY),
                   GOLD2 if here else (MUTED if done else TEXT), (tag,))]
        if here:
            pieces.append(("chip", "HERE", GOLD, DARK_TEXT, (tag,)))
        notes = [t for t, on in (("town", "town" in st["flags"]), ("optional", optional),
                                 ("skipped", status == "skipped")) if on]
        if notes:
            pieces.append(("text", "(" + ", ".join(notes) + ")", F_TINY, MUTED, (tag,)))
        y = cy + p.flow(tx, cy + px(1), width, pieces, gap=px(6)) + px(1)
        if st["note"]:
            y += p.text(tx, y, st["note"], F_SMALL, MUTED, width=width, tags=(tag,))[1]
        if st["gift"]:
            y += px(2)
            y += p.chip(tx, y, "\u25c6 " + st["gift"], *CHIP["dim" if done else "gem"], tags=(tag,))[1]
        rewards = []
        for rw in self.route_rewards.get(st["id"], []):
            got = rw["id"] in self.done
            rtag = "rw:%s" % rw["id"]
            look = CHIP["done" if got else "perm"]
            y += px(2)
            chip_w, chip_h, box = p.chip(tx, y, ("\u2713 " if got else "\u2605 ") + rw["gives"], *look,
                                         tags=(rtag,))
            if width - chip_w - px(6) >= px(110):          # the task beside the chip
                task_h = p.text(tx + chip_w + px(6), y + px(1), rw["task"], F_TINY, MUTED,
                                width=width - chip_w - px(6), tags=(rtag,))[1]
                y += max(chip_h, task_h + px(1))
            else:                                           # no room: under it
                y += chip_h
                y += p.text(tx, y, rw["task"], F_TINY, MUTED, width=width, tags=(rtag,))[1]
            p.clickable(rtag, lambda rid=rw["id"]: self.toggle_reward(rid),
                        [(box, {"outline": look[0]}, {"outline": GOLD2})])
            rewards.append({"id": rw["id"], "got": got, "gives": rw["gives"]})
        y1 = max(y, cy + size) + pad
        p.coords(back, 0, y0, p.cw, y1)
        p.clickable(tag, lambda s=st: self.toggle_step(s),
                    [] if here else [(back, {"fill": PANEL}, {"fill": ROW_HOVER})])
        p.rows.append({"id": st["id"], "idx": st["idx"], "zone": st["zone"], "status": status, "glyph": glyph,
                       "number": number, "y0": y0, "y1": y1, "rewards": rewards, "tag": tag})
        p.y = y1 + 1

    def toggle_step(self, st):
        """Tick or untick a step: the route list is redrawn in one go, in the same place."""
        self.tracker.toggle(st)
        self.save_route()
        self.route_page.render()

    def toggle_reward(self, rid):
        """Tick or untick a reward (and update the missed-rewards warning above the list)."""
        if rid in self.done:
            self.done.discard(rid)
        else:
            self.done.add(rid)
        self.saves.save_progress(self.char_key(), self.done)
        with self.one_paint():
            self.route_head.render()
            self.route_page.render()
            self.now.render()                   # the heads-up shows the zone's rewards too

    # =========================================================== item card
    @painted_once
    def show_tooltip(self, rarity, name, base, cls, verdict, colour, lines, switch=True):
        bg = RARITY_BG.get(rarity, RARITY_BG["Normal"])
        fg = RARITY.get(rarity, RARITY["Normal"])
        self.tip_card.recolour(fill=bg)
        self.tip_text.config(bg=bg)
        self.tip_name.config(text=name, fg=fg)
        self.tip_base.config(text=base, fg=fg)
        self.tip_cls.config(text=cls)
        # optional lines are re-packed in order just above the separator
        self.tip_base.pack_forget()
        self.tip_cls.pack_forget()
        if base:
            self.tip_base.pack(fill="x", before=self.tip_sep)
        if cls:
            self.tip_cls.pack(fill="x", before=self.tip_sep)
        if verdict:
            self.tip_verdict.set(verdict, *VERDICT.get(colour, VERDICT["grey"]))
            self.tip_verdict.pack(before=self.tip_text, pady=(0, px(4)))
        else:
            self.tip_verdict.text = ""
            self.tip_verdict.pack_forget()
        t = self.tip_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        for i, (kind, text) in enumerate(lines):
            t.insert("end", text + ("\n" if i < len(lines) - 1 else ""), (kind, "center"))
        t.configure(state="disabled")
        t.yview_moveto(0)
        for w in self.slot_btns.winfo_children():
            w.destroy()
        if switch:
            self.show_tab("item")

    def show_message(self, title, texts, kind="info", switch=True):
        self.show_tooltip("Currency", title, "", "", "", "grey", [(kind, x) for x in texts], switch)

    def read_clipboard(self):
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ""

    def handle_text(self, text):
        if not text.startswith("Item Class:"):
            return False
        item = C.parse_item(text)
        if not item:
            return False
        self.last_item = item
        self.show_item()
        return True

    def check_clipboard(self):
        if not self.handle_text(self.read_clipboard()):
            self.show_message("No item copied", ["Hover an item in the game, press Ctrl+C, then try again."])

    @painted_once
    def show_item(self, switch=True):
        res = C.evaluate(self.last_item, self.data, self.build(), self.state.act,
                         self.state.char_level, self.gear)
        self.show_tooltip(res["rarity"], res["name"], res["base"], res["cls"],
                          res["verdict"], res["colour"], res["lines"], switch)
        for s in res["slots"]:
            RButton(self.slot_btns, "Save as " + C.SLOT_NAMES[s], lambda s=s: self.save_gear(s),
                    small=True, on=(s == res.get("best") and len(res["slots"]) > 1)).pack(side="left", padx=(0, px(4)))

    def save_gear(self, slot):
        if not self.last_item:
            return
        self.saves.save_gear(self.char_key(), slot, self.last_item.raw)
        self.gear[slot] = self.last_item.raw
        self.show_message("Saved", ["%s is now your %s." % (self.last_item.title(), C.SLOT_NAMES[slot]),
                                    "New items for that slot are compared with it."])

    def show_gear(self):
        rows = [(MUTED, "Saved gear for " + (self.char_key() or "(no character yet)"))]
        for s in C.ALL_SLOTS:
            txt = self.gear.get(s)
            it = C.parse_item(txt) if txt else None
            if it:
                sc = C.score(C.stat_values(it, self.data), self.build())
                rows.append((RARITY.get(it.rarity, TEXT), "%s:  %s   (score %s)" % (
                    C.SLOT_NAMES[s].capitalize(), it.title(), C.fmt_num(sc))))
            else:
                rows.append((MUTED, "%s:  -" % C.SLOT_NAMES[s].capitalize()))
        self.info_popup("My gear", rows)

    def show_build_info(self):
        b = self.build()
        rows = [(GOLD2, b["name"]), (TEXT, "Guide: " + (b["guide"] or "none")),
                (TEXT, ("poe2filter.com rules: poe2filter rules\\" + b["filter"]) if b["filter"]
                 else "poe2filter.com rules: the buddy makes them (Filter rules below)"),
                (TEXT, "Armour: " + (b["armour_note"] or ", ".join(b["armour"]) or "any")),
                ("h3", "Uniques it wants")]
        rows += [(RARITY["Unique"], "\u2022 %s%s: %s" % (u[0], (" (%s)" % u[1]) if u[1] else "", u[2]))
                 for u in b["uniques"]] or [(MUTED, "-")]
        if b.get("imported"):
            order = self.data.stat_order + ["pdps", "edps", "cdps", "def_ar", "def_ev", "def_es"]
            keys = [k for k in order if b["weights"].get(k)]
            rows += [("h3", "Stats the item check values"),
                     (TEXT, ", ".join(C.stat_label(self.data, k)[0] for k in keys) or "-"),
                     (MUTED, "Added by you, kept in %s\\my_builds.txt (edit the 'w' lines there to "
                             "change the values). Remove it with the x in the build list." % SAVE_SHOWN)]
            bid = b["id"]
            self.info_popup("Build", rows, [("Filter rules", self.open_filter_rules),
                                            ("Vendor regex", self.copy_regex),
                                            ("\u21bb  Check for updates", lambda: self.open_pob_import(update=bid))])
            return
        self.info_popup("Build", rows, [("Filter rules", self.open_filter_rules),
                                        ("Vendor regex", self.copy_regex)])

    def copy_text(self, text, button=None):
        """Put text on the clipboard for you to paste (only when you click Copy). The buddy notes
        the clipboard's new state, so its own copy isn't read back as an item."""
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.last_seq = clipboard_seq()
        if button is not None:
            try:
                button.set_text("Copied")
                self.root.after(1500, lambda: button.winfo_exists() and button.set_text("Copy"))
            except (tk.TclError, AttributeError):
                pass

    def copy_regex(self):
        """The build's vendor searches: the hand-made one if it has one, then one each for its
        weapons, its armour and jewellery, made from what the item check values."""
        b = self.build()
        found = ([{"title": "Hand-made for this build", "query": b["regex"], "stats": [], "left_out": []}]
                 if b["regex"] else []) + R.vendor_regexes(self.data, b)
        body = self.make_popup("Vendor regex")
        self.label(body, text=b["name"], fg=GOLD2).pack(fill="x", anchor="w")
        if not found:
            self.label(body, text="This build has no item check values to search for.", fg=MUTED).pack(fill="x")
        for r in found:
            self.h3(body, r["title"]).pack(fill="x", pady=(px(8), px(2)))
            row = tk.Frame(body, bg=BG)
            row.pack(fill="x")
            btn = RButton(row, "Copy", None, small=True)
            btn.command = lambda q=r["query"], b_=btn: self.copy_text(q, b_)
            btn.pack(side="right", anchor="n", padx=(px(6), 0))
            self.label(row, text=r["query"], fg=TEXT, font=F_SMALL, wraplength=px(W - 70)).pack(
                side="left", fill="x", expand=True, anchor="w")
            if r["stats"]:
                self.label(body, text="Looks for: " + ", ".join(r["stats"]), fg=MUTED, font=F_SMALL).pack(fill="x")
            if r["left_out"]:
                self.label(body, text="Left out (250-character limit): " + ", ".join(r["left_out"]),
                           fg=MUTED, font=F_SMALL).pack(fill="x")
        self.label(body, text="Paste one in a vendor's search box (or your stash's) with Ctrl+V. Items with "
                              "at least one of those stats light up; the weapon and armour ones only on this "
                              "build's weapon and armour types.", fg=MUTED, font=F_SMALL).pack(
            fill="x", pady=(px(10), 0))
        self.popup_regexes = found
        RButton(body, "Close", self.close_popup).pack(anchor="e", pady=(px(10), 0))

    def rules_path(self, b):
        """The build's poe2filter.com rules: the hand-made file if it has one, otherwise made now
        (so they follow the build's updates) and saved in the "filter rules" folder of your saves."""
        if b.get("filter"):
            path = os.path.join(RULES_DIR, b["filter"])
            if os.path.isfile(path) and FROZEN:     # packed in the .exe: copy it out where you can open it
                out_dir = os.path.join(SAVE_DIR, "poe2filter rules")
                os.makedirs(out_dir, exist_ok=True)
                out = os.path.join(out_dir, b["filter"])
                shutil.copyfile(path, out)
                return out, False
            if os.path.isfile(path):
                return path, False
        os.makedirs(MY_RULES_DIR, exist_ok=True)
        path = os.path.join(MY_RULES_DIR, R.rules_file_name(b))
        with open(path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(R.filter_rules(self.data, b))
        return path, True

    def open_filter_rules(self):
        b = self.build()
        try:
            path, made = self.rules_path(b)
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except OSError:
            self.report_error()
            return
        body = self.make_popup("Filter rules")
        self.label(body, text=b["name"], fg=GOLD2).pack(fill="x", anchor="w")
        self.label(body, text=("Made by the buddy from this build's weapon types, armour type and uniques, "
                               "in the same Mythic colours as the hand-made ones. It's made again each "
                               "time you open this, so it follows the build's updates.") if made else
                   "Hand-made for this build from its guide.", fg=TEXT, font=F_SMALL).pack(
            fill="x", pady=(px(6), 0))
        where = (SAVE_SHOWN + path[len(SAVE_DIR):]) if path.startswith(SAVE_DIR) else \
            os.path.relpath(path, ROOT_DIR) if path.startswith(ROOT_DIR) else path
        self.label(body, text=where, fg=MUTED, font=F_SMALL).pack(fill="x", pady=(px(4), 0))
        self.label(body, text="On poe2filter.com: Custom Rules tab > Free-text Rules, paste, then Insert At "
                              "Top. Show rules only, so they never hide a drop.", fg=MUTED, font=F_SMALL).pack(
            fill="x", pady=(px(6), 0))
        self.h3(body, "On the Presets tab too").pack(fill="x", pady=(px(10), px(2)))
        lines = R.preset_lines(b, self.state.char_level or 0)
        for line in lines:
            self.label(body, text=line, fg=MUTED if line.startswith("(") else TEXT, font=F_SMALL).pack(fill="x")
        self.label(body, text="The rules only add highlights. The presets decide what the rest of the filter "
                              "hides: a class picks its usual weapons and armour, and in the campaign gear of "
                              "other types is hidden. So pick the class, then set the two Leveling lines to "
                              "these if the class picked others.", fg=MUTED, font=F_SMALL).pack(
            fill="x", pady=(px(4), 0))
        self.popup_presets = lines
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x", pady=(px(10), 0))
        RButton(row, "Close", self.close_popup).pack(side="right")
        if hasattr(os, "startfile"):
            RButton(row, "Open folder", lambda: os.startfile(os.path.dirname(path))).pack(
                side="right", padx=(0, px(6)))
        cp = RButton(row, "Copy rules", None, on=True)
        cp.command = lambda: self.copy_text(text, None) or cp.set_text("Copied")
        cp.pack(side="right", padx=(0, px(6)))
        self.popup_rules = (path, made)

    # ============================================================ timers
    def poll_log(self):
        try:
            if self.tail:
                before = (self.state.character, self.state.char_level, self.settings["build"], self.stage_auto())
                for line in self.tail.read_new_lines():
                    self.state.feed(line)
                events, self.state.events = self.state.events, []
                if self.state.changed or events:
                    with self.one_paint():           # reminder + new zone: one paint
                        self.on_log_change(events, before)
                self.first_read = False
        except Exception:
            self.report_error()
        self.root.after(1000, self.poll_log)

    def on_log_change(self, events, before):
        """New lines in the game log: follow the character, the zone and the route,
        show any reminder, then redraw."""
        self.state.changed = False
        if self.state.fixed != self.settings["character"]:      # another of your characters levelled up
            self.remember_character(self.state.fixed, self.state.since)
        if self.char_key() != self.loaded_char:
            self.load_character()
            if not self.first_read:
                self.place_on_route()
        old_act = self.tracker.current_act()
        if self.state.in_endgame_area() and not self.tracker.endgame:
            self.tracker.endgame = True
            self.save_route()
        moved = False
        if self.first_read:
            # the older log lines may belong to other characters: only use where you are now
            last = next((e for e in reversed(events) if e[0]), None) or (events[-1] if events else None)
            if last:
                moved = self.tracker.on_area(last[0], last[1], remember=False)
        else:
            for zone, act in events:
                moved = self.tracker.on_area(zone, act) or moved
        if moved:
            self.save_route()
            self.view_act = None
            self.route_offset = None
            if not self.first_read:
                self.note_act_change(old_act)
        if not self.first_read:
            self.check_reminders(*before)
        self.refresh_all()

    def check_reminders(self, old_char, old_level, old_build, old_stage):
        """After you level up or reach a new act: the build's reminders for those levels, and a note
        when the guide's skill setup changes. Not on start-up, and not after a character switch."""
        if not old_char or old_char != self.state.character or old_build != self.settings["build"]:
            return
        notes = C.due_reminders(self.build(), old_level, self.state.char_level)
        stages = self.build()["stages"]
        new_stage, picked = self.stage_auto(), self.stage_picked()
        if stages and new_stage > old_stage and picked is not None:
            if new_stage > picked:                  # behind or on the one you picked: nothing to say
                notes.append("The guide's %s setup starts about now. You're staying on %s, the one you picked; "
                             "change it on the Skills tab." % (stages[new_stage]["name"], stages[picked]["name"]))
        elif stages and new_stage > old_stage:
            notes.append("New skill setup in the guide: %s. Click here to see what changed." % stages[new_stage]["name"])
        if notes:
            self.show_banner(notes, "skills")

    def poll_clip(self):
        try:
            seq = clipboard_seq()
            if seq != self.last_seq:
                self.last_seq = seq
                _, title, cls = foreground()
                if is_poe(title, cls):
                    # read once, right after your own Ctrl+C in the game
                    self.handle_text(self.read_clipboard())
        except Exception:
            self.report_error()
        self.root.after(250, self.poll_clip)

    def poll_focus(self):
        try:
            if IS_WIN and self.settings.get("hide_unfocused", "1") == "1":
                fg, title, cls = foreground()
                mine = fg in (frame_hwnd(self.root), frame_hwnd(self.orb)) or title.startswith(TITLE) \
                    or "Client.txt" in title
                if is_poe(title, cls):
                    self.poe_seen = True
                hide = not (is_poe(title, cls) or mine or not self.poe_seen) and bool(fg)
                if hide != self.auto_hidden:
                    self.auto_hidden = hide
                    if hide:
                        self.close_popup()
                    self.apply_visibility()
            elif self.auto_hidden:
                self.auto_hidden = False
                self.apply_visibility()
        except Exception:
            self.report_error()
        self.root.after(400, self.poll_focus)

    def poll_events(self):
        try:
            while True:
                try:
                    kind, name = WB.events.get_nowait()
                except Exception:
                    break
                if (kind, name) in (("hotkey", "show"), ("tray", "toggle"), ("menu", "show")):
                    self.toggle_user_hidden()
                elif name == "click":
                    self.toggle_click_through()
                elif name == "fold":
                    if self.user_hidden:
                        self.toggle_user_hidden()
                    self.toggle_fold()
                elif name == "settings":
                    if self.user_hidden:
                        self.toggle_user_hidden()
                    if self.folded:
                        self.toggle_fold()
                    self.open_settings()
                elif name == "quit":
                    self.quit()
                    return
        except Exception:
            self.report_error()
        self.root.after(100, self.poll_events)

    # ========================================================== settings
    def open_settings(self, message=""):
        self.close_popup()
        if self.settings_win is not None:
            self.settings_win.destroy()

        def closed():
            self.settings_win = None
            win.destroy()

        win = self.settings_win = self.make_window("Settings", closed)
        body = win.body
        path_var = tk.StringVar(value=self.settings.get("client_path", ""))
        char_var = tk.StringVar(value=self.settings.get("character", ""))
        hk_vars = {k: tk.StringVar(value=self.settings.get("hotkey_" + k, HOTKEY_DEFAULTS[k])) for k in HOTKEY_DEFAULTS}
        hide = {"on": self.settings.get("hide_unfocused", "1") == "1"}
        headsup = {"on": self.settings.get("headsup", "1") == "1"}
        auto_update = {"on": self.settings.get("update_check", "1") == "1"}

        def entry(parent, var, width):
            return tk.Entry(parent, textvariable=var, width=width, bg=INPUT, fg=TEXT,
                            insertbackground=GOLD2, relief="flat", font=F_BODY,
                            highlightthickness=1, highlightbackground=LINE, highlightcolor=GOLD)

        if message:
            box, lbl = self.note_box(body, GOLD)
            lbl.config(text=message)
            box.pack(fill="x", pady=(px(8), 0))
        self.h3(body, "Game log (Client.txt, in the game's logs folder)").pack(fill="x", pady=(px(12), px(3)))
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")
        entry(row, path_var, 52).pack(side="left", fill="x", expand=True, ipady=px(3))
        note = self.label(body, text="", fg=MUTED, font=F_SMALL)

        def browse():
            p = filedialog.askopenfilename(parent=win, title="Select Client.txt",
                                           filetypes=[("Client.txt", "Client.txt"),
                                                      ("Text files", "*.txt"), ("All files", "*.*")])
            if p:
                path_var.set(os.path.normpath(p))

        def detect():
            p = C.find_client_txt()
            if p:
                path_var.set(p)
                note.config(text="Found it.", fg=GREEN)
            else:
                note.config(text="Not in the usual Steam or standalone folders. Use Browse.", fg=GOLD2)

        RButton(row, "Browse", browse, small=True).pack(side="left", padx=(px(6), 0))
        RButton(row, "Find", detect, small=True).pack(side="left", padx=(px(4), 0))
        note.pack(fill="x")
        self.h3(body, "Character").pack(fill="x", pady=(px(10), px(3)))
        entry(body, char_var, 26).pack(anchor="w", ipady=px(3))
        self.label(body, text="Leave empty to follow whoever levelled up last. Set it if you play in "
                   "a party. To change character quickly, click \"switch\" on the main window.", fg=MUTED, font=F_SMALL).pack(fill="x", pady=(px(2), 0))
        recent = self.state.recent_characters()
        if recent:
            self.label(body, text="In your game log, latest first (click yours):",
                       fg=MUTED, font=F_SMALL).pack(fill="x", pady=(px(6), px(2)))
            char_rows = []

            def draw_chars(*_a):
                chosen = char_var.get().strip().lower()
                for n, rw in char_rows:
                    on = n.lower() == chosen
                    rw.config(text=("\u25c6  " if on else "\u25c7  ") + rw.base_text, fg=GOLD2 if on else TEXT)

            for name, cls, lvl in recent:
                rw = tk.Label(body, bg=BG, fg=TEXT, font=F_BODY, anchor="w", cursor="hand2")
                rw.base_text = "%s  (%s, level %d)" % (name, cls, lvl)
                rw.pack(fill="x")
                rw.bind("<Button-1>", lambda e, n=name: (char_var.set(n), draw_chars()))
                char_rows.append((name, rw))
            draw_chars()
        self.h3(body, "Window").pack(fill="x", pady=(px(10), px(3)))
        toggle = tk.Label(body, bg=BG, fg=TEXT, font=F_BODY, cursor="hand2", anchor="w")
        toggle.pack(fill="x")

        def draw_toggle():
            toggle.config(text=("\u2611  " if hide["on"] else "\u2610  ") +
                          "Hide this window when the game isn't the active window",
                          fg=TEXT if hide["on"] else MUTED)

        def flip(_e=None):
            hide["on"] = not hide["on"]
            draw_toggle()

        toggle.bind("<Button-1>", flip)
        draw_toggle()
        hu_toggle = tk.Label(body, bg=BG, fg=TEXT, font=F_BODY, cursor="hand2", anchor="w")
        hu_toggle.pack(fill="x")

        def draw_hu():
            hu_toggle.config(text=("\u2611  " if headsup["on"] else "\u2610  ") +
                             "Zone heads-up: what to do, rewards and the next zone",
                             fg=TEXT if headsup["on"] else MUTED)

        def flip_hu(_e=None):
            headsup["on"] = not headsup["on"]
            draw_hu()

        hu_toggle.bind("<Button-1>", flip_hu)
        draw_hu()
        win.toggles = {"hide": toggle, "headsup": hu_toggle}

        self.h3(body, "Hotkeys (restart to apply)").pack(fill="x", pady=(px(10), px(3)))
        grid = tk.Frame(body, bg=BG)
        grid.pack(fill="x")
        for i, (k, text) in enumerate((("show", "Show / hide"), ("click", "Click-through"), ("fold", "Fold to orb"))):
            tk.Label(grid, text=text, bg=BG, fg=TEXT, font=F_BODY, anchor="w", width=14).grid(row=i, column=0, sticky="w")
            entry(grid, hk_vars[k], 16).grid(row=i, column=1, sticky="w", pady=1)
        failed = getattr(getattr(self, "shell", None), "failed", [])
        hk_note = ("Couldn't register: %s (another app uses that key, maybe P4wny's companion). "
                   "Pick another and restart." % ", ".join(failed)) if failed else \
            "Like ctrl+alt+b. The tray icon menu does the same things."
        self.label(body, text=hk_note, fg=GOLD2 if failed else MUTED, font=F_SMALL).pack(fill="x", pady=(px(2), 0))
        self.update_section(win, body, auto_update)
        cnt = self.state.counts
        self.label(body, text="Log check: %d area changes, %d 'You have entered' lines, %d scene lines, "
                   "%d level-ups found." % (cnt["area"], cnt["zone"], cnt["scene"], cnt["level"]),
                   fg=MUTED, font=F_SMALL).pack(fill="x", pady=(px(8), 0))
        if WB.errors:
            self.label(body, text="Windows extras that didn't start: " + "; ".join(
                e.splitlines()[0] for e in WB.errors[:4]), fg=GOLD2, font=F_SMALL).pack(fill="x")

        def save():
            self.settings["client_path"] = path_var.get().strip()
            name = char_var.get().strip()
            if name != self.settings["character"]:
                self.remember_character(name, time.strftime("%Y/%m/%d %H:%M:%S"))
            self.settings["hide_unfocused"] = "1" if hide["on"] else "0"
            self.settings["headsup"] = "1" if headsup["on"] else "0"
            self.settings["update_check"] = "1" if auto_update["on"] else "0"
            for k, v in hk_vars.items():
                self.settings["hotkey_" + k] = v.get().strip() or HOTKEY_DEFAULTS[k]
            self.saves.save_settings(self.settings)
            self.state = self.new_state()
            self.open_log()
            self.loaded_char = None
            self.load_character()
            self.refresh_all()
            closed()
            if not self.tail:
                self.show_message("No game log", ["That Client.txt path doesn't exist, so campaign tracking is off.",
                                                  "The item check still works."], "warn")

        buttons = tk.Frame(body, bg=BG)
        buttons.pack(fill="x", pady=(px(14), 0))
        RButton(buttons, "Save", save, on=True, bold=True).pack(side="right")
        RButton(buttons, "Cancel", closed).pack(side="right", padx=(0, px(6)))
        self.place_window(win)

    # ============================================================= updating the buddy
    def check_for_update(self, quiet=False, done=None):
        """Ask GitHub for the newest release, in the background. quiet: the start-up check, which only
        speaks up (a banner) when there's a newer version. done(job) runs afterwards."""
        if self.update_job:
            return
        job = self.update_job = {"result": None, "error": "", "finished": False}

        def work():
            try:
                job["result"] = U.latest()
            except U.UpdateError as e:
                job["error"] = str(e)
            except Exception as e:
                job["error"] = "Couldn't check for updates (%s)." % e
            job["finished"] = True

        def wait():
            if not job["finished"]:
                self.root.after(200, wait)
                return
            self.update_job = None
            self.settings["update_last"] = "%d" % time.time()
            self.saves.save_settings(self.settings)
            r = job["result"]
            if r and U.is_newer(r["version"]):
                self.update_found = r
                if quiet:
                    self.show_banner(["Version %s of the buddy is out (you have %s). Click to update it."
                                      % (r["version"], VERSION)], "update")
            if done:
                done(job)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(200, wait)

    def install_update(self, release, say):
        """Download the new .exe, swap it in and start it. say(text, colour) reports progress."""
        if self.update_job:
            return
        exe = sys.executable
        job = self.update_job = {"got": 0, "size": release.get("size") or 0, "path": "", "error": "",
                                 "finished": False}

        def work():
            try:
                job["path"] = U.download(release, exe, lambda got, size: job.update(got=got, size=size))
            except U.UpdateError as e:
                job["error"] = str(e)
            except Exception as e:
                job["error"] = "The update stopped (%s). Nothing was changed." % e
            job["finished"] = True

        def wait():
            if not job["finished"]:
                mb = job["got"] / 1048576.0
                say("Downloading version %s ... %.1f%s MB" % (release["version"], mb,
                    (" of %.1f" % (job["size"] / 1048576.0)) if job["size"] else ""), MUTED)
                self.root.after(200, wait)
                return
            self.update_job = None
            if job["error"]:
                say(job["error"], RED)
                return
            try:
                U.swap(exe, job["path"])
            except U.UpdateError as e:
                say(str(e), RED)
                return
            try:
                U.relaunch(exe)
            except OSError:
                say("Version %s is in place. Close the buddy and start it again to use it." % release["version"],
                    GREEN)
                return
            self.quit()

        say("Downloading version %s ..." % release["version"], MUTED)
        threading.Thread(target=work, daemon=True).start()
        self.root.after(200, wait)

    def update_section(self, win, body, auto):
        """Settings: the version, Check for updates, and the once-a-day check at start."""
        self.h3(body, "Updates").pack(fill="x", pady=(px(10), px(3)))
        row = tk.Frame(body, bg=BG)
        row.pack(fill="x")
        tk.Label(row, text="Version " + VERSION, bg=BG, fg=TEXT, font=F_BODY).pack(side="left")
        status = self.label(body, text="", fg=MUTED, font=F_SMALL)
        actions = tk.Frame(body, bg=BG)

        def say(text, colour=MUTED):
            if status.winfo_exists():
                status.config(text=text, fg=colour)

        def show(job):
            if not win.winfo_exists():
                return
            for w in actions.winfo_children():
                w.destroy()
            r = job.get("result")
            if job.get("error"):
                say(job["error"], RED)
            elif not r or not U.is_newer(r["version"]):
                say("You have the newest version.", GREEN)
            else:
                lines = ["Version %s is out." % r["version"]] + ["  " + ln for ln in r["notes"]]
                if U.can_update():
                    say("\n".join(lines), GOLD2)
                    RButton(actions, "Update and restart", lambda: self.install_update(r, say), small=True,
                            on=True, bold=True).pack(side="left", pady=(px(4), 0))
                else:
                    say("\n".join(lines + ["You're running the Python files: get the new ones from the "
                                           "GitHub page."]), GOLD2)
                self.link(actions, "Open the download page", lambda: webbrowser.open(r["page"])).pack(
                    side="left", padx=(px(8), 0), pady=(px(4), 0))

        def check_now():
            say("Asking GitHub ...", MUTED)
            self.check_for_update(done=show)

        RButton(row, "Check for updates", check_now, small=True).pack(side="left", padx=(px(8), 0))
        self.link(row, "GitHub page", lambda: webbrowser.open(U.HOME)).pack(side="left", padx=(px(8), 0))
        status.pack(fill="x")
        actions.pack(fill="x")
        if self.update_found:
            show({"result": self.update_found})
        toggle = tk.Label(body, bg=BG, fg=TEXT, font=F_BODY, cursor="hand2", anchor="w")
        toggle.pack(fill="x", pady=(px(4), 0))

        def draw():
            toggle.config(text=("\u2611  " if auto["on"] else "\u2610  ") +
                          "Check for a new version when it starts (once a day)", fg=TEXT if auto["on"] else MUTED)

        def flip(_e=None):
            auto["on"] = not auto["on"]
            draw()

        toggle.bind("<Button-1>", flip)
        draw()
        win.update_ui = {"status": status, "actions": actions, "check": check_now, "toggle": toggle, "say": say}

    def report_error(self):
        text = traceback.format_exc()
        try:
            with open(os.path.join(SAVE_DIR, "error_log.txt"), "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError:
            pass
        if not self.error_shown:
            self.error_shown = True
            self.show_tooltip("Unique", "Something went wrong", "", "", "ERROR", "red",
                              [("info", "Details are in %s\\error_log.txt" % SAVE_SHOWN),
                               ("bad", text.strip().splitlines()[-1][:200])])


_MUTEX = []


def already_running(wait=0.0):
    """True if another Exile Build Buddy is open (one copy at a time). wait: seconds to give it to
    close first (just after an update, the old copy is still closing)."""
    if not IS_WIN:
        return False
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        end = time.time() + wait
        while True:
            h = k32.CreateMutexW(None, False, "ExileBuildBuddy.single.instance")
            if ctypes.get_last_error() != 183:          # ERROR_ALREADY_EXISTS
                _MUTEX.append(h)
                return False
            if time.time() >= end:
                _MUTEX.append(h)
                return True
            k32.CloseHandle(h)
            time.sleep(0.25)
    except Exception:
        return False


def main():
    if IS_WIN:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        if not getattr(sys, "frozen", False):
            try:    # run from python: its own taskbar button and icon, not Python's
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ExileBuildBuddy.Overlay")
            except Exception:
                pass
    if already_running(15.0 if "--updated" in sys.argv else 0.0):
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(TITLE, "Exile Build Buddy is already running.\n\n"
                            "Click its gold diamond button on the taskbar to show it. To close it, "
                            "right-click that button and choose Close window.")
        r.destroy()
        return
    root = tk.Tk()
    try:
        App(root)
    except Exception:
        from tkinter import messagebox
        messagebox.showerror(TITLE, traceback.format_exc())
        raise
    root.mainloop()


if __name__ == "__main__":
    main()
