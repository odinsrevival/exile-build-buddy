import paths as T  # noqa: E402  (where the program and fixtures are)
"""The buddy's taskbar button: a hidden window that carries it, show on click, hide on a second click."""
import sys, os, shutil, tempfile, types, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
SRC = T.SRC
work = tempfile.mkdtemp()
shutil.copytree(SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
log = os.path.join(work, "Client.txt")
open(log, "w").write("start\n")
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=icenova\n" % log)
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))

clicks = []
eb.WB.set_click_through = lambda hwnd, on: clicks.append((hwnd, on)) or True
root = tk.Tk()
app = eb.App(root)
t = app.taskbar
ev = lambda w=None: types.SimpleNamespace(widget=w or t)
def send(seq, w=None):
    t.binds[seq](ev(w))
def on_screen():
    return not app.user_hidden and not app.auto_hidden and app.target().kw.get("state") != "withdrawn"

check("a window carries the taskbar button", (t.kw.get("title"), isinstance(t, tk.Toplevel)), ("Exile Build Buddy", True))
check("it's a normal window, not frameless", "override" in t.kw, False)
check("it starts minimised: a button only", t.state(), "iconic")
check("clicks pass through it", clicks[-1][1], True)
check("closing it from the taskbar quits", t.kw.get("protocol_WM_DELETE_WINDOW") == app.quit, True)
check("the buddy is up at the start", on_screen(), True)

# hidden with the dash; the taskbar button brings it back
app.toggle_user_hidden()
check("dash hides it", on_screen(), False)
t.deiconify()                          # Windows restores the window, then activates it
send("<FocusIn>")
check("taskbar click shows it again", on_screen(), True)
# hidden because another app was in front: the click still shows it
send("<FocusOut>")
app.auto_hidden = True
app.apply_visibility()
send("<Activate>")
check("shows over another app too", on_screen(), True)
# click again while in front: Windows minimises the window, the buddy hides
t.iconify(); send("<Unmap>")
check("second click hides it", (on_screen(), app.user_hidden), (False, True))
t.deiconify(); send("<FocusIn>")
check("third click shows it", on_screen(), True)
# focus moved on just before the minimise arrived
send("<FocusOut>"); t.iconify(); send("<Unmap>")
check("hides when focus left a moment before", app.user_hidden, True)
t.deiconify(); send("<FocusIn>"); send("<FocusOut>")
app.taskbar_left -= 5
# Win+D / Win+M minimise every window while the game is in front: the buddy stays
t.iconify(); send("<Unmap>")
check("minimise-all leaves it on screen", on_screen(), True)
# folded into the orb: the button shows the orb
app.toggle_fold()
app.toggle_user_hidden()
t.deiconify(); send("<FocusIn>")
check("folded: the orb comes back", (app.folded, app.orb.kw.get("state"), app.user_hidden), (True, "normal", False))
app.toggle_fold()
# events from other windows are ignored
app.toggle_user_hidden()
send("<FocusIn>", w=root)
check("other windows' focus doesn't show it", app.user_hidden, True)
app.toggle_user_hidden()
check("window icon set for every window", root.kw.get("icon"), None if os.name != "nt" else eb.ICON_PATH)
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
