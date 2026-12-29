"""Exile Build Buddy - updating itself from GitHub.

The .exe is built by GitHub from github.com/odinsrevival/exile-build-buddy and posted on its Releases
page. This asks GitHub for the newest release (when you click Check for updates, or once a day at
start if Settings allows it), and only when you click Update and restart does it download the new
.exe, check it against the release's SHA-256, and swap it in. Windows won't let a running program
overwrite itself, but it can rename itself: the old .exe becomes "....exe.old" and is deleted on the
next start. It talks to GitHub only, never to the game.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request

from buddy_version import VERSION

REPO = "odinsrevival/exile-build-buddy"
API = "https://api.github.com/repos/%s/releases/latest" % REPO
PAGE = "https://github.com/%s/releases/latest" % REPO
HOME = "https://github.com/%s" % REPO
ASSET = "Exile-Build-Buddy.exe"
MAX_SIZE = 200 * 1024 * 1024
CHUNK = 256 * 1024


class UpdateError(Exception):
    """Something to tell you, in plain words."""


def parse_version(text):
    """(1, 2, 0) for 'v1.2.0' or '1.2'; () if there's no number."""
    m = re.match(r"^\s*v?(\d+(?:\.\d+)*)", text or "")
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def is_newer(theirs, ours=VERSION):
    a, b = parse_version(theirs), parse_version(ours)
    n = max(len(a), len(b))
    return bool(a) and a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def can_update():
    """Only the .exe swaps itself; run from Python, you update the files instead."""
    return bool(getattr(sys, "frozen", False)) and sys.executable.lower().endswith(".exe")


def _open(url, timeout, accept="application/octet-stream"):
    req = urllib.request.Request(url, headers={"User-Agent": "ExileBuildBuddy/" + VERSION, "Accept": accept})
    return urllib.request.urlopen(req, timeout=timeout)


def get_json(url, timeout=15):
    try:
        with _open(url, timeout, "application/vnd.github+json") as r:
            return json.loads(r.read(2 * 1024 * 1024).decode("utf-8"))
    except Exception as e:
        raise UpdateError("Couldn't reach GitHub (%s). Check your internet connection and try again."
                          % (getattr(e, "reason", None) or e))


def latest(get=get_json):
    """The newest release: {version, notes, url, sha_url, size, page}."""
    d = get(API)
    if not isinstance(d, dict) or not d.get("tag_name"):
        raise UpdateError("GitHub didn't list a release yet.")
    assets = {a.get("name"): a for a in d.get("assets") or [] if isinstance(a, dict)}
    exe, sha = assets.get(ASSET), assets.get(ASSET + ".sha256")
    notes = [ln.rstrip() for ln in str(d.get("body") or "").replace("\r", "").split("\n")]
    return {"version": str(d["tag_name"]).lstrip("vV"), "notes": [ln for ln in notes if ln.strip()][:12],
            "url": exe and exe.get("browser_download_url"), "size": exe and exe.get("size") or 0,
            "sha_url": sha and sha.get("browser_download_url"), "page": d.get("html_url") or PAGE}


def download(info, exe_path, progress=None, opener=_open):
    """Download the new .exe next to the old one (as .exe.new) and check its SHA-256. Gives its path."""
    if not info.get("url") or not info.get("sha_url"):
        raise UpdateError("That release has no .exe to download yet (GitHub may still be building it). "
                          "Try again in a few minutes.")
    try:
        with opener(info["sha_url"], 30) as r:
            want = r.read(4096).decode("ascii", "replace").split()[0].lower()
    except Exception as e:
        raise UpdateError("Couldn't download the update's checksum (%s)." % (getattr(e, "reason", None) or e))
    if not re.fullmatch(r"[0-9a-f]{64}", want):
        raise UpdateError("The update's checksum file doesn't look right, so nothing was changed.")
    new_path = exe_path + ".new"
    h, got = hashlib.sha256(), 0
    try:
        with opener(info["url"], 60) as r, open(new_path, "wb") as f:
            while True:
                chunk = r.read(CHUNK)
                if not chunk:
                    break
                got += len(chunk)
                if got > MAX_SIZE:
                    raise UpdateError("The download is far bigger than the buddy should be, so it was stopped.")
                h.update(chunk)
                f.write(chunk)
                if progress:
                    progress(got, info.get("size") or 0)
    except PermissionError:
        _remove(new_path)
        raise UpdateError("Windows won't let the buddy write to %s. Move Exile Build Buddy.exe to a "
                          "folder of yours (like Documents) and try again, or download it from the "
                          "Releases page." % os.path.dirname(exe_path))
    except UpdateError:
        _remove(new_path)
        raise
    except Exception as e:
        _remove(new_path)
        raise UpdateError("The download stopped (%s). Nothing was changed; try again."
                          % (getattr(e, "reason", None) or e))
    if h.hexdigest() != want:
        _remove(new_path)
        raise UpdateError("The download didn't match the release's checksum, so nothing was changed. "
                          "Try again.")
    return new_path


def swap(exe_path, new_path):
    """Put the new .exe where the old one is. The running one is renamed to .exe.old."""
    old_path = exe_path + ".old"
    _remove(old_path)
    try:
        os.replace(exe_path, old_path)
    except OSError:
        _remove(new_path)
        raise UpdateError("Windows didn't let the buddy rename itself, so nothing was changed. "
                          "Download the new version from the Releases page instead.")
    try:
        os.replace(new_path, exe_path)
    except OSError:
        os.replace(old_path, exe_path)          # put the old one back
        _remove(new_path)
        raise UpdateError("Couldn't put the new version in place, so the old one stays. "
                          "Download it from the Releases page instead.")


def relaunch(exe_path, popen=subprocess.Popen):
    """Start the new .exe as its own program (not inside this one's unpacked files)."""
    env = dict(os.environ)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    env.pop("_MEIPASS2", None)
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0    # DETACHED_PROCESS | NEW_PROCESS_GROUP
    popen([exe_path, "--updated"], env=env, close_fds=True, creationflags=flags,
          cwd=os.path.dirname(exe_path) or None)


def clean_up(exe_path):
    """Delete what an update left behind (the old .exe, a half download)."""
    for p in (exe_path + ".old", exe_path + ".new"):
        _remove(p)


def _remove(path):
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass
