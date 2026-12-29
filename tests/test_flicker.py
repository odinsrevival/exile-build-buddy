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
open(log, "w").write("start\n" + L(": IceOdin (Sorceress) is now level 3") + D(2, "G1_2") + L(": You have entered Clearfell."))
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=icenova\n" % log)
root = tk.Tk()
app = eb.App(root)
app.poll_log()
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))

# fake Win32 so the paint pause runs
calls = []
class U:
    def SendMessageW(self, h, msg, w, l): calls.append(("redraw", w))
    def RedrawWindow(self, h, a, b, f): calls.append(("paint", f))
eb.user32 = U()
root.winfo_ismapped = lambda: True
root.winfo_id = lambda: 1234

def widgets():
    return sorted(id(w) for w in tk.ALL if w.alive)
def pauses():
    return [c for c in calls if c[0] == "redraw"], [c for c in calls if c[0] == "paint"]

# ticking a step: the route canvas is redrawn; no widget made or destroyed, no window pause
page = app.route_page
before = widgets()
geom = root.kw["geometry"]
del calls[:]
row = page.rows[2]
status_before = row["status"]
page.fire(row["tag"])
check("tick changes the step", page.rows[2]["status"] != status_before, True)
check("tick: no widget created or destroyed", widgets(), before)
check("tick: no paint pause needed (canvas only)", calls, [])
page.fire(page.rows[2]["tag"])
check("untick restores the status", page.rows[2]["status"], status_before)
# hover: one colour change
n_items = len(page.items)
page.fire(page.rows[0]["tag"], "<Enter>")
page.fire(page.rows[0]["tag"], "<Leave>")
check("hover: nothing redrawn", (len(page.items), calls), (n_items, []))
# a reward: the list and the warning above it redraw; the window pauses only if the warning
# appears or goes (it changes the height of the part above the list)
app.pick_act(1)
rid = [w["id"] for r in page.rows for w in r["rewards"]][0]
del calls[:]
page.fire("rw:" + rid)
check("reward ticked", rid in app.done, True)
check("reward: no widget created or destroyed", widgets(), before)
check("reward in the current act: no pause", calls, [])
page.fire("rw:" + rid)
# zone change, same act: canvases only (heads-up off, so the zone card keeps its height)
app.settings["headsup"] = "0"
app.refresh_all()
del calls[:]
with open(log, "a") as f:
    f.write(D(6, "G1_3") + L(": You have entered Mud Burrow."))
app.poll_log()
check("zone change: no widget created or destroyed", widgets(), before)
check("zone change: no paint pause", calls, [])
check("zone shown", app.now.named["zone"], "Mud Burrow")
# with the heads-up on, a zone with a different heads-up changes the card's height: one paint
app.settings["headsup"] = "1"
app.refresh_all()
del calls[:]
with open(log, "a") as f:
    f.write(D(7, "G1_4") + L(": You have entered The Grelwood."))
app.poll_log()
r, pnt = pauses()
check("zone change with a heads-up: at most one paint", len(pnt) <= 1 and len(r) == 2 * len(pnt), True)
check("heads-up shown", "headsup" in app.now.named, True)
check("heads-up: no widget created or destroyed", widgets(), before)
# a zone far above you: the warning makes the zone card taller -> one pause, one paint
del calls[:]
h0 = app.now.height_now
with open(log, "a") as f:
    f.write(D(30, "G2_3") + L(": You have entered The Mawdun Quarry."))
app.poll_log()
r, pnt = pauses()
check("warning shown", "warn" in app.now.named, True)
check("card grew", app.now.height_now > h0, True)
check("taller card: paused once, painted once", (r, len(pnt)), ([("redraw", 0), ("redraw", 1)], 1))
check("taller card: no widget created or destroyed", widgets(), before)
check("window never changed size", root.kw["geometry"], geom)
check("paint pause finished", app._freeze, 0)
# switching tabs: one pause, one paint, no widgets made
del calls[:]
app.show_tab("skills")
app.show_tab("xp")
app.show_tab("route")
r, pnt = pauses()
check("three tab switches: three paints", len(pnt), 3)
check("tabs: no widget created or destroyed", widgets(), before)
# a reminder opened from the banner: new tab and smaller card in one paint
app.show_banner(["Level 10: something"], "skills")
del calls[:]
app.now.fire("banner")
r, pnt = pauses()
check("banner click: one paint", (len(pnt), app.tab, app.banner_on), (1, "skills", False))
# painting resumes even if something fails while paused
del calls[:]
try:
    with app.frozen():
        raise ValueError("boom")
except ValueError:
    pass
check("painting resumes after an error", [c for c in calls if c[0] == "redraw"], [("redraw", 0), ("redraw", 1)])
check("pause counter back to 0", app._freeze, 0)
# not on screen yet: no pause at all
root.winfo_ismapped = lambda: False
del calls[:]
app.show_tab("xp")
check("hidden window: no pause", calls, [])
root.winfo_ismapped = lambda: True
# act buttons only redraw when they change
redraws = []
for b in app.act_btns.values():
    b.draw = (lambda b=b: redraws.append(b.text))
app.pick_act(app.current_act())
check("act buttons not redrawn when unchanged", redraws, [])
# word wrap
pg = app.xp_page
check("wrap at the width", pg.wrap("aaa bbb ccc", eb.F_SMALL, 8 * 7), ["aaa bbb", "ccc"])
check("long word is cut", pg.wrap("abcdefghij", eb.F_SMALL, 8 * 4), ["abcd", "efgh", "ij"])
check("line breaks kept", pg.wrap("a\nb", eb.F_SMALL, 400), ["a", "b"])
check("empty text is one empty line", pg.wrap("", eb.F_SMALL, 400), [""])
print("\nFAILURES:", fails)
