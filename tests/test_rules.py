import paths as T  # noqa: E402  (where the program and fixtures are)
"""Vendor regexes and poe2filter.com rules made from a build, and the windows that show them."""
import sys, os, re, shutil, tempfile, datetime, importlib.util, importlib.machinery
sys.path.insert(0, T.FAKETK)
import tkinter as tk
SRC = T.SRC
work = tempfile.mkdtemp()
shutil.copytree(SRC, os.path.join(work, "pkg"), ignore=shutil.ignore_patterns("tests", ".git", ".github"))
path = os.path.join(work, "pkg", "python", "exile_buddy.pyw")
spec = importlib.util.spec_from_file_location("eb", path, loader=importlib.machinery.SourceFileLoader("eb", path))
eb = importlib.util.module_from_spec(spec); spec.loader.exec_module(eb)
C, P, R = eb.C, eb.P, eb.R
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))

def search(query, text):
    """PoE2's search: quoted parts must all match (a leading ! must not), any case, line by line."""
    parts = re.findall(r'"(!?)([^"]*)"', query)
    return all(bool(re.search(p, text, re.I | re.M)) != bool(neg) for neg, p in parts)

def item(cls, props, *mods, rarity="Rare"):
    return "\n".join(["Item Class: " + cls, "Rarity: " + rarity, "Grim Turn", "Test Base", "--------"] +
                     [p for p in props.split("\n") if p] + ["--------", "Requires: Level 55, 80 Dex, 40 Int",
                     "--------", "Sockets: S S", "--------", "Item Level: 70", "--------"] + list(mods))

# ---------------------------------------------------------------- patterns
for cls in R.ALL_CLASSES:
    p = "s: " + R.class_pattern(cls)
    picked = [c for c in R.ALL_CLASSES if re.search(p, "Item Class: " + c, re.I)]
    if picked != [cls] or any(re.search(p, o, re.I) for o in R.OTHER_LINES):
        check("class pattern for " + cls, picked, [cls])
check("every class has its own pattern", fails, 0)
check("swords and maces", [R.class_pattern(c) for c in ("One Hand Swords", "Two Hand Maces", "Staves", "Quarterstaves")],
      ["on.{7}s", "tw.{7}m", "stav", "qua"])
check("1.0 shields are three classes", R.game_classes(["Shields", "Bucklers"]), ["Tower Shields", "Targes", "Crest Shields", "Bucklers"])
PROPS = ["Physical Damage: 12-20", "Critical Hit Chance: 5.00%", "Attacks per Second: 1.45", "Spirit: 100",
         "Armour: 120 (augmented)", "Evasion Rating: 138", "Energy Shield: 30", "Requires: Level 55, 80 Dex, 40 Int, 30 Str",
         "Block chance: 25%", "Quality: +20% (augmented)", "Item Level: 70", "Sockets: S S", "Reload Time: 0.80"]
SAMPLES = {
    "life": ["+80 to maximum Life", "8% increased maximum Life"], "mana": ["+70 to maximum Mana"],
    "mana_regen": ["40% increased Mana Regeneration Rate"],
    "es": ["+40 to maximum Energy Shield", "60% increased Energy Shield", "30% increased maximum Energy Shield"],
    "evasion": ["+100 to Evasion Rating", "50% increased Evasion Rating", "40% increased Evasion and Energy Shield"],
    "armour": ["+100 to Armour", "50% increased Armour", "40% increased Armour and Evasion"],
    "res": ["+30% to Fire Resistance", "+10% to all Elemental Resistances", "+15% to Cold and Lightning Resistances",
            "+20% to Chaos Resistance"],
    "chaos_res": ["+20% to Chaos Resistance"],
    "str": ["+25 to Strength", "+15 to Strength and Dexterity", "+10 to all Attributes"],
    "dex": ["+25 to Dexterity", "+15 to Strength and Dexterity", "+10 to all Attributes"],
    "int": ["+25 to Intelligence", "+15 to Dexterity and Intelligence", "+10 to all Attributes"],
    "spirit": ["+35 to Spirit"], "move": ["25% increased Movement Speed"],
    "phys_attacks": ["Adds 9 to 15 Physical Damage to Attacks", "Adds 27 to 48 Physical Damage"],
    "cold_attacks": ["Adds 8 to 13 Cold Damage to Attacks"], "melee_lvl": ["+2 to Level of all Melee Skills"],
    "proj_lvl": ["+2 to Level of all Projectile Skills"], "spell_lvl": ["+2 to Level of all Spell Skills"],
    "chaos_spell_lvl": ["+3 to Level of all Chaos Spell Skills"], "cold_spell_lvl": ["+3 to Level of all Cold Spell Skills"],
    "attack_speed": ["10% increased Attack Speed"], "cast_speed": ["15% increased Cast Speed"],
    "crit": ["25% increased Critical Hit Chance", "+1.5% to Critical Hit Chance"], "crit_dmg": ["25% increased Critical Damage Bonus"],
    "phys_pct": ["100% increased Physical Damage", "12% increased Global Physical Damage"],
    "spell_dmg": ["60% increased Spell Damage"], "rarity": ["15% increased Rarity of Items found"],
    "pdps": ["100% increased Physical Damage", "Adds 27 to 48 Physical Damage"],
    "edps": ["Adds 31 to 52 Fire Damage", "Adds 8 to 13 Cold Damage to Attacks", "Adds 3 to 60 Lightning Damage"],
}
bad = []
for k, lines in SAMPLES.items():
    for ln in lines:
        if not re.search(R.FRAG[k], ln, re.I):
            bad.append("%s misses %r" % (k, ln))
    for pr in PROPS:
        if re.search(R.FRAG[k], pr, re.I):
            bad.append("%s matches the base line %r" % (k, pr))
