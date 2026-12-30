import paths as T  # noqa: E402  (where the program and fixtures are)
"""Adding a build from Build Planner files: Mobalytics' Download Build File (a zip of .build files,
one per variant) or .build files picked one by one. Fixture: the Ice Nova Sorceress export."""
import sys, os, io, json, shutil, tempfile, zipfile, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
SRC = T.SRC
ZIP = T.fixture("mobalytics_icenova.zip")
FOLDER = T.fixture("mobalytics_icenova")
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
def raises(n, fn, words):
    try:
        fn()
    except P.ImportError_ as e:
        check(n, words in str(e), True)
        if words not in str(e):
            print("     message:", e)
        return
    check(n, "no error", words)

data = C.load_data(os.path.join(SRC, "exile_buddy_data.txt"))
LINK = "https://mobalytics.gg/poe-2/profile/deadly-dagger-ucmy5t/builds/1d3da51f-9779-4074-a640-2d001975139a"

# ============================================================ reading the zip
files = P.build_files_from([ZIP])
check("zip: nine variants", len(files), 9)
info = P.read_build_files(files)
check("class and ascendancy", (info["class"], info["ascendancy"]), ("Sorceress", "Chronomancer"))
check("build title (names are cut at 40 characters)", info["title"], "[1.0.0] Ice Nova Sorceres League")
check("site and link", (info["tag"], info["link"], info["source"]), ("Mobalytics", LINK, "Mobalytics' build file"))
check("default name", P.default_name(info), "[1.0.0] Ice Nova Sorceres League (Mobalytics)")
check("variants in order (by how far the passive tree is)", [s["title"] for s in info["sets"]],
      ["Level 1 - 5", "Level 6", "Act 1", "Act 2", "Act 3", "Act 4", "General Guide", "Interludes", "Early Endgame"])
check("when each starts", [P.first_when(info, i) for i in range(len(info["sets"]))],
      ["start", "level 6", "level 14", "act 2", "act 3", "act 4", "skip", "act 5", "endgame"])
act2 = info["sets"][3]["skills"]
check("skills with supports", [(e["name"], e["supports"]) for e in act2][:3],
      [("Ember Fusillade", ["Multishot I", "Concentrated Area"]), ("Ice Nova", ["Ice Bite I", "Freeze", "Rising Tempest"]),
       ("Frost Bomb", ["Overabundance I", "Spell Cascade"])])
check("a skill's level from the file", [(e["name"], e["level"]) for e in act2 if e["level"] >= 20],
      [("Freezing Mark", 22), ("Elemental Weakness", 22)])
check("gem ids with 'Gem/' still named", "Potent Exposure" in info["sets"][-1]["skills"][2]["supports"], True)
check("item-granted skill named", info["sets"][-1]["skills"][1]["name"], "Frostflame")
check("uniques with their base types", info["uniques"],
      [("Corpsewade", "Iron Greaves", "boots (Act 1)"), ("Blueflame Bracers", "Goldcast Cuffs", "gloves (Early Endgame)"),
       ("Dream Fragments", "Sapphire Ring", "ring (Early Endgame)"), ("Beira's Anguish", "Dousing Charm", "charm (Early Endgame)")])
check("weapons: staff, dagger on weapon set 2", (info["weapons"], info["offhands"], info["weapon2"]),
      (["Staves"], [], ["Daggers"]))
check("armour from the endgame gear (Runeforged base, unique gloves)", info["armour"], ["ar_es", "es"])
check("main skill from the build's name", info["main_skill"], "Ice Nova")
check("mods from the endgame gear, numbers stripped", info["mods"][:2],
      ["38% increased Cast Speed", "Gain 55% of Damage as Extra Lightning Damage"])
check("weapon set 2 mods left out", any("Gain 4 Life per enemy killed" in m for m in info["mods"]), False)

# ============================================================ the buddy's build
whens = [P.first_when(info, i) for i in range(len(info["sets"]))]
b = P.make_build(data, info, P.default_name(info), whens, info["link"])
check("stages (General Guide skipped)", [(s["name"], P.stage_when(s["cond"])) for s in b["stages"]],
      [("Level 1 - 5", "start"), ("Level 6", "level 6"), ("Act 1", "level 14"), ("Act 2", "act 2"), ("Act 3", "act 3"),
       ("Act 4", "act 4"), ("Interludes", "act 5"), ("Early Endgame", "endgame")])
