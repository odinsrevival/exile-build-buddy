"""The .exe updating itself from GitHub Releases, and keeping saves in %APPDATA%."""
import sys, os, io, json, hashlib, shutil, tempfile, time, importlib.util, importlib.machinery
import paths as T
sys.path.insert(0, T.FAKETK)
import tkinter as tk
SRC = T.SRC
work = tempfile.mkdtemp()
shutil.copytree(SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
U = eb.U
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))

# ============================================================ versions
check("version parse", (U.parse_version("v1.2.0"), U.parse_version("1.10"), U.parse_version("dev")),
      ((1, 2, 0), (1, 10), ()))
check("newer", (U.is_newer("1.0.1", "1.0.0"), U.is_newer("v1.10.0", "1.9.3"), U.is_newer("1.0", "1.0.0"),
                U.is_newer("0.9.9", "1.0.0"), U.is_newer("", "1.0.0")), (True, True, False, False, False))
check("the version comes from buddy_version.py", eb.VERSION, U.VERSION)

# ============================================================ asking GitHub
NEW = b"MZ" + b"new buddy " * 50000
SHA = hashlib.sha256(NEW).hexdigest()
release = {"tag_name": "v9.1.0", "html_url": "https://github.com/odinsrevival/exile-build-buddy/releases/tag/v9.1.0",
           "body": "## What's new\r\n\r\n- Build files from Mobalytics\r\n- Self-update\r\n",
           "assets": [{"name": "Exile-Build-Buddy.exe", "size": len(NEW),
                       "browser_download_url": "https://example.invalid/exe"},
                      {"name": "Exile-Build-Buddy.exe.sha256", "size": 90,
                       "browser_download_url": "https://example.invalid/sha"}]}
asked = []
r = U.latest(lambda url: asked.append(url) or release)
check("asks GitHub's latest-release address", asked, ["https://api.github.com/repos/odinsrevival/exile-build-buddy/releases/latest"])
check("release read", (r["version"], r["notes"], r["size"], r["url"], r["sha_url"]),
      ("9.1.0", ["## What's new", "- Build files from Mobalytics", "- Self-update"], len(NEW),
       "https://example.invalid/exe", "https://example.invalid/sha"))
def raises(n, fn, words):
    try:
        fn()
    except U.UpdateError as e:
        check(n, words in str(e), True)
        if words not in str(e):
            print("     message:", e)
        return
    check(n, "no error", words)
raises("no release yet", lambda: U.latest(lambda url: {"message": "Not Found"}), "didn't list a release")
raises("no .exe in it yet", lambda: U.download(dict(r, url=None), os.path.join(work, "x.exe")), "no .exe")

# ============================================================ downloading and swapping
class Resp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): self.close()
def opener_for(exe_bytes, sha_text):
    return lambda url, timeout: Resp(sha_text.encode() if url.endswith("sha") else exe_bytes)
d = tempfile.mkdtemp()
exe = os.path.join(d, "Exile Build Buddy.exe")
open(exe, "wb").write(b"MZ old buddy")
seen = []
new_path = U.download(r, exe, lambda got, size: seen.append((got, size)), opener_for(NEW, SHA + "  Exile-Build-Buddy.exe\n"))
check("downloaded next to the old one, checksum OK", (new_path, open(new_path, "rb").read() == NEW), (exe + ".new", True))
check("progress reported", (seen[-1], len(seen) > 1), ((len(NEW), len(NEW)), True))
raises("wrong checksum: nothing changed", lambda: U.download(r, exe, None, opener_for(NEW + b"x", SHA)), "didn't match")
check("...and the half download removed", sorted(os.listdir(d)), ["Exile Build Buddy.exe"])
raises("bad checksum file", lambda: U.download(r, exe, None, opener_for(NEW, "<html>not found</html>")), "doesn't look right")
U.download(r, exe, None, opener_for(NEW, SHA))
U.swap(exe, exe + ".new")
check("swapped: new in place, old kept as .old", (open(exe, "rb").read() == NEW, open(exe + ".old", "rb").read()),
      (True, b"MZ old buddy"))
