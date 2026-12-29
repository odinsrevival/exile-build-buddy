import paths as T  # noqa: E402  (where the program and fixtures are)
import sys, os, shutil, tempfile, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
import webbrowser
webbrowser.open = lambda url: OPENED.append(url)
OPENED = []
SRC = T.SRC
work = tempfile.mkdtemp()
shutil.copytree(SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
WB = eb.WB
log = os.path.join(work, "Client.txt")
L = lambda s: "2026/12/28 10:00:00 1 a [INFO Client 1] " + s + "\n"
D = lambda lvl, code: '2026/12/28 10:00:00 1 a [DEBUG Client 1] Generating level %d area "%s" with seed 1\n' % (lvl, code)
open(log, "w").write("start\n" + L(": PBMonkOdin (Monk) is now level 13") + D(35, "G3_1") + L(": You have entered Jungle Ruins.")
                     + L(": PoisonousOdin (Shadow) is now level 14") + D(13, "G1_5") + L(": You have entered The Grelwood."))
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=shadow\n" % log)
root = tk.Tk()
app = eb.App(root)
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))
def alive(cls):
    return [w for w in tk.ALL if isinstance(w, cls) and w.alive]
def labels_with(prefix):
    return [w for w in alive(tk.Label) if str(w.kw.get("text", "")).startswith(prefix)]

check("starts on route tab", app.tab, "route")
check("tabs drawn", [t for t in app.tabbar.texts()], ["Route", "XP", "Skills", "Item check", "\u2699"])
check("window has one fixed size", root.kw["geometry"], "452x720+20+120")
app.poll_log()
now = app.now.named
check("character line", now["status"], "PoisonousOdin  \u00b7  Level 14")
check("zone title", now["zone"], "The Grelwood")
check("zone details", now["meta"], "Act 1  \u00b7  area level 13")
check("XP pill", app.pill.text, "XP 100%")
check("route heading", app.route_head.named["title"], "ACT 1 ROUTE")
check("act 1 button on", [a for a, b in app.act_btns.items() if b.on], [1])
check("route position from last zone", app.data.route[app.tracker.pos]["id"], "a1s5")
page = app.route_page
rows = page.rows
check("every step of the act drawn", len(rows), len(eb.C.route_for_act(app.data, 1)))
here = [i for i, r in enumerate(rows) if r["status"] == "here"][0]
check("row states", [r["status"] for r in rows[here - 1:here + 2]], ["skipped", "here", "todo"])
check("numbered circles", [r["glyph"] for r in rows[here - 1:here + 2]], ["\u21b7", "5", "6"])
check("HERE badge", page.texts().count("HERE"), 1)
check("rows don't overlap", all(rows[i]["y1"] < rows[i + 1]["y0"] for i in range(len(rows) - 1)), True)
check("list opens on HERE, one step above it at the top", page.top(), rows[here - 1]["y0"])
# hover: one colour change, nothing redrawn
r0 = rows[0]
back = lambda r: [k for t, a, k in page.items if t == "rect" and r["tag"] in k.get("tags", ())][0]
ids = [k["_id"] for t, a, k in page.items]
page.fire(r0["tag"], "<Enter>")
check("hover lights the row", (back(r0)["fill"], page.kw.get("cursor")), (eb.ROW_HOVER, "hand2"))
check("hover redraws nothing", [k["_id"] for t, a, k in page.items], ids)
page.fire(r0["tag"], "<Leave>")
check("leave puts it back", (back(r0)["fill"], page.kw.get("cursor")), (eb.PANEL, ""))
page.fire(rows[here]["tag"], "<Enter>")
check("HERE row keeps its colour under the mouse", back(rows[here])["fill"], eb.HILITE)
page.fire(rows[here]["tag"], "<Leave>")
# live zone change
with open(log, "a") as f:
    f.write(D(14, "G1_6") + L(": You have entered The Red Vale."))
