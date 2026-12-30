import paths as T  # noqa: E402  (where the program and fixtures are)
"""Mod tiers from Ctrl+Alt+C copies, and checking an added build for updates."""
import sys, os, shutil, tempfile, json, importlib.util, importlib.machinery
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

# ============================================================ mod tiers
GLOVES = """Item Class: Gloves
Rarity: Rare
Doom Grip
Ornate Gauntlets
--------
Armour: 120 (augmented)
--------
Requires: Level 52, 69 Str
--------
Item Level: 81
--------
{ Implicit Modifier }
+12(10-15)% to Fire Resistance
--------
{ Prefix Modifier "Azure" (Tier: 7) \u2014 Mana }
+31(25-34) to maximum Mana
{ Desecrated Prefix Modifier "Frigid" (Tier: 6) - Damage, Elemental, Cold, Attack }
Adds 8(7-8) to 13(12-14) Cold damage to Attacks
{ Suffix Modifier "of the Falcon" (Tier: 1) \u2014 Attribute }
+30(28-30) to Dexterity
{ Fractured Suffix Modifier "of the Kiln" (Tier: 3) \u2014 Elemental, Fire, Resistance  \u2014 20% Increased }
+33(31-35)% to Fire Resistance
(Fire Resistance is reduced in later acts)
"""
PLAIN = """Item Class: Gloves
Rarity: Rare
Doom Grip
Ornate Gauntlets
--------
Armour: 120 (augmented)
--------
Requires: Level 52, 69 Str
--------
Item Level: 81
--------
+12% to Fire Resistance (implicit)
--------
+31 to maximum Mana
Adds 8 to 13 Cold damage to Attacks
+30 to Dexterity
+33% to Fire Resistance (fractured)
"""
h = C.parse_affix_head
check("header with an em dash", {k: h('{ Prefix Modifier "Azure" (Tier: 7) \u2014 Mana }')[k] for k in ("kind", "name", "tier", "tags")},
      {"kind": "prefix", "name": "Azure", "tier": 7, "tags": "Mana"})
check("header with a hyphen", h('{ Prefix Modifier "Bishop\'s" (Tier: 3) - Life, Defences }')["tags"], "Life, Defences")
check("desecrated and fractured", [(h(x)["kind"], h(x)["desecrated"], h(x)["fractured"]) for x in (
      '{ Desecrated Suffix Modifier "of Annihilating" (Tier: 1) \u2014 Caster, Critical \u2014 80% Increased }',
      '{ Fractured Prefix Modifier "Thorny" (Tier: 2) \u2014 Damage, Physical }')],
      [("suffix", True, False), ("prefix", False, True)])
check("other kinds", [h(x)["kind"] for x in ("{ Implicit Modifier \u2014 Charm }", "{ Unique Modifier \u2014 Attribute }",
      "{ Corruption Enhancement \u2014 Mana }", '{ Prefix Modifier "Veiled" }')], ["implicit", "unique", "enchant", "prefix"])
check("no tier given", h('{ Prefix Modifier "Veiled" }')["tier"], 0)
check("tags skip the 'Increased' part", h('{ Prefix Modifier "Mystic" (Tier: 1) \u2014 Damage, Caster \u2014 20% Increased }')["tags"],
      "Damage, Caster")
check("rolls", [C.roll_of(["+31(25-34) to maximum Mana"]), C.roll_of(["+30(28-30) to Dexterity"]),
                C.roll_of(["Adds 8(7-8) to 13(12-14) Cold damage"]), C.roll_of(["+15 to maximum life"]),
                C.roll_of(["+120(80-100) to all Attributes"]), C.roll_of(["-7(-10--5)% to Chaos Resistance"])],
      [6 / 9, 1.0, 0.75, None, 1.0, 0.6])
g = C.parse_item(GLOVES)
p = C.parse_item(PLAIN)
check("Ctrl+Alt+C copy is noticed", (g.advanced, p.advanced), (True, False))
check("mods read the same either way", g.mods, p.mods)
data = C.load_data(os.path.join(SRC, "exile_buddy_data.txt"))
check("same stats and score either way", C.stat_values(g, data), C.stat_values(p, data))
check("reminder text isn't a mod", any("reduced in later acts" in m for m in g.mods), False)
check("mod lines kept with their header", [a["lines"] for a in g.affixes[1:3]],
      [["+31(25-34) to maximum Mana"], ["Adds 8(7-8) to 13(12-14) Cold damage to Attacks"]])
