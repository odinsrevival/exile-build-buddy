import paths as T  # noqa: E402  (where the program and fixtures are)
"""Zone heads-up in the zone card, and adding a build from Path of Building through the window."""
import sys, os, shutil, tempfile, base64, zlib, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
SRC = T.SRC
work = tempfile.mkdtemp()
shutil.copytree(SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
def load_module():
    spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
eb = load_module()
P = eb.P
log = os.path.join(work, "Client.txt")
L = lambda s: "2026/12/28 10:00:00 1 a [INFO Client 1] " + s + "\n"
D = lambda lvl, code: '2026/12/28 10:00:00 1 a [DEBUG Client 1] Generating level %d area "%s" with seed 1\n' % (lvl, code)
def add(*lines):
    with open(log, "a") as f:
        f.write("".join(lines))
open(log, "w").write("start\n" + L(": IceOdin (Sorceress) is now level 12") + D(12, "G1_5") + L(": You have entered The Grelwood."))
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=icenova\n" % log)
root = tk.Tk()
app = eb.App(root)
app.poll_log()
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))
def hu():
    return app.now.named.get("headsup")
def alive(cls):
    return [w for w in tk.ALL if isinstance(w, cls) and w.alive]

# ---------------------------------------------------------------- heads-up
route = app.data.route
step = route[app.tracker.pos]
check("on the Grelwood step", step["zone"], "The Grelwood")
lines = hu()
check("heads-up says what to do here", lines[0], ("do", step["note"]))
check("...the gem you're given", ("gift", "\u25c6 " + step["gift"]) in lines, True)
check("...and where to go next", lines[-1], ("next", "Then: " + route[step["idx"] + 1]["zone"]))
check("title names the zone", any("HEADS-UP  \u00b7  THE GRELWOOD" == t for t in app.now.texts()), True)
# a zone with rewards: click one in the heads-up to tick it
rw_step = next(s for s in route if s["act"] == 1 and app.route_rewards.get(s["id"]) and s["idx"] > step["idx"])
rw = app.route_rewards[rw_step["id"]][0]
add(D(14, "G1_x"), L(": You have entered %s." % rw_step["zone"]))
app.poll_log()
check("moved to the step with a reward", route[app.tracker.pos]["id"], rw_step["id"])
check("reward line, not ticked yet", ("reward", "\u2605 %s  \u00b7  %s" % (rw["gives"], rw["task"])) in hu(), True)
app.now.fire("hu_rw:" + rw["id"], "<Enter>")
check("reward line turns gold under the mouse",
      [k["fill"] for t, a, k in app.now.items if "hu_rw:" + rw["id"] in k.get("tags", ())], [eb.GOLD2])
app.now.fire("hu_rw:" + rw["id"])
check("clicking it ticks the reward", rw["id"] in app.done, True)
check("...the line shows the tick", ("got", "\u2713 %s  \u00b7  %s" % (rw["gives"], rw["task"])) in hu(), True)
check("...and the route list agrees", any(r["got"] for row in app.route_page.rows for r in row["rewards"] if r["id"] == rw["id"]), True)
app.now.fire("hu_rw:" + rw["id"])
check("click again unticks", rw["id"] in app.done, False)
# x hides it for this zone; the next zone has its own
app.now.fire("hu_x")
check("x hides the heads-up", hu(), None)
nxt = route[app.tracker.pos + 1]
add(D(15, "G1_y"), L(": You have entered %s." % nxt["zone"]))
app.poll_log()
check("next zone brings its heads-up back", hu() is not None or not (nxt["note"] or nxt["gift"] or app.route_rewards.get(nxt["id"])), True)
# a zone that isn't on the route (your hideout): nothing
add(D(1, "HideoutFelled"), L(": You have entered Felled Hideout."))
app.poll_log()
check("hideout: no heads-up", hu(), None)
# turned off in Settings
app.open_settings()
win = [w for w in alive(tk.Toplevel) if w.kw.get("title", "").endswith("Settings")][-1]
win.toggles["headsup"].click()
[w for w in alive(eb.RButton) if w.text == "Save"][-1].invoke()
check("setting saved", app.settings["headsup"], "0")
add(D(16, "G1_z"), L(": You have entered %s." % nxt["zone"]))
app.poll_log()
check("heads-up off: none shown", hu(), None)
app.settings["headsup"] = "1"
# leaving Act 1 with rewards unticked
left = [r for r in app.data.rewards if r["act"] == 1 and r["id"] not in app.done]
add(D(16, "G2_1"), L(": You have entered Vastiri Outskirts."))
app.poll_log()
check("now in act 2", app.tracker.current_act(), 2)
first = hu()[0]
check("warns about rewards left in Act 1", (first[0], first[1].startswith("\u26a0 You left Act 1 with %d reward" % len(left))), ("missed", True))
check("names the first of them", left[0]["gives"] in first[1], True)
nxt2 = route[app.tracker.pos + 1]
add(D(17, "G2_2"), L(": You have entered %s." % nxt2["zone"]))
app.poll_log()
check("the warning is gone a zone later", any(k == "missed" for k, t in (hu() or [])), False)
check("no errors so far", app.error_shown, False)

