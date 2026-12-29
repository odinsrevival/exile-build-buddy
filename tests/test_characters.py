"""Switching between your characters: the "switch" link, and level-ups by characters you've picked before."""
import paths as T  # noqa: E402  (where the program and fixtures are)
import sys, os, shutil, tempfile, importlib.util, importlib.machinery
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

log = os.path.join(work, "Client.txt")
def level(when, who, cls, n):
    return "%s 1 a [INFO Client 1] : %s (%s) is now level %d\n" % (when, who, cls, n)
def area(when, lvl, code, zone):
    return ('%s 1 a [DEBUG Client 1] Generating level %d area "%s" with seed 1\n' % (when, lvl, code)
            + "%s 1 a [INFO Client 1] : You have entered %s.\n" % (when, zone))
def add(text):
    with open(log, "a") as f:
        f.write(text)
    app.poll_log()
def saved(key):
    text = open(os.path.join(eb.SAVE_DIR, "settings.txt"), encoding="utf-8").read()
    return [ln.split("=", 1)[1] for ln in text.splitlines() if ln.startswith(key + "=")][0]
def who():
    return app.now.named["status"]
def click_row(text):
    app.now.press("switch_char")
    row = [w for w in tk.ALL if isinstance(w, tk.Label) and w.alive and text in str(w.kw.get("text", ""))][-1]
    row.click()

# the reported case: IcyOdin set in Settings by an older version, now playing PoisonousOdin
OLD, NEW = "2026/12/28 10:00:00", "2099/01/01 10:00:00"
open(log, "w").write(level(OLD, "PoisonousOdin", "Infiltrator", 35) + level(OLD, "IcyOdin", "Sorceress", 31)
                     + area(OLD, 13, "G1_5", "The Grelwood"))
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=icenova\ncharacter=IcyOdin\n" % log)
app = eb.App(tk.Tk())
app.poll_log()
check("starts on the one in Settings", who(), "IcyOdin  \u00b7  Level 31")
add(level(NEW, "Partyfriend", "Monk", 40))
check("someone else's level-up doesn't switch", who(), "IcyOdin  \u00b7  Level 31")
click_row("PoisonousOdin")
check("click switches, with the level", who(), "PoisonousOdin  \u00b7  Level 35")
check("...and the build for its class", app.settings["build"], "shadow")
check("...and its route isn't moved by the other character's zone", app.tracker.pos, -1)
check("...and it's saved", (saved("character"), saved("my_characters")), ("PoisonousOdin", "IcyOdin,PoisonousOdin"))
add(level(NEW, "PoisonousOdin", "Infiltrator", 36))
check("its level-ups count", who(), "PoisonousOdin  \u00b7  Level 36")
add(level("2099/01/01 11:00:00", "Partyfriend", "Monk", 41))
check("a party member still doesn't switch", who(), "PoisonousOdin  \u00b7  Level 36")
add(area(NEW, 14, "G1_6", "The Red Vale"))
check("its route follows the next zone", app.data.route[app.tracker.pos]["zone"], "The Red Vale")
add(level("2099/01/01 12:00:00", "IcyOdin", "Sorceress", 32))
check("your other character's level-up switches back", who(), "IcyOdin  \u00b7  Level 32")
check("...its route is at your zone", app.data.route[app.tracker.pos]["zone"], "The Red Vale")
check("...and it's saved", saved("character"), "IcyOdin")
app2 = eb.App(tk.Tk()); app2.poll_log()
check("same character after a restart", app2.now.named["status"], "IcyOdin  \u00b7  Level 32")

# reading the log again: a level-up from before your pick doesn't undo it, a later one does
def replay(since):
    st = eb.C.LogState(app.data, "PoisonousOdin", ["IcyOdin", "PoisonousOdin"], since)
    for ln in (level(OLD, "PoisonousOdin", "Infiltrator", 35) + level(OLD, "IcyOdin", "Sorceress", 31)).splitlines():
        st.feed(ln)
    return st.character, st.char_level
check("pick newer than the log", replay("2026/12/29 00:00:00"), ("PoisonousOdin", 35))
check("level-up while the buddy was closed", replay("2026/12/27 00:00:00"), ("IcyOdin", 31))

click_row("Follow whoever")
check("follow mode", (app.settings["character"], who()), ("", "IcyOdin  \u00b7  Level 32"))
add(level(NEW, "Partyfriend", "Monk", 42))
check("follow mode takes anyone", who(), "Partyfriend  \u00b7  Level 42")
print("\nFAILURES: %d" % fails)
sys.exit(1 if fails else 0)