lines = C.tier_lines(g)
check("head counts prefixes and suffixes", lines[0], ("head", "Mods  \u00b7  2/3 prefixes  \u00b7  2/3 suffixes"))
check("each mod: tier, P/S, text, roll", lines[1:5], [
    ("tier_low", "T7 P  +31 to maximum Mana  \u00b7  67%"),
    ("tier_low", "T6 P  Adds 8 to 13 Cold damage to Attacks (desecrated)  \u00b7  75%"),
    ("tier_top", "T1 S  +30 to Dexterity  \u00b7  max"),
    ("tier_mid", "T3 S  +33% to Fire Resistance (fractured)  \u00b7  50%")])
check("open slots", lines[5], ("good", "Room for 1 prefix and 1 suffix"))
check("what tiers mean", lines[-1][1].startswith("T1 is the best tier"), True)
check("implicit isn't counted", sum(1 for k, t in lines if t.startswith("T")) - 1, 4)
full = GLOVES.replace("(Fire Resistance is reduced in later acts)\n",
       '{ Prefix Modifier "Hale" (Tier: 2) \u2014 Life }\n+60(55-64) to maximum Life\n'
       '{ Suffix Modifier "of the Lynx" (Tier: 5) \u2014 Speed }\n6(5-7)% increased Attack Speed\n')
check("full item", C.tier_lines(C.parse_item(full))[-2], ("info", "Full: no open prefix or suffix"))
check("corrupted can't be changed", C.tier_lines(C.parse_item(GLOVES + "--------\nCorrupted\n"))[-2],
      ("warn", "Corrupted: its mods can't be changed"))
extra = GLOVES.replace("{ Implicit Modifier }\n+12(10-15)% to Fire Resistance",
                       "{ Implicit Modifier }\n+1 Prefix Modifier allowed")
check("+1 Prefix Modifier allowed", C.tier_lines(C.parse_item(extra))[0], ("head", "Mods  \u00b7  2/4 prefixes  \u00b7  2/3 suffixes"))
magic = """Item Class: Rings
Rarity: Magic
Azure Ring of the Falcon
--------
Item Level: 30
--------
{ Prefix Modifier "Azure" (Tier: 9) \u2014 Mana }
+30(25-34) to maximum Mana
"""
ml = C.tier_lines(C.parse_item(magic))
check("magic: one prefix, one suffix", (ml[0], ml[-2]), (("head", "Mods  \u00b7  1/1 prefix  \u00b7  0/1 suffix"), ("good", "Room for 1 suffix")))
jewel = magic.replace("Item Class: Rings", "Item Class: Jewels").replace("Rarity: Magic", "Rarity: Rare")
check("rare jewel: two and two", C.tier_lines(C.parse_item(jewel))[0][1], "Mods  \u00b7  1/2 prefixes  \u00b7  0/2 suffixes")
uniq = """Item Class: Amulets
Rarity: Unique
Astramentis
Stellar Amulet
--------
Item Level: 80
--------
{ Unique Modifier \u2014 Attribute }
+95(80-100) to all Attributes
(Attributes are Strength, Dexterity, and Intelligence)
{ Unique Modifier }
-4 Physical Damage taken from Attack Hits
"""
ul = C.tier_lines(C.parse_item(uniq))
check("unique: roll of each mod and the average", ul[:2],
      [("head", "Rolls  \u00b7  75% on average"), ("tier_mid", "+95 to all Attributes  \u00b7  75%")])
check("plain copy of a rare: tip", C.tier_lines(p), [("info", "Tip: copy it with Ctrl+Alt+C to see each mod's tier and the open slots")])
check("plain unique, normal and unidentified: nothing", [C.tier_lines(C.parse_item(x)) for x in (
      uniq.replace("{ Unique Modifier \u2014 Attribute }\n", "").replace("{ Unique Modifier }\n", ""),
      "Item Class: Gloves\nRarity: Normal\nOrnate Gauntlets\n--------\nArmour: 80\n",
      "Item Class: Gloves\nRarity: Rare\nOrnate Gauntlets\n--------\nUnidentified\n")], [[], [], []])
check("unscalable value dropped from the text", C.clean_line("60(40-60)% increased Effect of Suffixes \u2014 Unscalable Value"),
      "60% increased Effect of Suffixes")

