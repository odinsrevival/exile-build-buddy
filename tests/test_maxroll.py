import paths as T  # noqa: E402  (where the program and fixtures are)
"""Maxroll links: planner data (planners.maxroll.gg) and guide pages, read into a buddy build.
The fixture follows the planner data read from a real Maxroll guide (Goratha's Poisonburst Arrow)."""
import sys, os, tempfile
sys.path.insert(0, T.PY)
import buddy_core as C
import pob_import as P

fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))
def problem(fn, *a):
    try:
        fn(*a)
    except P.ImportError_ as e:
        return str(e)

data = C.load_data(T.DATA)
JSON = T.planner_with_steps(open(T.fixture("maxroll_planner.json"), encoding="utf-8").read())

# ---- names from the table
check("gem names from the table", [P.gem_name("Metadata/Items/Gems/SupportGemConcentratedEffect"),
      P.gem_name("Metadata/Items/Gem/SkillGemToxicGrowth"), P.gem_name("Metadata/Items/Gems/SupportGemComorbidity")],
      [("Concentrated Area", True), ("Toxic Growth", False), ("Escalating Poison", True)])
check("a gem newer than the table gets a readable name", P.gem_name("Metadata/Items/Gem/SkillGemBrandNewThingTwo"),
      ("Brand New Thing II", False))
check("item classes from base ids", [P.item_class(b) for b in (
      "Metadata/Items/Weapons/TwoHandWeapons/Bows/FourBow4", "Metadata/Items/Quivers/FourQuiver7",
      "Metadata/Items/Weapons/TwoHandWeapons/Staves/FourQuarterstaff3", "Metadata/Items/Weapons/TwoHandWeapons/Staves/FourStaff2",
      "Metadata/Items/Armours/Shields/FourShieldDex4", "Metadata/Items/Armours/Shields/FourShieldStr4", "Metadata/Items/Jewels/JewelDex")],
      ["Bows", "Quivers", "Quarterstaves", "Staves", "Bucklers", "Tower Shields", ""])
check("armour type from base ids", [P.defence_of(b) for b in ("FourBodyDex10Endgame", "FourHelmetInt6", "FourGlovesDexInt4",
      "FourBootsStrDex1", "FourBodyDemigod")], ["ev", "es", "ev_es", "ar_ev", ""])

# ---- reading the planner
info = P.read_maxroll(JSON)
check("name, class, ascendancy, level", (info["title"], info["class"], info["ascendancy"], info["level"]),
      ("Goratha's Poisonburst Arrow Acolyte of Chayula", "Monk", "Acolyte of Chayula", 79))
check("one stage per variant and step", [(s["title"], s["when"]) for s in info["sets"]],
      [("Campaign", ""), ("Mapping: Early maps", ""), ("Mapping: Level 85", "level 85")])
camp = info["sets"][0]["skills"]
check("skills in the planner's order", [s["name"] for s in camp],
      ["Into the Breach", "Toxic Growth", "Poisonburst Arrow", "Blasphemy", "Despair", "Shroud", "Brand New Thing II"])
check("supports with their game names", camp[1]["supports"], ["Concentrated Area", "Escalating Poison", "Deadly Poison II", "Long Fuse I"])
check("two skills in one group: supports go with the first", (camp[3]["supports"], camp[4]["supports"]), ([], []))
check("rotations from the planner", info["sets"][0]["rotation"], [
    "Clear: Poisonburst Arrow x5 (Poisonburst until 100% plaguebearer) > Plague Bearer (Use active at 100%)",
    "Single target: Gas Arrow > Toxic Growth > Plague Bearer"])
check("uniques worn, and in jewel sockets", sorted(u[0] for u in info["uniques"]),
      ["Nascent Hope", "Ngamahu's Chosen", "Plaguefinger", "Prism of Belief", "Splinterheart"])
check("unique's slot and base", [u for u in info["uniques"] if u[0] == "Splinterheart"], [("Splinterheart", "Recurve Bow", "weapon")])
check("weapon types", (info["weapons"], info["offhands"], info["weapon2"]), (["Bows"], ["Quivers"], ["Daggers"]))
check("armour type from the last variant's gear", info["armour"], ["es", "ev", "ev_es"])
check("stats from the guide's priorities and gear", all(k in info["found"] for k in ("move", "life", "phys_attacks", "res", "dex", "spirit")), True)
check("priorities count double", info["found"]["move"] >= 2, True)
check("main skill", info["main_skill"], "Into the Breach")

# ---- the buddy's build
whens = [P.first_when(info, i) for i in range(len(info["sets"]))]
check("suggested starts", whens, ["start", "endgame", "level 85"])
b = P.make_build(data, info, P.default_name(info), whens, "https://maxroll.gg/poe2/planner/w675g80h")
check("default name", b["name"], "Goratha's Poisonburst Arrow Acolyte of Chayula (Maxroll)")
check("classes pick it for a Monk or an Acolyte", b["classes"], ["monk", "acolyte of chayula"])
check("stages ordered by when they start", [s["name"] for s in b["stages"]], ["Campaign", "Mapping: Early maps", "Mapping: Level 85"])
check("in maps at level 80: early maps", b["stages"][C.current_stage(b, 80, 6, True)]["name"], "Mapping: Early maps")
check("in maps at level 86: the level 85 setup", b["stages"][C.current_stage(b, 86, 6, True)]["name"], "Mapping: Level 85")
check("campaign at level 40", b["stages"][C.current_stage(b, 40, 3, False)]["name"], "Campaign")
check("rotation kept on the stage", len(b["stages"][0]["rotation"]), 2)
check("an attack build gets weapon DPS weights", all(k in b["weights"] for k in ("pdps", "phys_attacks", "move", "life")), True)
check("note says where it came from", b["skills_note"].startswith("Imported from Maxroll's planner on"), True)
tmp = os.path.join(tempfile.mkdtemp(), "my_builds.txt")
P.save(tmp, b)
d2 = C.load_data(T.DATA)
P.load_into(d2, tmp)
b2 = d2.builds[b["id"]]
check("round trip with rotations", [(s["name"], s["cond"], s["skills"], s["rotation"]) for s in b2["stages"]],
      [(s["name"], s["cond"], s["skills"], s["rotation"]) for s in b["stages"]])