app.poll_log()
check("live move to Red Vale", app.data.route[app.tracker.pos]["id"], "a1s6")
check("route saved per character", '"pos": 5' in open(os.path.join(eb.SAVE_DIR, "PoisonousOdin", "route.json")).read(), True)
check("list follows the game", page.top(), page.rows[[r["idx"] for r in page.rows].index(app.tracker.pos) - 1]["y0"])
before = page.rows[0]["status"]
app.scroll_route(-30)
check("wheel up to the top", (page.top(), app.route_offset), (0, 0))
app.scroll_route(3)
place = page.top()
check("scrolled 3 units", place, 48)
page.fire(page.rows[0]["tag"])
check("click toggles a step", page.rows[0]["status"] != before, True)
check("ticking keeps the list where it was", page.top(), place)
page.fire(page.rows[0]["tag"])
check("click again unticks", page.rows[0]["status"], before)
app.pick_act(1)
app.scroll_route(-30)
cold = [r for r in page.rows if any(w["id"] == "a1_cold" for w in r["rewards"])]
check("reward chip under one step", len(cold), 1)
cold_texts = lambda: [t for t in page.texts() if "Cold Resistance" in t]
cold_fill = lambda: [k["fill"] for t, a, k in page.items if t == "poly" and "rw:a1_cold" in k.get("tags", ())]
check("reward chip text", cold_texts(), ["\u2605 +10% Cold Resistance"])
page.fire("rw:a1_cold", "<Enter>")
check("reward chip edge turns gold under the mouse",
      [k["outline"] for t, a, k in page.items if t == "poly" and "rw:a1_cold" in k.get("tags", ())], [eb.GOLD2])
page.fire("rw:a1_cold")
check("reward ticked", "a1_cold" in app.done, True)
check("ticked chip turns green", (cold_texts(), cold_fill()), (["\u2713 +10% Cold Resistance"], [eb.CHIP["done"][0]]))
check("step not ticked by the reward click", page.rows[[r["id"] for r in page.rows].index(cold[0]["id"])]["status"],
      cold[0]["status"])
app.pick_act(3)
check("act 3 button on", [a for a, b in app.act_btns.items() if b.on], [3])
check("act 3 heading", app.route_head.named["title"], "ACT 3 ROUTE")
app.pick_act(5)
check("act 5 says other guides", page.named["source"].startswith("Acts 5"), True)
# mouse wheel: scrolls the page under the pointer, nothing else
app.pick_act(1)
app.scroll_route(-30)
W_EV = lambda d: type("E", (), {"x_root": 5, "y_root": 5, "delta": d, "num": "??"})
tk.POINTER["widget"] = page
app.on_wheel(W_EV(-120))
check("wheel notch down scrolls the route 3 units", (page.top(), app.route_offset), (48, 48))
app.on_wheel(W_EV(40)); app.on_wheel(W_EV(40))
check("touchpad: small steps add up", page.top(), 16)
tk.POINTER["widget"] = app.title_lbl
app.on_wheel(W_EV(-120))
check("wheel over the title bar does nothing", page.top(), 16)
tk.POINTER["widget"] = None
app.on_wheel(W_EV(-120))
check("wheel over nothing is fine", page.top(), 16)
tk.POINTER["widget"] = page
app.on_wheel(type("E", (), {"x_root": 5, "y_root": 5, "delta": 0, "num": 5}))
check("Linux wheel button", page.top(), 64)
tk.POINTER["widget"] = None
check("window kept its size", root.kw["geometry"], "452x720+20+120")
# XP warning on a high zone
with open(log, "a") as f:
    f.write(D(35, "G3_1") + L(": You have entered Jungle Ruins."))
app.poll_log()
check("XP warning shown", app.now.named.get("warn", "").startswith("\u26a0 This zone costs XP: 1%"), True)
check("pill severe colours", app.pill.items[0][2]["fill"], eb.PILL["severe"][0])
check("route follows the game to act 3", app.route_head.named["title"], "ACT 3 ROUTE")
app.show_tab("xp")
check("xp tab shown", (app.tabs["xp"].packed, app.tabs["route"].packed), (True, False))
check("xp card red", app.xp_card_colours, eb.XP_CARD["severe"])
check("xp big number", app.xp_page.named["big"], "1%")
check("xp chart 13 rows", len(app.xp_page.rows), 13)
check("current area row highlighted", ([r["level"] for r in app.xp_page.rows if r["current"]],
      any(k.get("fill") == eb.HILITE for t, a, k in app.xp_page.items)), ([35], True))
# town: no XP
with open(log, "a") as f:
    f.write(D(44, "G3_town") + L(": You have entered Ziggurat Encampment."))