# ---- in the window
os.makedirs(eb.SAVE_DIR, exist_ok=True)
log = os.path.join(work, "Client.txt")
open(log, "w").write("start\n2026/12/28 10:00:00 1 a [INFO Client 1] : IceOdin (Monk) is now level 60\n")
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=icenova\n" % log)
root = tk.Tk()
app = eb.App(root)
app.poll_log()
app.handle_text(GLOVES)
chunks = app.tip_text.chunks
check("item card shows the tiers", [(t.rstrip("\n"), tags[0]) for t, tags in chunks if t.startswith("T7 P")],
      [("T7 P  +31 to maximum Mana  \u00b7  67%", "tier_low")])
check("...after the verdict lines", any(t.startswith("Mods  \u00b7") for t, _ in chunks), True)
check("tier colours are set up", all(k in eb.KIND for k in ("tier_top", "tier_mid", "tier_low")), True)
app.handle_text(PLAIN)
check("armour gloves aren't for this build: no tip", (app.tip_verdict.text, any(t.startswith("Tip:") for t, _ in app.tip_text.chunks)),
      ("NOT FOR THIS BUILD", False))
app.handle_text("Item Class: Rings\nRarity: Rare\nStorm Loop\nRuby Ring\n--------\nItem Level: 70\n--------\n"
                "+40 to maximum Life\n+20% to Cold Resistance\n")
check("plain copy of a ring: tip at the end", app.tip_text.chunks[-1][0].startswith("Tip: copy it with Ctrl+Alt+C"), True)

# ============================================================ updates for added builds
J = T.planner_with_steps(open(T.fixture("maxroll_planner.json"), encoding="utf-8").read())
def edited(fn):
    d = json.loads(J); inner = json.loads(d["data"]); fn(inner); d["data"] = json.dumps(inner); return json.dumps(d)
def change(inner):
    inner["profiles"][1]["skills"]["steps"][1]["name"] = "Level 88"
    camp = inner["profiles"][0]["skills"]["steps"][0]["skills"]
    camp[1]["gems"].pop()                                  # Toxic Growth loses Long Fuse
    camp.append({"gems": [{"id": "Metadata/Items/Gems/SkillGemArchonOfChayula"}]})
    inner["items"]["11"]["name"] = "Hand of Wisdom and Action"   # another unique
    inner["profiles"][0]["equipment"]["variants"][0]["priority"]["Boots"]["optional"].append({"id": "base_cold_damage_resistance_%"})
info = P.read_maxroll(J)
LINK = "https://maxroll.gg/poe2/planner/w675g80h?variant=Ni9ameoi"
whens = [P.first_when(info, i) for i in range(len(info["sets"]))]
whens[1] = "act 6"                       # you changed when Mapping: Early maps starts
b = P.make_build(data, info, "Goratha's Poison", whens, LINK)
check("same planner: no changes", P.changes(data, b, P.update_build(data, b, info, P.update_whens(b, info))), [])
info2 = P.read_maxroll(edited(change))
w2 = P.update_whens(b, info2)
check("your start points kept; a new part gets a guess", w2, ["start", "act 6", "level 85"])
nb = P.update_build(data, b, info2, w2, LINK)
check("same id and name", (nb["id"], nb["name"]), (b["id"], "Goratha's Poison"))
check("note says it was updated", nb["skills_note"].startswith("Updated from Maxroll's planner on"), True)
diff = P.changes(data, b, nb)
for d in diff:
    print("     |", d)
check("new and gone parts", ("New part: Mapping: Level 88 (1 skill)" in diff, "Gone: Mapping: Level 85" in diff), (True, True))
check("skills and supports", "Campaign: +Archon of Chayula; Toxic Growth supports: \u2212Long Fuse I" in diff, True)
check("uniques", any(d.startswith("Uniques: +Hand of Wisdom and Action") and "\u2212Plaguefinger" in d for d in diff), True)
def one_rotation_less(inner):
    notes = inner["profiles"][0]["widgetNotes"]["skills"]["root"]["children"]
    notes.remove([c for c in notes if c.get("type") == "rotation-container"][-1])
rot = edited(one_rotation_less)
check("a rotation change", P.changes(data, b, P.update_build(data, b, P.read_maxroll(rot), whens)), ["Campaign: rotation changed"])
gear = edited(lambda inner: inner["items"].__setitem__("84", dict(inner["items"]["84"], base="Metadata/Items/Weapons/TwoHandWeapons/Crossbows/FourCrossbow3")))
check("weapon types", P.changes(data, b, P.update_build(data, b, P.read_maxroll(gear), whens)), ["Weapons: Bows, Crossbows"])
# the file: the build is rewritten where it was, the others are kept
mine = os.path.join(work, "my_builds.txt")
other = dict(P.make_build(data, P.read_maxroll(J), "Other", whens), id="pob_other")
for x in (b, other):
    P.save(mine, x)