# ---------------------------------------------------------------- Path of Building
XML = open(os.path.join(T.SAMPLES, "pob_made_up.xml"), encoding="utf-8").read()
CODE = base64.b64encode(zlib.compress(XML.encode())).decode().replace("+", "-").replace("/", "_")
app.open_build_list()
add_link = [w for w in alive(tk.Label) if w.kw.get("text", "").startswith("+  Add a build from Path of Building")]
check("build list offers to add one", len(add_link), 1)
add_link[0].click()
pw = app.pob_win
check("import window opened", pw is not None and pw.kw.get("title"), "Exile Build Buddy - Add a build")
check("build list closed", app.popup, None)
ui = pw.pob
ui["read"]()
check("empty: asks for a code", ui["status"].kw["text"], "Paste a code or a link first.")
ui["box"].insert("1.0", "not a code at all!")
ui["read"]()
check("bad code: says so", ui["status"].kw["fg"] == eb.RED and "doesn't look like" in ui["status"].kw["text"], True)
tk.CLIPBOARD["text"] = CODE
ui["paste"]()
check("Paste puts the clipboard in the box", ui["box"].text, CODE)
ui["read"]()
check("read: form shown", (ui["name"].get(), [v.get() for v in ui["whens"]]),
      ("Chronomancer Ice Nova (PoB)", ["start", "act 3", "endgame"]))
check("read: what was found", any("Sorceress / Chronomancer  \u00b7  level 92  \u00b7  3 skill sets  \u00b7  2 uniques  \u00b7  armour: Energy Shield"
                                   == w.kw.get("text") for w in alive(tk.Label)), True)
ui["whens"][1].set("sometime")
ui["add"]()
check("a start it can't read is refused", "Say when 'Act 3' starts" in ui["status"].kw["text"], True)
ui["whens"][1].set("Act 3")
ui["name"].set("My Frost Chrono")
ui["add"]()
bid = "pob_my_frost_chrono"
check("added and chosen", (app.settings["build"], app.build()["name"]), (bid, "My Frost Chrono"))
check("window closed", (app.pob_win, pw.alive), (None, False))
check("banner says so", app.now.named.get("banner", "").startswith("Added My Frost Chrono."), True)
check("saved to my_builds.txt", "[build %s]" % bid in open(eb.MY_BUILDS, encoding="utf-8").read(), True)
check("remembered for this character", open(os.path.join(eb.SAVE_DIR, "IceOdin", "build.txt")).read().strip(), bid)
check("skills tab shows its stages", [s["name"] for s in app.build()["stages"]], ["Leveling", "Act 3", "Endgame"])
app.view_stage = None
app.refresh_skills()
check("stage now (act 2, level 17)", app.skills_page.named["title"], "LEVELING SETUP")
app.show_build_info()
check("build info lists the stats it values", any("spell skill levels" in w.kw.get("text", "") for w in alive(tk.Label)), True)
app.close_popup()
ring = "Item Class: Rings\nRarity: Rare\nX\nSapphire Ring\n--------\nItem Level: 50\n--------\n+30% to Cold Resistance\n+40 to maximum Life\n"
tk.CLIPBOARD["text"] = ring
app.check_clipboard()
check("item check works with it", (app.tab, app.error_shown), ("item", False))
# a share link: downloaded, then read (download stubbed; no network in tests)
fetched = []
P.fetch = lambda url, timeout=20: fetched.append(url) or CODE
class SyncThread:
    def __init__(self, target, daemon=None): self.target = target
    def start(self): self.target()