app.poll_log()
check("town line", app.now.named["xp"], "Town / hideout: no monsters, no XP")
check("warning hidden in town", "warn" in app.now.named, False)
# rings: compare with both
T = open(os.path.join(T.HERE, "test_core.py")).read()
RING1 = T.split('RING1 = """')[1].split('"""')[0]
RING2 = RING1.replace("+40 to maximum Life", "+20 to maximum Life").replace("Blood Loop", "Weak Loop")
NEWRING = RING1.replace("Blood Loop", "New Loop").replace("+25% to Lightning Resistance", "+25% to all Elemental Resistances")
tk.CLIPBOARD["text"] = RING1; app.check_clipboard()
check("item tab after check", app.tab, "item")
check("save buttons for both rings", [b.text for b in app.slot_btns.winfo_children()], ["Save as ring 1", "Save as ring 2"])
app.slot_btns.winfo_children()[0].invoke()
tk.CLIPBOARD["text"] = RING2; app.check_clipboard()
app.slot_btns.winfo_children()[1].invoke()
tk.CLIPBOARD["text"] = NEWRING; app.check_clipboard()
check("verdict pill", app.tip_verdict.text, "UPGRADE")
text = app.tip_text.text
check("compares with ring 1", "vs ring 1: Blood Loop (Iron Ring)" in text, True)
check("compares with ring 2", "vs ring 2: Weak Loop (Iron Ring)" in text, True)
check("says which to replace", "Best swap: replace your ring 2" in text, True)
check("best ring's save button highlighted", [b.on for b in app.slot_btns.winfo_children()], [False, True])
check("card takes rarity colour", app.tip_card.fill, eb.RARITY_BG["Rare"])
# orb, hotkeys, tray, buttons
app.toggle_fold()
check("folded: main hidden, orb shown", (root.kw["state"], app.orb.kw["state"]), ("withdrawn", "normal"))
check("orb shows XP", "XP" in app.orb_canvas.texts(), True)
app.orb_press(type("E", (), {"x_root": 10, "y_root": 10})); app.orb_release()
check("click orb unfolds", (app.folded, root.kw["state"]), (False, "normal"))
WB.events.put(("hotkey", "show")); app.poll_events()
check("hotkey hides", app.user_hidden, True)
WB.events.put(("tray", "toggle")); app.poll_events()
check("tray click shows", app.user_hidden, False)
app.ct_btn.invoke()
check("click-through button", (app.click_through, app.ct_btn.on, app.title_lbl.kw["text"]),
      (True, True, "Click-through on (CTRL+ALT+T)"))
check("gold window edge in click-through", app.shell_box.outline, eb.GOLD)
WB.events.put(("hotkey", "click")); app.poll_events()
check("click-through off", (app.click_through, app.shell_box.outline), (False, eb.LINE))
WB.events.put(("menu", "fold")); app.poll_events()
check("menu folds", app.folded, True)
WB.events.put(("menu", "settings")); app.poll_events()
check("settings unfolds and opens", app.folded, False)
hk_entries = [w for w in alive(tk.Entry)]
check("hotkey fields", [e.kw["textvariable"].get() for e in hk_entries][-3:], ["ctrl+alt+b", "ctrl+alt+t", "ctrl+alt+o"])
save = [w for w in alive(eb.RButton) if w.text == "Save"][-1]
check("save is the gold button", save.on, True)
save.invoke()
check("settings saved", app.settings["hotkey_fold"], "ctrl+alt+o")
app.tab_click(app.tab_spans[-1][0] + 2)
check("gear tab opens settings", any(w.kw.get("title", "").endswith("Settings") for w in alive(tk.Toplevel)), True)
app.tab_click(app.tab_spans[1][0] + 2)
check("tab click switches", app.tab, "xp")
app.open_build_list()
check("build list popup", len([w for w in alive(tk.Label) if w.kw.get("text", "").startswith(("\u25c6  ", "\u25c7  "))]) >= 7, True)
app.close_popup()
app.cycle_build(1)
check("next build", app.settings["build"], app.data.build_order[1])
app.open_guide()
check("guide link opens", OPENED[-1].startswith("https://"), True)
app.poll_log()
app.show_gear()
check("gear popup lists ring 1", any("Ring 1:  Blood Loop" in w.kw.get("text", "") for w in alive(tk.Label)), True)
pob = app.open_pob_import()
drawn = [k for w in alive(tk.Canvas) for t, a, k in w.items if t == "text"]
check("Add a build: \"From a file\" is bold and in quotes",
      [("bold" in k["font"], k["fill"]) for k in drawn if k["text"] == '"From a file"'], [(True, eb.MUTED)])
check("Add a build: no stars left in the text", any("**" in k["text"] for k in drawn), False)
pob.kw["protocol_WM_DELETE_WINDOW"]()
check("no errors", app.error_shown, False)
WB.events.put(("menu", "quit")); app.poll_events()
check("quit closes", root.alive, False)
print("\nFAILURES:", fails)

# safety net: a tiny window falls back to the plain one
root2 = tk.Tk()
app2 = eb.App(root2)
root2.winfo_width = lambda: 1
root2.winfo_height = lambda: 1
app2.check_visible()
check("tiny window falls back to plain", (root2.kw.get("geometry"), root2.kw.get("bg")), ("470x720", eb.BG))
check("logged it", "Window came out 1x1" in open(os.path.join(eb.SAVE_DIR, "error_log.txt")).read(), True)
check("single-instance check is off outside Windows", eb.already_running(), False)
print("\nFAILURES:", fails)