check("stat patterns match their mods, never a base's own lines", bad, [])
check("armour pattern skips 'Break ...% increased Armour'", re.search(R.FRAG["armour"], "Break 60% increased Armour", re.I), None)
check("life pattern skips 'Life Regeneration'", re.search(R.FRAG["life"], "Regenerate 10 Life per second", re.I), None)
check("defence lines", [bool(re.search(R.DEFENCE_LINE[t], ln)) for t, ln in (("ar", "Armour: 120"), ("ev", "Evasion Rating: 138"),
      ("es", "Energy Shield: 30"))] + [bool(re.search(R.DEFENCE_LINE[t], p)) for t in R.DEFENCE_LINE for p in PROPS
      if not p.startswith(("Armour", "Evasion", "Energy"))], [True] * 3 + [False] * (3 * 10))
check("roll table loaded", (len(P.names()["rolls"]) > 30, "Boots" in P.names()["rolls"]["move"], "Rings" in P.names()["rolls"]["move"]),
      (True, True, False))
check("base names", (P.base_name("Metadata/Items/Weapons/TwoHandWeapons/Bows/FourBow4"), P.weapon_class("Golden Shield"),
                     P.weapon_class("Hardwood Targe of the Fox")), ("Recurve Bow", "Tower Shields", "Targes"))

# ---------------------------------------------------------------- regexes for real builds
data = C.load_data(os.path.join(SRC, "exile_buddy_data.txt"))
info = P.read_maxroll(T.planner_with_steps(open(T.fixture("maxroll_planner.json"), encoding="utf-8").read()))
mb = P.make_build(data, info, "Goratha's Poison (Maxroll)", [P.first_when(info, i) for i in range(len(info["sets"]))],
                  "https://maxroll.gg/poe2/planner/w675g80h")
check("Maxroll uniques keep their base", mb["uniques"][0], ("Splinterheart", "Recurve Bow", "weapon"))
allb = [mb] + [data.builds[k] for k in data.build_order]
for b in allb:
    rx = R.vendor_regexes(data, b)
    check("%s: 2-3 searches, each fits" % b["name"], (2 <= len(rx) <= 3, all(len(r["query"]) <= 250 for r in rx)), (True, True))
    check("%s: at most 8 stats each" % b["name"], all(len(r["stats"]) <= 8 for r in rx), True)
