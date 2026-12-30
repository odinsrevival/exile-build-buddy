import paths as T  # noqa: E402  (where the program and fixtures are)
"""Path of Building import: codes, links, reading a PoE2 build, and the buddy build made from it.
The fixture follows PoB-PoE2's save code (Build.lua SaveDB, SkillsTab:Save, ItemsTab:Save, Item:BuildRaw)."""
import sys, os, base64, zlib, tempfile
sys.path.insert(0, T.PY)
import buddy_core as C
import pob_import as P

fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))

def raises(fn, *a):
    try:
        fn(*a)
    except P.ImportError_ as e:
        return str(e)
    return None

data = C.load_data(T.DATA)
XML = open(os.path.join(T.SAMPLES, "pob_made_up.xml"), encoding="utf-8").read()
# a code made the way PoB makes one: Deflate (zlib), base64, then + -> - and / -> _
CODE = base64.b64encode(zlib.compress(XML.encode("utf-8"))).decode().replace("+", "-").replace("/", "_")

# ---- codes and links
check("decode a PoB code", P.decode(CODE), XML)
check("code with line breaks and spaces", P.decode(CODE[:50] + "\n  " + CODE[50:] + "\n"), XML)
check("code without its = padding", P.decode(CODE.rstrip("=")), XML)
raw_deflate = zlib.compressobj(9, zlib.DEFLATED, -15)
RAW = base64.urlsafe_b64encode(raw_deflate.compress(XML.encode()) + raw_deflate.flush()).decode()
check("raw deflate code", P.decode(RAW), XML)
check("pasted XML is used as is", P.decode(XML), XML)
check("garbage is refused in plain words", raises(P.decode, "hello there!") is not None, True)
check("broken code is refused", raises(P.decode, "eNqrVkrLz1eyUkpKLFKqBQAc") is not None, True)
check("PoE1 build is refused", "Path of Exile 1" in (raises(P.read, "<PathOfBuilding><Build/></PathOfBuilding>") or ""), True)
check("not a build", raises(P.read, "<x>") is not None, True)
links = {
    "https://pobb.in/AbC-12_x": ("pobb.in", "https://pobb.in/pob/AbC-12_x", "pob"),
    "pobb.in/AbC12": ("pobb.in", "https://pobb.in/pob/AbC12", "pob"),
    "https://poe.ninja/poe2/pob/1a2b": ("poe.ninja", "https://poe.ninja/poe2/pob/raw/1a2b", "pob"),
    "https://maxroll.gg/poe2/pob/xy12ab": ("Maxroll", "https://maxroll.gg/poe2/api/pob/xy12ab", "pob"),
    "https://maxroll.gg/poe2/planner/w675g80h?variant=Ni9ameoi": ("Maxroll", "https://planners.maxroll.gg/profiles/poe2/w675g80h", "maxroll"),
    "maxroll.gg/poe2/planner/w675g80h": ("Maxroll", "https://planners.maxroll.gg/profiles/poe2/w675g80h", "maxroll"),
    "https://maxroll.gg/poe2/build-guides/poisonburst-arrow-acolyte-of-chayula-build-guide#skills-header":
        ("Maxroll", "https://maxroll.gg/poe2/build-guides/poisonburst-arrow-acolyte-of-chayula-build-guide", "guide"),
    "https://pob.codes/b/k9_x": ("pob.codes", "https://api.pob.codes/k9_x/raw", "pob"),
    "https://poe2db.tw/pob/abc": ("poe2db", "https://poe2db.tw/pob/abc/raw", "pob"),
    "https://pastebin.com/Qx12": ("Pastebin", "https://pastebin.com/raw/Qx12", "pob"),
}
check("share links", {k: P.find_link(k) for k in links}, links)
check("a code is not a link", P.find_link(CODE), None)