P.replace(mine, nb)
d2 = C.load_data(os.path.join(SRC, "exile_buddy_data.txt"))
P.load_into(d2, mine)
check("file keeps its order", [k for k in d2.build_order if k.startswith("pob_")], [b["id"], "pob_other"])
check("the updated build reads back", [s["name"] for s in d2.builds[b["id"]]["stages"]],
      [s["name"] for s in nb["stages"]])
check("the other build untouched", d2.builds["pob_other"]["name"], "Other")
check("file keeps Windows line ends", open(mine, "rb").read().count(b"\n") == open(mine, "rb").read().count(b"\r\n"), True)

# ---- in the window
pages = {"json": J}
fetched = []
P.fetch = lambda url, timeout=20: fetched.append(url) or pages["json"]
class SyncThread:
    def __init__(self, target, daemon=None): self.target = target
    def start(self): self.target()
eb.threading.Thread = SyncThread
def run_timers():
    for fn in list(root.timers):
        root.timers.remove(fn); fn()
app.data.builds[b["id"]] = dict(b, imported=True)
app.data.build_order.append(b["id"])
P.save(eb.MY_BUILDS, b)
app.set_build(b["id"])
def alive(cls):
    return [w for w in tk.ALL if isinstance(w, cls) and w.alive]
app.open_build_list()
ups = [w for w in alive(tk.Label) if w.kw.get("text") == "update"]
check("build list: 'update' beside an added build", len(ups), 1)
app.close_popup()
app.show_build_info()
links = [w for w in alive(tk.Label) if "Check for updates" in (w.kw.get("text") or "")]
check("Build info: Check for updates", len(links), 1)
links[0].binds["<Button-1>"](None)
win = app.pob_win
ui = win.pob
run_timers()
check("window title", win.kw.get("title"), "Exile Build Buddy - Check for updates: Goratha's Poison")
check("reads the build's own link straight away", fetched, ["https://planners.maxroll.gg/profiles/poe2/w675g80h"])
check("nothing changed: says so", (ui["changes"], ui["status"].kw["text"]),
      ([], "Up to date: nothing has changed since you added it."))
ups_close = [w for w in alive(tk.Canvas) if getattr(w, "text", None) == "Close"]
pages["json"] = edited(change)
app.open_pob_import(update=b["id"])
ui = app.pob_win.pob
run_timers()
check("changes listed", ui["changes"], diff)
check("start points in the form", [v.get() for v in ui["whens"]], ["start", "act 6", "level 85"])
check("new part marked", any(w.kw.get("text") == "1 skill  \u00b7  new" for w in alive(tk.Label)), True)
check("nothing changed yet", [s["name"] for s in app.build()["stages"]][-1], "Mapping: Level 85")
ui["update"]()
nowb = app.build()
check("updated in place: same build picked", (app.settings["build"], nowb["name"]), (b["id"], "Goratha's Poison"))
check("its new parts", [s["name"] for s in nowb["stages"]], ["Campaign", "Mapping: Early maps", "Mapping: Level 88"])
check("Skills tab follows", "Archon of Chayula" in [r["skill"] for r in app.skills_page.rows] or app.view_stage is None, True)
check("banner says what happened", app.banner_text.startswith("Updated Goratha's Poison: %d changes." % len(diff)), True)
check("window closed", app.pob_win, None)
d3 = C.load_data(os.path.join(SRC, "exile_buddy_data.txt"))
P.load_into(d3, eb.MY_BUILDS)
check("saved to my_builds.txt", [s["name"] for s in d3.builds[b["id"]]["stages"]][-1], "Mapping: Level 88")
# a build from a pasted code has no link: paste a new code instead
codeb = dict(P.make_build(data, info, "From a code", whens), imported=True)
app.data.builds[codeb["id"]] = codeb
app.data.build_order.append(codeb["id"])
fetched.clear()
app.open_pob_import(update=codeb["id"])
ui = app.pob_win.pob
check("no link: asks for a new code, reads nothing", (ui["box"].get("1.0", "end").strip(), fetched), ("", []))
check("...and says why", any("no link to check" in " ".join(" ".join(w.texts()).split()) for w in alive(tk.Canvas)), True)
app.pob_win.kw["protocol_WM_DELETE_WINDOW"]()
check("adding still works the old way", app.open_pob_import().kw.get("title"),
      "Exile Build Buddy - Add a build")
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