tags = {(s["name"], k["name"]): k["tag"] for s in b["stages"] for k in s["skills"] if k["tag"]}
check("skills joining mid-stage show their level", tags,
      {("Act 2", "Freezing Mark"): "from level 22", ("Act 2", "Elemental Weakness"): "from level 22"})
check("a level-up reminder for them", b["reminders"],
      [(22, "Freezing Mark and Elemental Weakness can go in now (the guide's Act 2 setup). See the Skills tab.")])
check("class picks it", b["classes"], ["sorceress", "chronomancer"])
check("guide link kept", b["guide"], LINK)
check("skills note says where it came from", b["skills_note"].startswith("Imported from Mobalytics' build file on "), True)
check("spell build: no attack weights", [k for k in ("pdps", "edps", "cdps") if b["weights"].get(k)], [])
check("values cast speed and energy shield", all(b["weights"].get(k) for k in ("cast_speed", "es", "es_pct")), True)
text = P.build_text(b)
check("reminders saved", "reminder = 22 | Freezing Mark and Elemental Weakness" in text, True)
back = C.parse_data(text).builds[b["id"]]
check("reads back the same", (back["reminders"], [s["name"] for s in back["stages"]],
                              [k["tag"] for k in back["stages"][3]["skills"]][-2:]),
      (b["reminders"], [s["name"] for s in b["stages"]], ["from level 22", "from level 22"]))
check("due at level 22", C.due_reminders(back, 21, 22),
      ["Level 22: Freezing Mark and Elemental Weakness can go in now (the guide's Act 2 setup). See the Skills tab."])
check("stage at level 15 in Act 1", back["stages"][C.current_stage(back, 15, 1, False)]["name"], "Act 1")
check("stage at level 10 in Act 1", back["stages"][C.current_stage(back, 10, 1, False)]["name"], "Level 6")
check("stage in the endgame", back["stages"][C.current_stage(back, 70, 6, True)]["name"], "Early Endgame")
w2 = list(whens); w2[6] = "level 40"
b2 = P.make_build(data, info, "x", w2)
check("General Guide kept if you give it a start", "General Guide" in [s["name"] for s in b2["stages"]], True)
b3 = P.make_build(data, info, "x", ["skip"] * len(whens))
check("all skipped: no stages, still a build", (b3["stages"], b3["classes"]), ([], ["sorceress", "chronomancer"]))
raises("a start it can't read mentions skip", lambda: P.make_build(data, info, "x", ["soon"] * len(whens)), "or skip")

# ============================================================ picking .build files one by one
picked = [os.path.join(FOLDER, f) for f in ("Act 3 - [1.0.0] Ice Nova Sorceres League.build",
                                            "Early Endgame - [1.0.0] Ice Nova Sorcere.build")]
i2 = P.read_build_files(P.build_files_from(picked))
check("two files: title and variants", (i2["title"], [s["title"] for s in i2["sets"]]),
      ("[1.0.0] Ice Nova Sorceres League", ["Act 3", "Early Endgame"]))
check("two files: whens", [P.first_when(i2, i) for i in range(2)], ["act 3", "endgame"])
one = P.read_build_files(P.build_files_from([os.path.join(FOLDER, "Level 1 - 5 - [1.0.0] Ice Nova Sorceres.build")]))
check("one file: 'Level 1 - 5' kept whole", (one["sets"][0]["title"], one["title"], P.first_when(one, 0)),
      ("Level 1 - 5", "[1.0.0] Ice Nova Sorceres", "start"))
check("names of the game's own planner files", P._variant_names(["Leveling", "Endgame"]), (["Leveling", "Endgame"], ""))
own = [("a.build", json.dumps({"name": "Leveling", "ascendancy": "Monk", "skills": [
    {"id": "Metadata/Items/Gems/SkillGemFallingThunder"}]}).encode()),
       ("b.build", json.dumps({"name": "Mapping", "ascendancy": "Monk2", "passives": [{"id": 1}] * 90, "skills": [
           {"id": "Metadata/Items/Gems/SkillGemFallingThunder",
            "support_skills": [{"id": "Metadata/Items/Gems/SupportGemConcentratedEffect"}]}]}).encode())]
