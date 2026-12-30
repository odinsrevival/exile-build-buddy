"""Settings and Add a build: the buddy's own title bar, rolling up, and staying on the screen."""
import paths as T  # noqa: E402  (where the program and fixtures are)
import sys, os, shutil, tempfile, types, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
work = tempfile.mkdtemp()
shutil.copytree(T.SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))
def inside(w, kind):
    out = [w] if isinstance(w, kind) else []
    for c in w.winfo_children():
        out += inside(c, kind)
    return out
def button(win, text):
    return [b for b in inside(win, eb.RButton) if b.text == text][0]
E_ = types.SimpleNamespace

app = eb.App(tk.Tk())
for name, start, get in (("Settings", app.open_settings, lambda: app.settings_win),
                         ("Add a build", app.open_pob_import, lambda: app.pob_win)):
    start()
    win = get()
    check(name + ": frameless and shown", (win.kw.get("override"), win.kw["state"]), (True, "normal"))
    check(name + ": still named, so the overlay stays up beside it", win.kw["title"], "Exile Build Buddy - " + name)
    heads = [w for w in inside(win, tk.Label) if w.kw.get("text") == name]
    check(name + ": its name shows once, in the bar", len(heads), 1)
    heads[0].binds["<ButtonPress-1>"](E_(x_root=30, y_root=130))
    heads[0].binds["<B1-Motion>"](E_(x_root=230, y_root=180))
    check(name + ": dragging the bar moves it", win.kw["geometry"], "+220+170")
    button(win, "\u2014").command()
    check(name + ": the dash rolls it up", win.body.packed, False)
    button(win, "\u2014").command()
    check(name + ": and opens it again", win.body.packed, True)
    button(win, "\u2715").command()
    check(name + ": x closes it", (win.alive, get()), (False, None))

# rolled up with something typed: the Add a build link opens the same window again
app.open_pob_import()
win = app.pob_win
win.pob["box"].insert("1.0", "half a code")
win.roll()
app.open_pob_import()
check("add window: comes back as you left it", (app.pob_win is win, win.body.packed, win.pob["box"].text),
      (True, True, "half a code"))
# the form makes it taller than the room below it: it moves up. The screen is 1080 high.
win.binds["<Configure>"](E_(widget=win, height=1000))
check("growing past the bottom moves it up", win.kw["geometry"], "+20+%d" % (1080 - eb.px(48) - 1000))
win.kw["geometry"] = None
win.binds["<Configure>"](E_(widget=win, height=1000))
check("only when its size changes", win.kw["geometry"], None)

# opening Settings twice leaves one window
app.open_settings(); first = app.settings_win
app.open_settings()
check("one Settings window at a time", (first.alive, app.settings_win.alive), (False, True))
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