launched = []
U.relaunch(exe, lambda args, **kw: launched.append((args, kw["env"].get("PYINSTALLER_RESET_ENVIRONMENT"), kw["cwd"])))
check("starts the new one as its own program", launched, [([exe, "--updated"], "1", d)])
U.clean_up(exe)
check("next start deletes the old one", sorted(os.listdir(d)), ["Exile Build Buddy.exe"])
os.chmod(d, 0o555)
if os.access(d, os.W_OK):               # running as root: permissions don't stop it, skip
    print("skip read-only folder (running as root)")
else:
    raises("read-only folder", lambda: U.download(r, exe, None, opener_for(NEW, SHA)), "won't let the buddy write")
os.chmod(d, 0o755)
check("only the .exe updates itself", U.can_update(), False)

# ============================================================ saves moved to %APPDATA% (the .exe)
old_saves = os.path.join(work, "oldfolder", "buddy_saves")
os.makedirs(os.path.join(old_saves, "Frosty"))
open(os.path.join(old_saves, "settings.txt"), "w").write("build=icenova\n")
open(os.path.join(old_saves, "my_builds.txt"), "w").write("# mine\n")
new_saves = os.path.join(work, "appdata", "Exile Build Buddy")
real = (eb.FROZEN, eb.SAVE_DIR, eb.OLD_SAVES, sys.executable)
eb.FROZEN, eb.SAVE_DIR, eb.OLD_SAVES = True, new_saves, old_saves
sys.executable = os.path.join(work, "oldfolder", "Exile Build Buddy.exe")
open(sys.executable + ".old", "w").write("old")
check("first start of the .exe: brings buddy_saves over", eb.prepare_saves(),
      "Brought over your settings, progress and added builds from buddy_saves.")
check("...copied, old folder left alone", (sorted(os.listdir(new_saves)), os.path.isdir(old_saves)),
      (["Frosty", "my_builds.txt", "settings.txt"], True))
check("...and the .old from an update deleted", os.path.exists(sys.executable + ".old"), False)
open(os.path.join(new_saves, "settings.txt"), "w").write("build=shadow\n")
check("second start: nothing copied again", (eb.prepare_saves(), open(os.path.join(new_saves, "settings.txt")).read()),
      ("", "build=shadow\n"))
eb.FROZEN, eb.SAVE_DIR, eb.OLD_SAVES, sys.executable = real
check("run from the Python files: nothing moves", eb.prepare_saves(), "")

# ============================================================ Settings and the start-up check
class SyncThread:
    def __init__(self, target, daemon=None): self.target = target
    def start(self): self.target()
eb.threading.Thread = SyncThread
os.makedirs(eb.SAVE_DIR, exist_ok=True)
log = os.path.join(work, "Client.txt")
open(log, "w").write("start\n")
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\n" % log)
root = tk.Tk()
def run_timers():
    for _ in range(50):
        if not root.timers:
            return
        for fn in list(root.timers):
            root.timers.remove(fn); fn()
app = eb.App(root)
check("defaults: check at start on", (app.settings["update_check"], app.settings["update_last"]), ("1", "0"))
run_timers()
def alive(cls):
    return [w for w in tk.ALL if isinstance(w, cls) and w.alive]
calls = []
U.latest = lambda get=None: calls.append(1) or dict(r)
check("run from Python files: no check at start", calls, [])
eb.FROZEN = True
app2 = eb.App(root)
run_timers()
check("the .exe checks at start", calls, [1])
check("...a banner says there's a new version", (app2.banner_on, app2.banner_tab, app2.banner_text),
      (True, "update", "Version 9.1.0 of the buddy is out (you have %s). Click to update it." % eb.VERSION))
check("...time of the check saved", time.time() - float(app2.settings["update_last"]) < 60, True)
app3 = eb.App(root)
run_timers()
check("checked less than a day ago: not again", calls, [1])
eb.FROZEN = False