eb.threading.Thread = SyncThread
app.open_pob_import()
ui = app.pob_win.pob
ui["box"].insert("1.0", "pobb.in/AbC12")
ui["read"]()
for fn in list(root.timers):
    root.timers.remove(fn); fn()
check("link downloaded from PoB's address", fetched, ["https://pobb.in/pob/AbC12"])
check("form shown after download", ui["name"].get(), "Chronomancer Ice Nova (PoB)")
ui["add"]()
check("the link becomes the build's guide", app.build()["guide"], "https://pobb.in/AbC12")
bid2 = app.settings["build"]
# a download that fails
def boom(url, timeout=20):
    raise OSError("timed out")
P.fetch = boom
app.open_pob_import()
ui = app.pob_win.pob
ui["box"].insert("1.0", "https://poe.ninja/poe2/pob/zz9")
ui["read"]()
for fn in list(root.timers):
    root.timers.remove(fn); fn()
check("failed download explained", ui["status"].kw["text"].startswith("Couldn't get the build from poe.ninja (timed out)"), True)
app.pob_win.kw["protocol_WM_DELETE_WINDOW"]()
check("closing the window", app.pob_win, None)
# both builds come back after a restart
root.timers.clear()
eb2 = load_module()
root2 = tk.Tk()
app2 = eb2.App(root2)
check("added builds load at start", [b for b in app2.data.build_order if b.startswith("pob_")], [bid, bid2])
check("...and the last one is still chosen", app2.settings["build"], bid2)
# remove one from the build list: x, then 'Remove?'
app.settings["build"] = bid2
app.open_build_list()
xs = [w for w in alive(tk.Label) if w.kw.get("text") == "\u2715" and w.binds.get("<Button-1>")]
check("x next to every build (added ones too)", len(xs), len(app.data.build_order))
xs[-1].click()
check("asks first", xs[-1].kw["text"], "Remove?")
xs[-1].click()
check("removed", bid2 in app.data.builds, False)
check("switched to the build for your class", app.settings["build"], app.fallback_build())
check("...which is still listed", app.settings["build"] in app.data.build_order, True)
check("gone from the file", "[build %s]" % bid2 in open(eb.MY_BUILDS, encoding="utf-8").read(), False)
check("the other added build stays", bid in app.data.builds, True)
# a Maxroll guide link: the page's planner is found, then the planner's data is read
MAXJSON = T.planner_with_steps(open(T.fixture("maxroll_planner.json"), encoding="utf-8").read())
GUIDE = "https://maxroll.gg/poe2/build-guides/poisonburst-arrow-acolyte-of-chayula-build-guide"
fetched.clear()
P.fetch = lambda url, timeout=20: fetched.append(url) or (
    MAXJSON if "planners.maxroll.gg" in url else '<a href="/poe2/planner/w675g80h?variant=Ni9ameoi">Open in the planner</a>')
app.open_pob_import()
ui = app.pob_win.pob
ui["box"].insert("1.0", GUIDE)
ui["read"]()
for fn in list(root.timers):
    root.timers.remove(fn); fn()
check("guide page, then its planner", fetched, [GUIDE, "https://planners.maxroll.gg/profiles/poe2/w675g80h"])
check("Maxroll build in the form", (ui["name"].get(), [v.get() for v in ui["whens"]]),
      ("Goratha's Poisonburst Arrow Acolyte of Chayula (Maxroll)", ["start", "endgame", "level 85"]))
check("form says it's from Maxroll", any(w.kw.get("text") == "NAME (FROM MAXROLL'S PLANNER)" for w in alive(tk.Label)), True)
ui["add"]()
mb = app.build()
check("added with the guide as its link", (mb["name"], mb["guide"]), ("Goratha's Poisonburst Arrow Acolyte of Chayula (Maxroll)", GUIDE))
app.view_stage = 0
app.refresh_skills()
check("Skills tab shows the planner's rotation", app.skills_page.named.get("rotation", [])[:1],
      ["Clear: Poisonburst Arrow x5 (Poisonburst until 100% plaguebearer) > Plague Bearer (Use active at 100%)"])
check("...and its skills", [r["skill"] for r in app.skills_page.rows][:3], ["Into the Breach", "Toxic Growth", "Poisonburst Arrow"])
app.show_build_info()
check("build info lists its uniques", any("Splinterheart (Recurve Bow): weapon" in w.kw.get("text", "") for w in alive(tk.Label)), True)
app.close_popup()
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