# ---- reading the build
info = P.read(P.decode(CODE))
check("class and ascendancy", (info["class"], info["ascendancy"], info["level"]), ("Sorceress", "Chronomancer", 92))
check("skill set titles (loadout ids removed)", [s["title"] for s in info["sets"]], ["Leveling", "Act 3", "Endgame"])
lev = info["sets"][0]["skills"]
check("leveling skills (disabled group left out)", [s["name"] for s in lev], ["Spark", "Shroud"])
check("supports found by their skill id", lev[0]["supports"], ["Controlled Destruction"])
check("group label becomes the tag", lev[1]["tag"], "dagger")
act3 = info["sets"][1]["skills"]
check("disabled support left out", act3[0]["supports"], ["Ice Bite I"])
check("gem id 'Gem/' (no s) still a skill", [s["name"] for s in act3], ["Ice Nova", "Snap"])
end = info["sets"][2]["skills"]
check("endgame skills: 'Supporting Fire' is a skill, not a support; removed and untouched item skills left out",
      [s["name"] for s in end], ["Ice Nova", "Supporting Fire", "Frost Bomb"])
check("same skill twice: one line, all supports", end[0]["supports"], ["Magnified Area I", "Concentrated Area", "Ice Bite I"])
check("main skill from the active set", info["main_skill"], "Ice Nova")
check("uniques worn, with slot and set", info["uniques"],
      [("Blueflame Bracers", "Goldcast Cuffs", "gloves (Endgame)"), ("Dream Fragments", "Sapphire Ring", "ring (Endgame)")])
check("armour type from the gear", info["armour"], ["es"])
check("weapon types (magic suffix ignored)", (info["weapons"], info["offhands"], info["weapon2"]), (["Wands", "Staves"], ["Foci"], []))
check("PoB ranges read as numbers", "+3 to Level of all Spell Skills" in info["mods"] and "+70 to maximum Energy Shield" in info["mods"], True)
check("PoB's own lines aren't mods", any(m.startswith(("Item Level", "Energy Shield:", "LevelReq")) for m in info["mods"]), False)
check("weapon classes", [P.weapon_class(b) for b in ("Chiming Staff", "Glass Shank", "Felled Greatclub", "Gemini Bow",
      "Splintered Tower Shield", "Crude Spear", "Ethereal Blade", "Something Odd")],
      ["Staves", "Daggers", "Two Hand Maces", "Bows", "Tower Shields", "Spears", "Daggers", ""])

# ---- when each set starts
cases = [("Leveling", 0, 3, "start"), ("Act 3", 1, 3, "act 3"), ("Endgame", 2, 3, "endgame"), ("Level 30", 1, 3, "level 30"),
         ("lvl 45-60", 1, 3, "level 45"), ("30+", 1, 3, "level 30"), ("Mapping", 1, 3, "endgame"), ("Bossing", 2, 3, "endgame"),
         ("A4 campaign", 1, 3, "act 4"), ("Interludes", 1, 3, "act 5"), ("Act 1", 1, 3, "start"), ("Early", 1, 3, ""),
         ("T15 maps", 1, 3, "endgame"), ("Final", 2, 3, "endgame"), ("Default", 0, 1, "start")]
check("guess when a set starts", [P.guess_when(t, i, n) for t, i, n, _ in cases], [w for *_x, w in cases])

# ---- the buddy's build
check("unclear start is refused", "Say when" in (raises(P.make_build, data, info, "X", ["start", "soon", "endgame"]) or ""), True)
b = P.make_build(data, info, "Frosty | Chrono", ["start", "act 3", "endgame"], "https://pobb.in/AbC12")
check("name ('|' can't break the file)", b["name"], "Frosty / Chrono")
check("id", b["id"], "pob_frosty_chrono")
check("classes pick it for a Sorceress", C.builds_for_class(type("D", (), {"builds": {b["id"]: b}, "build_order": [b["id"]]})(), "Sorceress"), [b["id"]])
check("stages in order with their starts", [(s["name"], s["cond"]) for s in b["stages"]],
      [("Leveling", ("start", 0)), ("Act 3", ("act", 3)), ("Endgame", ("endgame", 0))])
check("stage now at level 40 in act 3", b["stages"][C.current_stage(b, 40, 3, False)]["name"], "Act 3")
check("stage now in maps", b["stages"][C.current_stage(b, 80, 6, True)]["name"], "Endgame")
w = b["weights"]
check("weights from the build's items", all(k in w for k in ("spell_lvl", "spell_dmg", "cast_speed", "es", "life", "res", "move", "def_es")), True)
check("a caster gets no weapon DPS weight", "pdps" in w, False)
usual = P.guide_weights(data)
check("weights valued like the guides value them", (w["spell_lvl"], w["life"]), (usual["spell_lvl"], usual["life"]))
order = P.make_build(data, info, "Y", ["level 40", "act 3", "endgame"])
check("stages sorted by when they start", [s["name"] for s in order["stages"]], ["Act 3", "Leveling", "Endgame"])

