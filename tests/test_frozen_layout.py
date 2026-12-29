"""The .exe's layout, as PyInstaller unpacks it (the --add-data lines in the release workflow):
data, names, icon and rules in _MEIPASS; saves in %APPDATA%. Simulated with sys.frozen."""
import paths as T
import os, re, sys, shutil, tempfile, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))

# the --add-data lines the release workflow uses
wf = open(os.path.join(T.SRC, ".github", "workflows", "release.yml"), encoding="utf-8").read() \
    if os.path.isfile(os.path.join(T.SRC, ".github", "workflows", "release.yml")) else ""
adds = re.findall(r'--add-data "([^";]+);([^"]+)"', wf)
check("workflow packs data, names, icon and rules", sorted(d for _s, d in adds) if adds else "no workflow here",
      sorted([".", ".", ".", "poe2filter rules"]) if adds else "no workflow here")
work = tempfile.mkdtemp()
meipass = os.path.join(work, "_MEI1234")
os.makedirs(meipass)
for src, dest in adds or [("buddy.ico", "."), ("game_names.txt", "."), ("../exile_buddy_data.txt", "."),
                          ("../poe2filter rules", "poe2filter rules")]:
    s = os.path.normpath(os.path.join(T.PY, src))
    d = os.path.join(meipass, dest)
    if os.path.isdir(s):
        shutil.copytree(s, d)
    else:
        shutil.copy(s, d)
for f in os.listdir(T.PY):                    # the code, as PyInstaller would have it
    if f.endswith((".py", ".pyw")):
        shutil.copy(os.path.join(T.PY, f), meipass)
exe_dir = os.path.join(work, "Downloads")
os.makedirs(os.path.join(exe_dir, "buddy_saves"))
open(os.path.join(exe_dir, "buddy_saves", "settings.txt"), "w").write("build=shadow\nupdate_check=0\n")
open(os.path.join(exe_dir, "exile_buddy_data.txt"), "w").write("# an old folder version's data: ignored\n")
appdata = os.path.join(work, "AppData", "Roaming")
os.makedirs(appdata)
os.environ["APPDATA"] = appdata
sys.frozen, sys._MEIPASS = True, meipass
sys.executable = os.path.join(exe_dir, "Exile-Build-Buddy.exe")
sys.path.insert(0, meipass)
path = os.path.join(meipass, "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
check("data from inside the .exe", eb.DATA_PATH, os.path.join(meipass, "exile_buddy_data.txt"))
check("saves in %APPDATA%", eb.SAVE_DIR, os.path.join(appdata, "Exile Build Buddy"))
root = tk.Tk()
app = eb.App(root)
check("old buddy_saves brought over", (app.settings["build"], os.path.isfile(os.path.join(eb.SAVE_DIR, "settings.txt"))),
      ("shadow", True))
check("builds and route loaded", (len(app.data.builds), len(app.data.build_order) > 5), (7, True))
check("names table found", len(eb.P.names()["gem"]) > 1000, True)
check("start-up check off: none queued", app.update_job, None)
app.set_build("icenova")
path, made = app.rules_path(app.build())
check("hand-made rules copied out where you can open them",
      (path, made, os.path.isfile(path)), (os.path.join(eb.SAVE_DIR, "poe2filter rules", app.build()["filter"]), False, True))
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