rx = {r["title"].split(":")[0]: r["query"] for r in R.vendor_regexes(data, mb)}
W, A, J = rx["Weapons"], rx["Armour"], rx["Jewellery"]
T = [
    ("bow with increased physical", W, item("Bows", "Physical Damage: 12-20", "45% increased Physical Damage"), True),
    ("bow with only accuracy", W, item("Bows", "Physical Damage: 12-20\nCritical Hit Chance: 5.00%", "+120 to Accuracy Rating"), False),
    ("quiver with added physical", W, item("Quivers", "", "Adds 3 to 5 Physical Damage to Attacks"), True),
    ("dagger (weapon set 2) with added cold", W, item("Daggers", "Physical Damage: 8-30", "Adds 8 to 13 Cold Damage"), True),
    ("two-hand sword with physical", W, item("Two Hand Swords", "Physical Damage: 60-90", "100% increased Physical Damage"), False),
    ("evasion boots, movement speed", A, item("Boots", "Evasion Rating: 138", "25% increased Movement Speed"), True),
    ("evasion/ES gloves, life", A, item("Gloves", "Evasion Rating: 60\nEnergy Shield: 20", "+60 to maximum Life"), True),
    ("ES helmet, life", A, item("Helmets", "Energy Shield: 40", "+60 to maximum Life"), True),
    ("armour boots, movement speed", A, item("Boots", "Armour: 120", "25% increased Movement Speed"), False),
    ("armour/evasion boots, movement speed", A, item("Boots", "Armour: 60\nEvasion Rating: 60", "25% increased Movement Speed"), False),
    ("evasion boots, only fire res", A, item("Boots", "Evasion Rating: 138", "+20% to Fire Resistance"), "res" in mb["weights"] and
     "elemental res" in [r for r in R.vendor_regexes(data, mb) if r["title"].startswith("Armour")][0]["stats"]),
    ("ring with life", J, item("Rings", "", "+60 to maximum Life"), True),
    ("ring with only intelligence", J, item("Rings", "", "+20 to Intelligence"), False),
    ("amulet with Spirit", J, item("Amulets", "", "+35 to Spirit"), True),
    ("bow in the jewellery search", J, item("Bows", "Physical Damage: 12-20", "+60 to maximum Life"), False),
]
for name, q, text, want in T:
    check("Acolyte search: " + name, search(q, text), want)
lich = {r["title"].split(":")[0]: r["query"] for r in R.vendor_regexes(data, data.builds["lich"])}
check("Lich: focus with energy shield", search(lich["Weapons"], item("Foci", "Energy Shield: 30", "+40 to maximum Energy Shield")), True)
check("Lich: wand with chaos spell levels", search(lich["Weapons"], item("Wands", "", "+3 to Level of all Chaos Spell Skills")), True)
check("Lich: sceptre's own Spirit line doesn't count", search(lich["Weapons"], item("Sceptres", "Spirit: 100", "+10 to Intelligence")), False)
check("Lich: ES body with Spirit", search(lich["Armour"], item("Body Armours", "Energy Shield: 120", "+40 to Spirit")), True)
check("Lich: evasion body with Spirit", search(lich["Armour"], item("Body Armours", "Evasion Rating: 300", "+40 to Spirit")), False)
maa = {r["title"].split(":")[0]: r["query"] for r in R.vendor_regexes(data, data.builds["maa"])}
check("MaA: one-hand and two-hand swords", (search(maa["Weapons"], item("One Hand Swords", "Physical Damage: 9-15", "Adds 3 to 6 Physical Damage")),
      search(maa["Weapons"], item("Two Hand Swords", "Physical Damage: 9-15", "+2 to Level of all Melee Skills")),
      search(maa["Weapons"], item("One Hand Maces", "Physical Damage: 9-15", "Adds 3 to 6 Physical Damage"))), (True, True, False))
check("MaA: armour weapon break isn't armour", search(maa["Weapons"], item("Two Hand Swords", "Physical Damage: 60-90", "Break 60% increased Armour")), False)

# ---------------------------------------------------------------- filter rules
KEYS = {"Rarity", "BaseType", "Class", "UnidentifiedItemTier", "AreaLevel", "ItemLevel", "GemLevel", "BaseArmour",
        "BaseEvasion", "BaseEnergyShield"}
ACTIONS = {"SetFontSize", "SetTextColor", "SetBorderColor", "SetBackgroundColor", "PlayAlertSound", "PlayEffect", "MinimapIcon"}
def lint(text):
    probs, blocks = [], 0
    known = P.names()["by_name"]
    for blk in re.split(r"\n(?=Show\n)", text):
        lines = [l for l in blk.split("\n") if l.startswith("\t")]
        if not blk.startswith("Show") and "Show" in blk.split("\n"):
            probs.append("text before Show")
        if not blk.startswith("Show"):
            continue
        blocks += 1
        for l in lines:
            word = l.strip().split()[0]
            if word not in KEYS | ACTIONS:
                probs.append("unknown " + word)
            if word == "Class":
                for c in re.findall(r'"([^"]+)"', l):
                    if c not in R.ALL_CLASSES:
                        probs.append("class " + c)
            if word == "BaseType":
                for c in re.findall(r'"([^"]+)"', l):
                    if c.lower() not in known and not c.startswith("Uncut"):
                        probs.append("base " + c)
        if not any(l.strip().startswith("MinimapIcon") for l in lines):
            probs.append("no style")
    if re.search(r"^Hide", text, re.M):
        probs.append("Hide rule")
    return probs, blocks
