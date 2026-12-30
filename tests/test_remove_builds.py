import paths as T  # noqa: E402  (where the program and fixtures are)
"""Removing any build from the build list, and bringing back the ones that came with the buddy."""
import sys, os, shutil, tempfile, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
SRC = T.SRC
work = tempfile.mkdtemp()
shutil.copytree(SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
C, P = eb.C, eb.P
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))
def alive(cls):
    return [w for w in tk.ALL if isinstance(w, cls) and w.alive]
def labels(text):
    return [w for w in alive(tk.Label) if w.kw.get("text") == text]
def x_for(app, bid):
    """The x on a build's row (rows are in build order)."""
    xs = labels("\u2715")
    return xs[app.data.build_order.index(bid)]
def remove(app, bid):
    x = x_for(app, bid)
    x.binds["<Button-1>"](None); x.binds["<Button-1>"](None)

log = os.path.join(work, "Client.txt")
open(log, "w").write("start\n2026/12/28 10:00:00 1 a [INFO Client 1] : IceOdin (Sorceress) is now level 40\n")
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=shadow\n" % log)
data0 = C.load_data(os.path.join(SRC, "exile_buddy_data.txt"))
ALL = list(data0.build_order)
root = tk.Tk()
app = eb.App(root)
app.poll_log()
app.set_build("shadow")

app.open_build_list()
check("every build has an x, the included ones too", len(labels("\u2715")), len(ALL))
x = x_for(app, "shadow")
x.binds["<Button-1>"](None)
check("first click asks", (x.kw.get("text"), "shadow" in app.data.builds), ("Remove?", True))
x.binds["<Button-1>"](None)
check("second click removes it from the list", ("shadow" in app.data.builds, "shadow" in app.data.build_order), (False, False))
check("kept in settings", app.settings.get("removed_builds"), "shadow")
check("the data file is untouched", "[build shadow]" in open(os.path.join(work, "pkg", "exile_buddy_data.txt"), encoding="utf-8").read(), True)
check("you were using it: switched to the build for your class", app.settings["build"], "icenova")
check("Removed section with bring back", ([w.kw.get("text") for w in alive(tk.Label) if w.kw.get("text") == "REMOVED" or
                                          w.kw.get("text") == "Removed"][:1] != [], len(labels("bring back"))), (True, 1))
remove(app, "maa")
check("two removed, in list order", app.settings["removed_builds"], ",".join(b for b in ALL if b in ("shadow", "maa")))
check("cycling skips removed builds", all(app.data.build_order[i] not in ("shadow", "maa") for i in range(len(app.data.build_order))), True)
check("class picks skip them", C.builds_for_class(app.data, "Shadow"), [])

# restart: still removed
app.close_popup()
root2 = tk.Tk()
app2 = eb.App(root2)
check("still removed after a restart", sorted(app2.removed), ["maa", "shadow"])
check("list without them", app2.data.build_order, [b for b in ALL if b not in ("shadow", "maa")])
app2.open_build_list()
back = labels("bring back")
check("bring back links", len(back), 2)
back[0].binds["<Button-1>"](None)      # shadow comes first in the list order
check("brought back to its own place", app2.data.build_order, [b for b in ALL if b != "maa"])
check("settings follow", app2.settings["removed_builds"], "maa")
lbl = [w for w in labels("bring back")]
lbl[0].binds["<Button-1>"](None)
check("all back", (app2.data.build_order, app2.settings["removed_builds"], app2.removed), (ALL, "", {}))
check("no Removed section when none are removed", labels("bring back"), [])

# an added build: x deletes it for good (from my_builds.txt)
info = P.read(open(os.path.join(T.SAMPLES, "pob_made_up.xml"), encoding="utf-8").read())
b = P.make_build(app2.data, info, "Mine", [P.first_when(info, i) for i in range(len(info["sets"]))])
P.save(eb.MY_BUILDS, b)
app2.data.builds[b["id"]] = dict(b, imported=True)
app2.data.build_order.append(b["id"])
app2.open_build_list()
remove(app2, b["id"])
check("added build deleted from the file", (b["id"] in app2.data.builds, b["id"] in open(eb.MY_BUILDS, encoding="utf-8").read()),
      (False, False))
check("...not listed under Removed", (app2.removed, labels("bring back")), ({}, []))

# one build always stays
for bid in ALL[:-1]:
    app2.open_build_list()
    remove(app2, bid)
app2.open_build_list()
check("the last build has no x", (app2.data.build_order, labels("\u2715")), ([ALL[-1]], []))
check("and it's in use", app2.settings["build"], ALL[-1])
app2.close_popup()
root3 = tk.Tk()
app3 = eb.App(root3)
check("restart with all but one removed", app3.data.build_order, [ALL[-1]])
check("no errors", (app.error_shown, app2.error_shown, app3.error_shown), (False, False, False))
print("\nFAILURES:", fails)
