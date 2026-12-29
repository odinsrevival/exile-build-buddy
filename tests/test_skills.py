import paths as T  # noqa: E402  (where the program and fixtures are)
import sys, os, shutil, tempfile, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
SRC = T.SRC
work = tempfile.mkdtemp()
shutil.copytree(SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
log = os.path.join(work, "Client.txt")
L = lambda s: "2026/12/28 10:00:00 1 a [INFO Client 1] " + s + "\n"
D = lambda lvl, code: '2026/12/28 10:00:00 1 a [DEBUG Client 1] Generating level %d area "%s" with seed 1\n' % (lvl, code)
def add(*lines):
    with open(log, "a") as f:
        f.write("".join(lines))
# a Shadow played earlier, then a new Sorceress at level 5 in Act 1
open(log, "w").write("start\n" + L(": PoisonousOdin (Shadow) is now level 14") + D(10, "G1_4")
                     + L(": You have entered The Grelwood.") + L(": IceOdin (Sorceress) is now level 5")
                     + D(6, "G1_2") + L(": You have entered Clearfell."))
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=shadow\n" % log)
root = tk.Tk()
app = eb.App(root)
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))
SK = lambda: app.skills_page
def skills_shown():
    return [r["skill"] for r in SK().rows]
def title():
    return SK().named.get("title")
def banner():
    return app.now.named.get("banner", "")
def stage_buttons():
    """(text, on) of the drawn stage buttons, in order."""
    out = []
    for t, a, k in SK().items:
        tags = [g for g in k.get("tags", ()) if g.startswith("stage:")]
        if t == "text" and tags:
            on = any(kk.get("fill") == eb.BTN_ON for tt, aa, kk in SK().items if tt == "poly" and tags[0] in kk.get("tags", ()))
            out.append((k["text"], on, tags[0], a[1]))
    return out