for b in allb:
    txt = R.filter_rules(data, b, datetime.date(2026, 12, 28))
    probs, n = lint(txt)
    check("%s rules: %d blocks, all valid" % (b["name"], n), probs, [])
t = R.filter_rules(data, mb, datetime.date(2026, 12, 28))
check("uniques by base type", 'BaseType == "Recurve Bow" "Gauze Wraps" "Ruby Charm" "Thawing Charm" "Diamond"' in t, True)
check("weapons section with crafting bases", ('Class == "Bows"' in t, "Endgame crafting bases" in t), (True, True))
check("off-hand and second weapon", 'Class == "Quivers" "Daggers"' in t, True)
check("armour types: one block set each", t.count('Rarity Rare\n\tClass == "Body Armours" "Helmets" "Gloves" "Boots"\n\tBaseArmour > 0'), 0)
check("evasion/ES combos written out", "BaseEvasion > 0\n\tBaseArmour 0\n\tBaseEnergyShield 0" in t or
      "BaseArmour 0\n\tBaseEvasion > 0\n\tBaseEnergyShield 0" in t, True)
check("header", (t.startswith("#=====") and "GORATHA'S POISON (MAXROLL) - build rules for poe2filter.com" in t,
                 "Made by Exile Build Buddy on 28 Dec 2026" in t), (True, True))
old = dict(mb, uniques=[(n, {"Splinterheart": "Bows", "Prism of Belief": "Jewel"}.get(n, base), w)
                        for n, base, w in mb["uniques"]])           # saved before base names were known
check("uniques saved before base names: by class", 'Class == "Bows" "Jewels"' in R.filter_rules(data, old), True)
check("an older Maxroll build: Check for updates fills in unique bases",
      P.changes(data, old, mb), ["Uniques: base types now known (Splinterheart, Prism of Belief)"])
check("shields in the item check", C.slot_for(C.parse_item(item("Tower Shields", "Armour: 100", "+40 to maximum Life")),
      dict(data.builds["maa"], offhands=[("Shields", 0)]), 3)[0], ["off"])

# ---------------------------------------------------------------- poe2filter.com Presets tab
want = {"shadow": ("Shadow", ["Daggers", "Traps"], ["Eva", "Eva/ES"]),
        "pathfinder": ("Ranger", ["Bows", "Quivers"], ["Eva", "Eva/ES"]),
        "acolyte": ("Monk", ["Bows", "Quivers", "Daggers"], ["Eva", "Eva/ES"]),
        "witchhunter": ("Mercenary", ["Crossbows"], ["Eva"]),
        "maa": ("Duelist", ["Two Hand Swords", "One Hand Swords"], ["Arm"]),
        "lich": ("Witch", ["Wands", "Foci", "Staves"], ["ES"]),
        "icenova": ("Sorceress", ["Staves", "Daggers"], [])}
for bid, (cls, weapons, armour) in want.items():
    pr = R.presets(data.builds[bid])
    check("presets for " + bid, (pr["class"], pr["weapons"], pr["armour"]), (cls, weapons, armour))
check("Maxroll Acolyte presets", R.preset_lines(mb), ["Select your class: Monk", "Leveling Weapons & Off Hands: Bows, Quivers, Daggers",
                                                        "Leveling Armour: ES, Eva, Eva/ES"])
check("act-limited weapons say so", R.presets(data.builds["maa"])["weapons_shown"], ["Two Hand Swords", "One Hand Swords (until Act 2)"])
check("no armour type: keep the class's pick", R.preset_lines(data.builds["icenova"])[-1],
      "Leveling Armour: keep the class's pick (this build takes any armour type)")
check("stage from your level", [R.presets(mb, lv)["stage"] for lv in (1, 54, 55, 70, 85, 92, 97)],
      ["Early Campaign", "Early Campaign", "Late Campaign", "Progressing Maps", "Early Endgame", "Late Endgame", "Very Late Endgame"])
