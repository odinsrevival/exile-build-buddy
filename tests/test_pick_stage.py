"""Picking which version (stage) of a build to follow, and adding a build without knowing every start."""
import paths as T  # noqa: E402  (where the program and fixtures are)
import sys, os, shutil, tempfile, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
work = tempfile.mkdtemp()
shutil.copytree(T.SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
P, C = eb.P, eb.C
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))

log = os.path.join(work, "Client.txt")
def add(who, cls, n):
    with open(log, "a") as f:
        f.write("2026/12/28 10:00:00 1 a [INFO Client 1] : %s (%s) is now level %d\n" % (who, cls, n))
    app.poll_log()
def start():
    a = eb.App(tk.Tk()); a.poll_log(); return a
def title():
    return app.skills_page.named.get("title")
def has(tag):
    return tag in app.skills_page.hits
press = lambda tag: app.skills_page.press(tag)

open(log, "w").write("2026/12/28 10:00:00 1 a [INFO Client 1] : Slicer (Duelist) is now level 20\n")
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=shadow\n" % log)
app = start()

# the reported case: a planner whose version names don't say when they start
info = P.read(open(os.path.join(T.SAMPLES, "pob_made_up.xml"), encoding="utf-8").read())
NAMES = ["Level 1-41", "Eviscerate Swap", "Sand | version (use  this)", "Talisman version", "High investment"]
skill = lambda n, lvl=0: {"name": n, "supports": [], "tag": "", "level": lvl}
info["sets"] = [{"title": n, "skills": [skill("Skill %d" % i, 30 if i == 1 else 0)]} for i, n in enumerate(NAMES)]
app.open_pob_import()
win = app.pob_win
app.pob_form(win, win.pob["result"], info, "https://maxroll.gg/poe2/planner/x", lambda *a: None)
ui = win.pob
check("only the first start is known", [v.get() for v in ui["whens"]], ["start", "", "", "", ""])
ui["whens"][1].set("soon")
ui["add"]()
check("a start it can't read is still refused", app.pob_win is win, True)
ui["whens"][1].set("")
ui["name"].set("Eviscerate")
ui["add"]()
bid = app.settings["build"]
check("added with empty starts", (app.pob_win, app.build()["name"]), (None, "Eviscerate"))
check("in the guide's order", [s["name"] for s in app.build()["stages"]], NAMES)
check("no level-up reminders for a version you haven't picked", app.build()["reminders"], [])
app.show_tab("skills")
check("starts on the first", title(), "LEVEL 1-41 SETUP")
check("says how to pick", (app.skills_page.named["how"].startswith("The next ones have no start"), has("follow"), has("auto")), (True, False, False))
add("Slicer", "Duelist", 95)
check("levelling doesn't move to one without a start", title(), "LEVEL 1-41 SETUP")

# look, then follow
press("stage:2")
check("looking only", (app.stage_now(), has("follow"), has("back")), (0, True, True))
press("follow")
check("following it", (app.stage_now(), has("follow"), has("auto"), has("back")), (2, False, True, False))
check("says you picked it", app.skills_page.named["sub"].startswith("You picked this one"), True)
app = start()
app.show_tab("skills")
check("still following after a restart", (app.settings["build"], app.stage_now()), (bid, 2))

# reading the build again: empty starts stay empty, and the pick follows the name
check("starts kept on update", P.update_whens(app.build(), dict(info, sets=[
      dict(s, title=C.plain_name(s["title"])) for s in info["sets"]])), ["start", "", "", "", ""])
moved = dict(app.build(), stages=app.build()["stages"][1:])
check("pick follows its name", C.find_stage(moved, app.stage_pick), 1)
check("pick gone with its version", C.find_stage(dict(moved, stages=moved["stages"][:1]), app.stage_pick), None)
check("same name twice: the place decides", C.find_stage({"stages": [{"name": "A"}, {"name": "A"}]}, (1, "A")), 1)

# each build and character keeps its own
app.set_build("icenova")
check("another build switches by itself", app.stage_picked(), None)
app.set_build(bid)
check("back on this build: your pick", app.stage_now(), 2)
add("IceOdin", "Sorceress", 5)
check("another character: no pick", app.stage_picked(), None)
app.set_build(bid)
check("...even on the same build", app.stage_picked(), None)

# an included build, with starts: staying put while the guide moves on
app.set_build("icenova")
app.set_stage_pick(0)
app.hide_banner()
add("IceOdin", "Sorceress", 6)
check("stays on your pick", app.stage_now(), 0)
check("and says the guide moved on", "You're staying on Levels 1-5" in app.now.named.get("banner", ""), True)
app.hide_banner()
app.set_stage_pick(4)
add("IceOdin", "Sorceress", 7)
check("ahead of the guide: nothing to say", "setup" in app.now.named.get("banner", ""), False)
press("auto")
check("automatic again", (app.stage_picked(), title(), has("auto")), (None, "ACT 1 SETUP", False))
check("says it switches by itself", app.skills_page.named["how"].startswith("Switches by itself"), True)
check("and it's saved", app.saves.load_stage_pick("IceOdin", "icenova"), None)

# order with a mix, and none at all
mix = P.make_build(app.data, info, "Mix", ["start", "", "level 60", "", "skip"])
check("an empty one stays after the one before it", [P.stage_when(s["cond"]) for s in mix["stages"]], ["start", "", "level 60", ""])
check("level 70 shows the level 60 one", C.current_stage(mix, 70, 3, False), 2)
none = P.make_build(app.data, info, "None", [""] * 5)
check("no starts at all: the first", C.current_stage(none, 70, 3, False), 0)
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