app.open_settings()
win = [w for w in alive(tk.Toplevel) if w.kw.get("title") == "Exile Build Buddy - Settings"][-1]
ui = win.update_ui
check("Settings: version shown", any(w.kw.get("text") == "Version " + eb.VERSION for w in alive(tk.Label)), True)
check("Settings: check-at-start box", ui["toggle"].kw["text"], "\u2611  Check for a new version when it starts (once a day)")
U.latest = lambda get=None: dict(r, version=eb.VERSION)
ui["check"](); run_timers()
check("up to date", ui["status"].kw["text"], "You have the newest version.")
U.latest = lambda get=None: (_ for _ in ()).throw(U.UpdateError("Couldn't reach GitHub (offline)."))
ui["check"](); run_timers()
check("offline", ui["status"].kw["text"], "Couldn't reach GitHub (offline).")
U.latest = lambda get=None: dict(r)
ui["check"](); run_timers()
check("newer, from the Python files: points to GitHub", ui["status"].kw["text"].splitlines()[0::4],
      ["Version 9.1.0 is out.", "You're running the Python files: get the new ones from the GitHub page."])
check("...no Update button there", [getattr(w, "text", None) for w in ui["actions"].winfo_children()], [None])
U.can_update = lambda: True
ui["check"](); run_timers()
btn = [w for w in ui["actions"].winfo_children() if getattr(w, "text", None) == "Update and restart"]
check("the .exe: Update and restart", len(btn), 1)
check("...with the release notes", ui["status"].kw["text"].splitlines(),
      ["Version 9.1.0 is out.", "  ## What's new", "  - Build files from Mobalytics", "  - Self-update"])
# pressing it: download, swap, restart
d2 = tempfile.mkdtemp()
fake_exe = os.path.join(d2, "Exile Build Buddy.exe")
open(fake_exe, "wb").write(b"MZ old")
steps = []
real_exe = sys.executable
sys.executable = fake_exe
def fake_download(rel, exe, progress=None):
    steps.append(("download", exe))
    progress(10, 20)
    open(exe + ".new", "wb").write(NEW)
    return exe + ".new"
U.download = fake_download
U.relaunch = lambda exe: steps.append(("relaunch", exe))
quit_calls = []
app.quit = lambda: quit_calls.append(1)
btn[0].command(); run_timers()
sys.executable = real_exe
check("update: downloads, swaps, starts the new one, closes", (steps, quit_calls, open(fake_exe, "rb").read() == NEW),
      ([("download", fake_exe), ("relaunch", fake_exe)], [1], True))
U.download = lambda rel, exe, progress=None: (_ for _ in ()).throw(U.UpdateError("The download stopped (reset)."))
app.update_job = None
btn = [w for w in ui["actions"].winfo_children() if getattr(w, "text", None) == "Update and restart"]
btn[0].command(); run_timers()
check("failed download: says so, stays open", (ui["status"].kw["text"], quit_calls), ("The download stopped (reset).", [1]))
ui["toggle"].binds["<Button-1>"](None)
check("unticked", ui["toggle"].kw["text"].startswith("\u2610"), True)
[w for w in alive(eb.RButton) if w.text == "Save"][-1].command()
check("turning the start-up check off is saved", (app.settings["update_check"],
      "update_check=0" in open(os.path.join(eb.SAVE_DIR, "settings.txt")).read()), ("0", True))

# banner after an update
sys.argv.append("--updated")
app4 = eb.App(root)
sys.argv.remove("--updated")
check("after an update: banner with the version", (app4.banner_text, app4.banner_tab),
      ("Updated to version %s. Click to see what's new." % eb.VERSION, "update_notes"))
opened = []
eb.webbrowser.open = lambda url: opened.append(url)
app4.open_banner()
check("...clicking it opens the release page", (opened, app4.banner_on), ([U.PAGE], False))
check("no errors", (app.error_shown, app2.error_shown, app4.error_shown), (False, False, False))
print("\nFAILURES:", fails)