i3 = P.read_build_files(own)
check("own files: class from the ascended one", (i3["class"], i3["ascendancy"]), ("Monk", "Invoker"))
check("own files: name made from class and skill", (i3["title"], P.default_name(i3)),
      ("", "Invoker Falling Thunder (build file)"))
check("own files: whens", [P.first_when(i3, i) for i in range(2)], ["start", "endgame"])

# ============================================================ files it won't read
tmp = tempfile.mkdtemp()
def write(name, raw):
    p = os.path.join(tmp, name)
    open(p, "wb").write(raw if isinstance(raw, bytes) else raw.encode())
    return p
raises("not JSON", lambda: P.read_build_files(P.build_files_from([write("x.build", "hello")])), "isn't a build file")
raises("JSON but not a build", lambda: P.read_build_files(P.build_files_from([write("y.build", '{"a": 1}')])),
       "isn't a Build Planner file")
zb = io.BytesIO()
with zipfile.ZipFile(zb, "w") as z:
    z.writestr("readme.txt", "nothing here")
raises("zip with no .build files", lambda: P.build_files_from([write("empty.zip", zb.getvalue())]), "no .build files")
raises("not really a zip", lambda: P.build_files_from([write("bad.zip", b"PK\x03\x04garbage")]), "didn't open as a zip")
other = json.loads(open(picked[0], encoding="utf-8-sig").read())
other["link"] = "https://mobalytics.gg/poe-2/builds/someone-else"
raises("files from two builds", lambda: P.read_build_files(
    P.build_files_from(picked + [write("other.build", json.dumps(other))])), "2 different builds")