# ---- saved to my_builds.txt and read back
tmp = tempfile.mkdtemp()
path = os.path.join(tmp, "buddy_saves", "my_builds.txt")
P.save(path, b)
text = open(path, encoding="utf-8").read()
check("file starts with a note", text.startswith("# Builds you added from Path of Building"), True)
check("Windows line ends", b"\r\n" in open(path, "rb").read(), True)
d2 = C.load_data(T.DATA)
added = P.load_into(d2, path)
check("loaded back", added, [b["id"]])
b2 = d2.builds[b["id"]]
same = lambda k: b2[k] == b[k]
check("round trip: name, classes, armour, uniques, weights, weapons",
      [same(k) for k in ("name", "classes", "armour", "uniques", "weights", "weapons", "offhands", "weapon2", "guide")], [True] * 9)
check("round trip: stages and skills", [(s["name"], s["cond"], s["skills"]) for s in b2["stages"]],
      [(s["name"], s["cond"], s["skills"]) for s in b["stages"]])
check("marked as imported", b2.get("imported"), True)
b3 = P.make_build(d2, info, "Frosty | Chrono", ["start", "act 3", "endgame"])
check("a second import gets its own id", b3["id"], "pob_frosty_chrono_2")
P.save(path, b3)
d3 = C.load_data(T.DATA)
check("two imported builds", P.load_into(d3, path), [b["id"], b3["id"]])
check("remove one", P.remove(path, b["id"]), True)
d4 = C.load_data(T.DATA)
check("the other stays", P.load_into(d4, path), [b3["id"]])
check("guides' builds untouched", d4.build_order[:7], data.build_order)
check("no file: nothing added", P.load_into(d4, os.path.join(tmp, "none.txt")), [])

# ---- the item checker with an imported build
it = C.parse_item("Item Class: Wands\nRarity: Rare\nDoom Twig\nWithered Wand\n--------\nItem Level: 40\n--------\n+2 to Level of all Spell Skills\n")
check("a wand fits the build", C.slot_for(it, b, 3)[:2], (["main"], ""))
nob = dict(b, weapons=[], offhands=[], weapon2=[])
bow = C.parse_item("Item Class: Bows\nRarity: Rare\nX\nCrude Bow\n--------\nItem Level: 4\n")
check("weapon types unknown: any weapon is compared", C.slot_for(bow, nob, 1)[:2], (["main"], ""))
check("...and it says so", "aren't known" in C.slot_for(bow, nob, 1)[2], True)
check("guides' builds still reject a wrong weapon", C.slot_for(bow, data.builds["icenova"], 1)[1].startswith("This build doesn't use"), True)
res = C.evaluate(C.parse_item("Item Class: Body Armours\nRarity: Rare\nA\nVile Robe\n--------\nEnergy Shield: 300\n--------\nItem Level: 80\n--------\n+80 to maximum Energy Shield\n+40% to Cold Resistance\n"),
                 d4, b3, 5, 80, {})
check("item check works with an imported build", res["verdict"] != "" or res["lines"] != [], True)

# ---- a real code from Path of Building 2 (an Ice Nova Chronomancer with one endgame set)
real = P.read(P.decode(open(T.fixture("pob_icenova_code.txt"), encoding="utf-8").read()))
check("real code: who it's for", (P.default_name(real), real["class"], real["level"]), ("Chronomancer Ice Nova (PoB)", "Sorceress", 95))
check("real code: its set", [(s["title"], len(s["skills"])) for s in real["sets"]], [("Endgame 1.0", 12)])
check("real code: weapon set 2 skills", [s["name"] for s in real["sets"][0]["skills"] if s["tag"] == "weapon set 2"],
      ["Freezing Mark", "Frost Bomb", "Orb of Storms"])
check("real code: uniques", real["uniques"], [("Blueflame Bracers", "Goldcast Cuffs", "gloves"), ("Wanderlust", "Wrapped Sandals", "boots")])
check("real code: weapons and armour", (real["weapons"], real["weapon2"], real["armour"]), (["Staves"], ["Daggers"], ["ar_es", "es"]))
print("\nFAILURES:", fails)