app.poll_log()
check("latest character is the Sorceress", app.state.character, "IceOdin")
check("Ice Nova picked from the class", app.settings["build"], "icenova")
check("banner says why", app.banner_on and banner().startswith("Using Ice Nova Chronomancer (Phalanx) for IceOdin (Sorceress)"), True)
check("remembered for this character", open(os.path.join(eb.SAVE_DIR, "IceOdin", "build.txt")).read().strip(), "icenova")
check("orb shows a waiting reminder", any("alert" in k.get("tags", ()) for t, a, k in app.orb_canvas.items), True)
app.hide_banner()
check("banner closes", (app.banner_on, "banner" in app.now.named), (False, False))
app.show_tab("skills")
check("skills tab shown", app.tabs["skills"].packed, True)
check("stage: levels 1-5", title(), "LEVELS 1-5 SETUP")
check("level 1-5 skills", skills_shown(), ["Spark", "Contagion", "Ice Nova", "Frost Bomb", "Volcano", "Shroud"])
check("support chip shown", "Controlled Destruction" in SK().texts(), True)
check("weapon set tag", "weapon set 2 (dagger)" in SK().texts(), True)
check("rotation steps", len(SK().named["rotation"]), 5)
check("next setup", SK().named["next"], "Next setup: Level 6 (from level 6).")
stage_btns = stage_buttons()
check("all 8 stage buttons", [b[0] for b in stage_btns], ["Levels 1-5", "Level 6", "Act 1", "Act 2", "Act 3", "Act 4", "Interludes", "Early endgame"])
check("stage buttons wrap onto two rows", len(set(b[3] for b in stage_btns)) >= 2, True)
check("current stage highlighted", [b[1] for b in stage_btns][:2], [True, False])
SK().fire(stage_btns[1][2], "<Enter>")
check("stage button lights up under the mouse", [k["fill"] for t, a, k in SK().items if t == "poly" and stage_btns[1][2] in k.get("tags", ())], [eb.BTN_HOVER])
SK().fire(stage_btns[1][2], "<Leave>")
# level up to 6: reminder + new stage
add(L(": IceOdin (Sorceress) is now level 6"))
app.poll_log()
text = banner()
check("level 6 reminder", text.startswith("Level 6: Snap is available now"), True)
check("new setup note", "New skill setup in the guide: Level 6." in text, True)
app.now.fire("banner")
check("banner opens the skills tab", (app.tab, app.banner_on), ("skills", False))
check("stage: level 6", title(), "LEVEL 6 SETUP")
check("Snap marked new", ("NEW" in SK().texts(), [r["skill"] for r in SK().rows if r["new"]]), (True, ["Snap"]))
# no reminder for a level with nothing in it
add(L(": IceOdin (Sorceress) is now level 7"))
app.poll_log()
check("level 7: Act 1 setup note only", banner(), "New skill setup in the guide: Act 1. Click here to see what changed.")
app.now.fire("banner_x")
check("x closes the banner", (app.banner_on, "banner" in app.now.named), (False, False))
add(L(": IceOdin (Sorceress) is now level 8"))
app.poll_log()
check("level 8: no banner", app.banner_on, False)
# look ahead at Act 3, then back
btn = [b for b in stage_buttons() if b[0].startswith("Act 3")][0]
SK().fire(btn[2])
check("viewing act 3", title(), "ACT 3 SETUP")
check("back link shown", "back" in SK().hits, True)
check("my stage marked with a dot", any(b[0] == "Act 1  \u25cf" for b in stage_buttons()), True)
check("act 3 rotation is the guide's", [t for t in SK().texts() if t.startswith("1.  ")][0].startswith("1.  Guide's boss rotation"), True)
SK().fire("back")
check("back to my stage", (title(), "back" in SK().hits), ("ACT 1 SETUP", False))
# reaching Act 2 moves the setup on
add(D(16, "G2_1"), L(": You have entered Vastiri Outskirts."))
app.poll_log()
check("act 2 setup note", "New skill setup in the guide: Act 2." in banner(), True)
# switch to the Shadow: build follows the character, no reminder spam
add(L(": PoisonousOdin (Shadow) is now level 15"))
app.poll_log()
check("Shadow gets its own build back", (app.state.character, app.settings["build"]), ("PoisonousOdin", "shadow"))
shadow = app.build()
check("shadow shows its own stage", title(),
      (shadow["stages"][app.stage_now()]["name"] + " setup").upper())
check("shadow stage is from its guide", title() in ("ACT 1 SETUP", "ACT 2 SETUP"), True)
saved_stages, shadow["stages"] = shadow["stages"], []
app.refresh_skills()
check("a build with no stages says so", title(), "SKILLS")
shadow["stages"] = saved_stages
app.refresh_skills()
# picking a build by hand is remembered for that character
app.cycle_build(1)
check("picked by hand", open(os.path.join(eb.SAVE_DIR, "PoisonousOdin", "build.txt")).read().strip(), app.data.build_order[1])
add(L(": IceOdin (Sorceress) is now level 9"))
app.poll_log()
check("back to the Sorceress: Ice Nova again", app.settings["build"], "icenova")
# endgame flag
add(D(68, "MapBluff"), L(": You have entered Bluff."))
app.poll_log()
check("endgame remembered", app.tracker.endgame, True)
check("endgame setup", app.build()["stages"][app.stage_now()]["name"], "Early endgame")
# every stage of every build draws
drawn = 0
for bid in app.data.build_order:
    app.apply_build(bid)
    for i, stg in enumerate(app.build()["stages"]):
        app.pick_stage(i)
        ok = title() == (stg["name"] + " setup").upper() and len(skills_shown()) == len(stg["skills"])
        drawn += ok
        if not ok:
            print("FAIL draw", bid, stg["name"])
check("all stages draw", drawn, sum(len(app.data.builds[b]["stages"]) for b in app.data.build_order))
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