claws = dict(mb, weapons=[("Claws", 0)], offhands=[], weapon2=[])
check("a weapon type the site doesn't list", (R.presets(claws)["weapons"], R.presets(claws)["missing"]), ([], ["Claws"]))
check("shields: the site's three", R.presets(dict(mb, offhands=[("Shields", 0)], weapons=[], weapon2=[]))["weapons"], R.SHIELDS)
check("rules file says what to pick", ("#   Select your class: Monk" in t, "#   Leveling Weapons & Off Hands: Bows, Quivers, Daggers" in t,
                                       "#   Leveling Armour: ES, Eva, Eva/ES" in t), (True, True, True))
check("rules file still lints", lint(t)[0], [])

# ---------------------------------------------------------------- windows
log = os.path.join(work, "Client.txt")
open(log, "w").write("start\n")
os.makedirs(eb.SAVE_DIR, exist_ok=True)
open(os.path.join(eb.SAVE_DIR, "settings.txt"), "w").write("client_path=%s\nbuild=icenova\n" % log)
root = tk.Tk()
app = eb.App(root)
def alive(cls):
    return [w for w in tk.ALL if isinstance(w, cls) and w.alive]
def texts():
    return [w.kw.get("text") or "" for w in alive(tk.Label)]
app.show_build_info()
check("Build info: Filter rules and Vendor regex", [t for t in texts() if t in ("Filter rules", "Vendor regex")],
      ["Filter rules", "Vendor regex"])
[w for w in alive(tk.Label) if w.kw.get("text") == "Vendor regex"][0].binds["<Button-1>"](None)
check("regex window: hand-made first, then the three", [r["title"].split(":")[0] for r in app.popup_regexes],
      ["Hand-made for this build", "Weapons", "Armour", "Jewellery"])
copies = [w for w in alive(tk.Canvas) if getattr(w, "text", None) == "Copy"]
check("a Copy button each", len(copies), 4)
copies[1].invoke()
check("copied the weapons search", tk.CLIPBOARD["text"], app.popup_regexes[1]["query"])
check("button says so", copies[1].text, "Copied")
check("own copy isn't read as an item", app.handle_text(tk.CLIPBOARD["text"]), False)
check("'Looks for' lines", sum(1 for t in texts() if t.startswith("Looks for: ")), 3)
app.close_popup()
app.copy_regex()          # the Item tab's Vendor regex button
check("Item tab button opens it too", app.popup is not None and len(app.popup_regexes), 4)
app.close_popup()
app.open_filter_rules()
check("Presets tab picks in the window", app.popup_presets,
      ["Select your class: Sorceress", "Leveling Weapons & Off Hands: Staves, Daggers",
       "Leveling Armour: keep the class's pick (this build takes any armour type)"])
check("included build: its hand-made file", (os.path.basename(app.popup_rules[0]), app.popup_rules[1]),
      ("IceNova_Chronomancer_poe2filter_rules_mythic.txt", False))
cp = [w for w in alive(tk.Canvas) if getattr(w, "text", None) == "Copy rules"][0]
cp.invoke()
check("copies the whole file", tk.CLIPBOARD["text"], open(app.popup_rules[0], encoding="utf-8").read())
app.close_popup()
# an added build
app.data.builds[mb["id"]] = dict(mb, imported=True)
app.data.build_order.append(mb["id"])
app.set_build(mb["id"])
app.state.char_level = 33
app.open_filter_rules()
pth, made = app.popup_rules
check("with your level: where you are", app.popup_presets[0], "Where you are: Early Campaign (you're level 33)")
check("added build: made and saved", (made, os.path.dirname(pth) == eb.MY_RULES_DIR, os.path.basename(pth)),
      (True, True, "Goratha_s_Poison_Maxroll_poe2filter_rules_mythic.txt"))
raw = open(pth, "rb").read()
check("saved with Windows line ends", raw.count(b"\r\n"), raw.count(b"\n"))
check("says it's made by the buddy", any(t.startswith("Made by the buddy") for t in texts()), True)
app.close_popup()
app.show_build_info()
check("added build: three links", [t for t in texts() if t in ("Filter rules", "Vendor regex", "\u21bb  Check for updates")],
      ["Filter rules", "Vendor regex", "\u21bb  Check for updates"])
app.close_popup()
app.copy_regex()
check("added build: only made ones", [r["title"].split(":")[0] for r in app.popup_regexes], ["Weapons", "Armour", "Jewellery"])
check("no errors", app.error_shown, False)
print("\nFAILURES:", fails)