zb = io.BytesIO()
with zipfile.ZipFile(zb, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("huge.build", "{" + " " * (P.BUILD_FILE_MAX + 10) + "}")
    z.writestr("ok.build", open(picked[0], "rb").read())
check("an oversized file in a zip is left out", [n for n, _r in P.build_files_from([write("big.zip", zb.getvalue())])],
      ["ok.build"])
raises("nothing picked", lambda: P.read_build_files([]), "Pick a .build file")

# ============================================================ helpers
check("Mobalytics link: hint", "Download Build File" in P.mobalytics_hint(LINK) and "Copy Code" in P.mobalytics_hint(LINK), True)
check("other links: no hint", P.mobalytics_hint("https://maxroll.gg/poe2/planner/abc123"), "")
check("Mobalytics isn't a link it downloads", P.find_link(LINK), None)
home = tempfile.mkdtemp()
check("BuildPlanner folder: none", P.build_file_folder(home), "")
bp = os.path.join(home, "OneDrive", "Documents", "My Games", "Path of Exile 2", "BuildPlanner")
os.makedirs(bp)
check("BuildPlanner folder in OneDrive", P.build_file_folder(home), bp)
bp2 = os.path.join(home, "Documents", "My Games", "Path of Exile 2", "BuildPlanner")
os.makedirs(bp2)
check("...Documents first", P.build_file_folder(home), bp2)

# ============================================================ in the window
os.makedirs(eb.SAVE_DIR, exist_ok=True)
log = os.path.join(work, "Client.txt")
open(log, "w").write("start\n2026/12/28 10:00:00 1 a [INFO Client 1] : FrostyMo (Sorceress) is now level 20\n")
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=icenova\n" % log)
root = tk.Tk()
app = eb.App(root)
app.poll_log()
def alive(cls):
    return [w for w in tk.ALL if isinstance(w, cls) and w.alive]
fetched = []
P.fetch = lambda url, timeout=20: fetched.append(url) or ""
win = app.open_pob_import()
ui = win.pob
check("window title", win.kw.get("title"), "Exile Build Buddy - Add a build")
check("intro mentions build files", any('"From a file"' in w.texts() for w in alive(tk.Canvas)), True)
check("From a file button", any(getattr(w, "text", None) == "From a file" for w in alive(tk.Canvas)), True)
ui["box"].insert("1.0", LINK)
ui["read"]()
check("Mobalytics link: says what to do, downloads nothing",
      ("Download Build File" in ui["status"].kw["text"], fetched), (True, []))
asked = []
app.pick_build_files = lambda w: asked.append(w) or []
ui["from_files"]()
check("cancelled picking: nothing happens", (asked == [win], ui.get("name")), (True, None))
app.pick_build_files = lambda w: [ZIP]
ui["from_files"]()
check("zip read: form", (ui["name"].get(), [v.get() for v in ui["whens"]]),
      ("[1.0.0] Ice Nova Sorceres League (Mobalytics)",
       ["start", "level 6", "level 14", "act 2", "act 3", "act 4", "skip", "act 5", "endgame"]))
check("what was found", any("Sorceress / Chronomancer  \u00b7  9 variants  \u00b7  4 uniques  \u00b7  armour: "
                            "Armour / Energy Shield or Energy Shield" == w.kw.get("text") for w in alive(tk.Label)), True)
check("heading", any(w.kw.get("text") == "WHEN EACH VARIANT STARTS" for w in alive(tk.Label)), True)
check("skip explained", any("or skip to leave one out" in (w.kw.get("text") or "") for w in alive(tk.Label)), True)
ui["name"].set("Ice Nova (Mobalytics)")
ui["add"]()
bid = "pob_ice_nova_mobalytics"
check("added and chosen", (app.settings["build"], app.build()["name"]), (bid, "Ice Nova (Mobalytics)"))
check("banner", app.now.named.get("banner", "").startswith("Added Ice Nova (Mobalytics). Skills come from its variants"), True)
check("link kept as its guide", app.build()["guide"], LINK)
saved = open(eb.MY_BUILDS, encoding="utf-8").read()
check("saved with its reminder", ("[build %s]" % bid in saved, "reminder = 22 |" in saved), (True, True))
d2 = C.load_data(os.path.join(SRC, "exile_buddy_data.txt"))
P.load_into(d2, eb.MY_BUILDS)
check("reloads: stages and reminder", ([s["name"] for s in d2.builds[bid]["stages"]][2:4], len(d2.builds[bid]["reminders"])),
      (["Act 1", "Act 2"], 1))
check("at level 20 in Act 1 it's the Act 1 stage", app.build()["stages"][C.current_stage(app.build(), 20, 1, False)]["name"],
      "Act 1")

# ---- checking it for updates: the same file again, then an edited one
win = app.open_pob_import(update=bid)
ui = win.pob
check("update window: nothing read yet, box empty", (fetched, ui["box"].get("1.0", "end").strip()), ([], ""))
check("...says to download the file again", any("Download Build File again" in " ".join(" ".join(w.texts()).split())
                                                 for w in alive(tk.Canvas)), True)
check("...and offers the guide", any(w.kw.get("text") == "Open the guide" for w in alive(tk.Label)), True)
ui["from_files"]()
check("same file: up to date", (ui["changes"], ui["status"].kw["text"]),
      ([], "Up to date: nothing has changed since you added it."))
newzip = os.path.join(tmp, "newer.zip")
with zipfile.ZipFile(ZIP) as zin, zipfile.ZipFile(newzip, "w") as zout:
    for item in zin.infolist():
        raw = zin.read(item)
        if item.filename.startswith("Act 2 "):
            d = json.loads(raw.decode("utf-8-sig"))
            d["skills"] = [s for s in d["skills"] if not s["id"].endswith("ElementalWeakness")]
            raw = json.dumps(d).encode()
        zout.writestr(item, raw)
app.pick_build_files = lambda w: [newzip]
ui["from_files"]()
check("edited file: changes listed", ui["changes"],
      ["Act 2: \u2212Elemental Weakness", "Level-up reminders: 1 now"])
check("your start points kept", [v.get() for v in ui["whens"]],
      ["start", "level 6", "level 14", "act 2", "act 3", "act 4", "skip", "act 5", "endgame"])
ui["update"]()
nb = app.build()
check("updated in place", (app.settings["build"], nb["name"], nb["reminders"][0][1].startswith("Freezing Mark can go in")),
      (bid, "Ice Nova (Mobalytics)", True))
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