check("round trip: uniques without a base name", b2["uniques"], b["uniques"])

# ---- guessing starts for Maxroll's usual variant names
check("Min Max after the mapping setup", [P.guess_when(t, i, 3) for i, t in enumerate(["Campaign", "Mapping", "Min Max"])],
      ["start", "endgame", "level 90"])
mm = P.make_build(data, dict(info, sets=[dict(info["sets"][0], title="Campaign"), dict(info["sets"][1], title="Mapping"),
                                          dict(info["sets"][1], title="Min Max")]), "x", ["start", "endgame", "level 90"])
check("Min Max shows at level 90+ in maps, Mapping before", [mm["stages"][C.current_stage(mm, l, 6, True)]["name"] for l in (75, 92)],
      ["Mapping", "Min Max"])

# ---- links
pages = {}
get = lambda url: pages[url]
pages["https://planners.maxroll.gg/profiles/poe2/w675g80h"] = JSON
link = P.find_link("https://maxroll.gg/poe2/planner/w675g80h?variant=Ni9ameoi")
check("planner link read", P.read_link(link, get)["title"], "Goratha's Poisonburst Arrow Acolyte of Chayula")
guide = "https://maxroll.gg/poe2/build-guides/poisonburst-arrow-acolyte-of-chayula-build-guide"
pages[guide] = '<html>... <a href="https://maxroll.gg/poe2/planner/w675g80h?variant=Ni9ameoi">Open in the planner</a> ...'
check("guide link: its planner is found and read", P.read_link(P.find_link(guide), get)["ascendancy"], "Acolyte of Chayula")
pages[guide] = '<div data-embed="poe2-planner" data-planner-id="w675g80h"></div>'
check("planner id in a data attribute", P.planner_ids(pages[guide]), ["w675g80h"])
pages[guide] = "<html>no planner here</html>"
check("guide without a planner: says what to paste instead",
      "Open in the planner" in (problem(P.read_link, P.find_link(guide), get) or ""), True)
pages["https://planners.maxroll.gg/profiles/poe2/w675g80h"] = "<html>Not found</html>"
check("a private or deleted planner is explained", "private or deleted" in (problem(P.read_link, link, get) or ""), True)
pages["https://planners.maxroll.gg/profiles/poe2/w675g80h"] = '{"id":"w675g80h","name":"Empty","class":"Monk3","data":"{\\"profiles\\":[]}"}'
check("an empty planner is explained", "no build" in (problem(P.read_link, link, get) or ""), True)
# a Maxroll PoB link that answers with JSON around the code
import base64, zlib
XML = open(os.path.join(T.SAMPLES, "pob_made_up.xml"), encoding="utf-8").read()
CODE = base64.b64encode(zlib.compress(XML.encode())).decode().replace("+", "-").replace("/", "_")
pages["https://maxroll.gg/poe2/api/pob/ab12"] = '{"id":"ab12","data":{"pob":"%s"},"title":"x"}' % CODE
check("PoB code wrapped in JSON", P.read_link(P.find_link("https://maxroll.gg/poe2/pob/ab12"), get)["ascendancy"], "Chronomancer")
pages["https://maxroll.gg/poe2/api/pob/ab12"] = CODE
check("PoB code as plain text", P.read_link(P.find_link("https://maxroll.gg/poe2/pob/ab12"), get)["class"], "Sorceress")

# ---- the planner exactly as Maxroll sends it (downloaded 29 December 2026)
real = P.read_maxroll(open(T.fixture("maxroll_planner.json"), encoding="utf-8").read())
check("real planner: stages and starts", [(s["title"], P.first_when(real, i)) for i, s in enumerate(real["sets"])],
      [("Campaign", "start"), ("Mapping", "endgame"), ("Min Max", "level 90")])
check("real planner: every campaign skill", [s["name"] for s in real["sets"][0]["skills"]],
      ["Into the Breach", "Toxic Growth", "Vine Arrow", "Poisonburst Arrow", "Wind Dancer", "Plague Bearer",
       "Herald of Plague", "Blasphemy", "Despair", "Gas Arrow", "Shroud"])
check("real planner: uniques it gives no name for are named from their base",
      [u in real["uniques"] for u in (("Plaguefinger", "Gauze Wraps", "gloves"), ("Nascent Hope", "Thawing Charm", "charm1"))],
      [True, True])
check("real planner: no guess when several uniques share the base (Iron Ring)",
      [u for u in real["uniques"] if u[1] in ("Iron Ring", "Utility Belt")], [])
print("\nFAILURES:", fails)
