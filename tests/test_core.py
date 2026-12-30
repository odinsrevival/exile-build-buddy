import paths as T  # noqa: E402  (where the program and fixtures are)
import sys, os, tempfile
PKG = T.SRC
sys.path.insert(0, os.path.join(PKG, "python"))
import buddy_core as C

data = C.load_data(os.path.join(PKG, "exile_buddy_data.txt"))
fails = 0
def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "   got %r want %r" % (got, want)))

check("stats loaded", len(data.stats) >= 35, True)
check("builds", data.build_order, ["shadow", "pathfinder", "acolyte", "witchhunter", "maa", "lich", "icenova"])
check("acts", sorted(data.acts), [1, 2, 3, 4, 5, 6])
check("rewards", len(data.rewards), 26)
check("weapon set points total", sum(2 for r in data.rewards if "Weapon Set" in r["gives"]), 24)
check("spirit total", sum(int(r["gives"].split()[0]) for r in data.rewards if r["gives"].endswith("Spirit")), 100)
sh = data.builds["shadow"]
check("shadow weapons", sh["weapons"], [("Daggers", 0), ("Traps", 1)])
check("shadow regex intact", sh["regex"].endswith('um ene|n and en"'), True)
check("maa regex intact", data.builds["maa"]["regex"].startswith('"hand sw|'), True)

# ---- log
st = C.LogState(data)
for line in [
 '2026/12/27 10:00:00 1 abc [INFO Client 1] : Grimly (Shadow) is now level 13',
 '2026/12/27 10:00:01 1 abc [INFO Client 1] : Partyfriend (Monk) is now level 40',
 '2026/12/27 10:00:02 1 abc [DEBUG Client 1] Generating level 22 area "G2_4_1" with seed 2221570459',
 '2026/12/27 10:00:03 1 abc [INFO Client 1] : You have entered Keth.',
 '2026/12/27 10:00:04 1 abc [INFO Client 1] SomePlayer: You have entered Freythorn.',
 '2026/12/27 10:00:05 1 abc [INFO Client 1] : Grimly (Shadow) is now level 14',
]:
    st.feed(line)
check("auto follows latest level-up", st.character, "Grimly")
check("characters seen, latest first", [c[0] for c in st.recent_characters()], ["Grimly", "Partyfriend"])
check("level", st.char_level, 14)
check("zone (chat spoof ignored)", st.zone, "Keth")
check("act from code", st.act, 2)
check("area level", st.area_level, 22)
check("in campaign", st.in_campaign(), True)
st.feed('x [DEBUG Client 1] Generating level 60 area "HideoutArcaneIsle" with seed 1')
st.feed('x [INFO Client 1] : You have entered Arcane Isle Hideout.')
check("hideout keeps act", st.act, 2)
check("hideout not campaign", st.in_campaign(), False)
st.feed('x [DEBUG Client 1] Generating level 56 area "G5_7" with seed 1')
st.feed('x [INFO Client 1] : You have entered The Grand Arena.')
check("act 5 code", st.act, 5)
# the reported case: an old character in the log, then the one you play now
st2 = C.LogState(data)
for line in ['x [INFO Client 1] : PBMonkOdin (Monk) is now level 13',
             'x [DEBUG Client 1] Generating level 35 area "G3_1" with seed 1',
             'x [INFO Client 1] : PoisonousOdin (Shadow) is now level 33']:
    st2.feed(line)
check("auto picks the current character", (st2.character, st2.char_level), ("PoisonousOdin", 33))
check("no zone line: act fallback", st2.where(), "Act 3   (area level 35)")
st2.feed('x [INFO Client 1] [SCENE] Set Source [Jungle Ruins]')
check("scene line gives the zone", st2.where(), "Act 3  \u2022  Jungle Ruins   (area level 35)")
st2.feed('x [INFO Client 1] [SCENE] Set Source [(null)]')
check("null scene ignored", st2.zone, "Jungle Ruins")
st2.feed('x [DEBUG Client 1] Generating level 44 area "G3_town" with seed 1')
check("new area clears old zone", st2.where(), "Act 3  \u2022  Town   (area level 44)")
st2.feed('x [DEBUG Client 1] Generating level 20 area "HideoutTemplarLab" with seed 1')
check("hideout fallback", st2.where(), "Hideout   (area level 20)")
st3 = C.LogState(data, "PBMonkOdin")
for line in ['x [INFO Client 1] : PBMonkOdin (Monk) is now level 13',
             'x [INFO Client 1] : PoisonousOdin (Shadow) is now level 33']:
    st3.feed(line)
check("fixed name ignores others", (st3.character, st3.char_level), ("PBMonkOdin", 13))
st4 = C.LogState(data, "poisonousodin")
st4.feed('x [INFO Client 1] : PoisonousOdin (Shadow) is now level 33')
check("fixed name is case-insensitive", st4.char_level, 33)
check("advice", C.level_advice(14, 22), "Under-levelled: zone is 8 levels above you")
check("advice ok", C.level_advice(22, 21), "Good level for this zone")
check("advice over", C.level_advice(40, 20), "Over-levelled by 15 for this zone (less XP here)")

# ---- log tail (partial line handling, rotation)
tmp = tempfile.mkdtemp()
lp = os.path.join(tmp, "Client.txt")
open(lp, "wb").write(b"junk start\nline one\nline tw")
t = C.LogTail(lp)
check("tail first read", t.read_new_lines(), ["junk start", "line one"])
open(lp, "ab").write(b"o\r\nline three\n")
check("tail continues", t.read_new_lines(), ["line two", "line three"])
open(lp, "wb").write(b"new\n")
check("tail after reset", t.read_new_lines(), ["new"])

# ---- items
DAGGER_OLD = """Item Class: Daggers
Rarity: Rare
Grim Turn
Glass Shank
--------
Physical Damage: 6-24 (augmented)
Critical Hit Chance: 5.00%
Attacks per Second: 1.50
--------
Requires: Level 12, 18 Dex
--------
Item Level: 14
--------
Adds 2 to 5 Physical Damage
+12 to Dexterity
"""
DAGGER_NEW = """Item Class: Daggers
Rarity: Rare
Viper Fang
Ornate Knife
--------
Quality: +8% (augmented)
Physical Damage: 18-52 (augmented)
Lightning Damage: 1-14 (augmented)
Critical Hit Chance: 6.50%
Attacks per Second: 1.55 (augmented)
--------
Requires: Level 16, 25 Dex
--------
Item Level: 18
--------
40% increased Physical Damage
Adds 1 to 14 Lightning Damage
+1 to Level of all Melee Skills
"""
it = C.parse_item(DAGGER_NEW)
check("dagger parse", (it.cls, it.name, it.base, it.req_level, it.item_level), ("Daggers", "Viper Fang", "Ornate Knife", 16, 18))
check("dagger pdps", it.pdps, round(35 * 1.55, 1))
check("dagger edps", it.edps, round(7.5 * 1.55, 1))
v = C.stat_values(it, data)
check("weapon local % phys skipped", "phys_pct" in v, False)
check("melee level counted", v.get("melee_lvl"), 1.0)
gear = {"main": DAGGER_OLD}
r = C.evaluate(it, data, sh, 2, 14, gear)
check("dagger compare slots", r["slots"], ["main", "off"])
check("dagger verdict (off hand empty) compares main hand", r["verdict"], "UPGRADE")
check("dagger asks for off hand", any("off hand isn't saved" in t for k, t in r["lines"]), True)
gear["off"] = DAGGER_OLD
r = C.evaluate(it, data, sh, 2, 14, gear)
check("dagger upgrade", r["verdict"], "UPGRADE")
check("needs level line", ("warn", "Needs level 16 (you are 14)") in r["lines"], True)
check("header", (r["rarity"], r["name"], r["base"]), ("Rare", "Viper Fang", "Ornate Knife"))
check("delta kinds per dagger", [k for k, t in r["lines"] if k in ("good", "neg")], ["good", "good", "neg", "good"] * 2)
print("   ", r["lines"])

BOOTS_EVES = """Item Class: Boots
Rarity: Rare
Storm Track
Velour Shoes
--------
Evasion Rating: 120 (augmented)
Energy Shield: 40 (augmented)
--------
Requires: Level 45, 40 Dex, 40 Int
--------
Item Level: 50
--------
+50 to Evasion Rating
+20 to maximum Energy Shield
+62(60-69) to maximum Life (rune)
25% increased Movement Speed
+30% to Fire and Cold Resistances
+12% to Chaos Resistance
"""
b = C.parse_item(BOOTS_EVES)
bv = C.stat_values(b, data)
check("advanced ranges + rune suffix stripped", bv.get("life"), 62.0)
check("dual res x2", bv.get("res"), 60.0)
check("local evasion not double counted", "evasion" in bv, False)
check("defence type", b.defence_type(), "ev_es")
r = C.evaluate(b, data, sh, 5, 50, {})
check("boots no saved", r["verdict"], "NO SAVED BOOTS")
ARM_HELM = """Item Class: Helmets
Rarity: Rare
Doom Crown
Closed Helm
--------
Armour: 150
--------
Requires: Level 30
--------
Item Level: 33
--------
+70 to maximum Life
"""
r = C.evaluate(C.parse_item(ARM_HELM), data, sh, 3, 33, {})
check("wrong armour type", r["verdict"], "NOT FOR THIS BUILD")
r = C.evaluate(C.parse_item(ARM_HELM), data, data.builds["maa"], 3, 33, {})
check("armour fits MAA", r["verdict"], "NO SAVED HELMET")

BOW = DAGGER_NEW.replace("Daggers", "Bows")
r = C.evaluate(C.parse_item(BOW), data, sh, 2, 14, {})
check("bow not for shadow", (r["verdict"], r["lines"][-1]), ("NOT FOR THIS BUILD", ("bad", "This build doesn't use Bows.")))
TRAP = DAGGER_OLD.replace("Daggers", "Traps")
r = C.evaluate(C.parse_item(TRAP), data, sh, 3, 30, {"main": DAGGER_OLD})
check("trap after act 1 note", any("only uses Traps up to Act 1" in t for k, t in r["lines"]), True)

RING1 = """Item Class: Rings
Rarity: Rare
Blood Loop
Iron Ring
--------
Requires: Level 20
--------
Item Level: 25
--------
Adds 1 to 4 Physical Damage to Attacks (implicit)
--------
+40 to maximum Life
+25% to Lightning Resistance
"""
RING2 = RING1.replace("+40 to maximum Life", "+20 to maximum Life").replace("Blood Loop", "Weak Loop")
NEWRING = RING1.replace("Blood Loop", "New Loop").replace("+25% to Lightning Resistance", "+25% to all Elemental Resistances")
r = C.evaluate(C.parse_item(NEWRING), data, sh, 3, 30, {"ring1": RING1, "ring2": RING2})
check("ring: best swap is the weaker ring", r["lines"][0][1].startswith("Best swap: replace your ring 2"), True)
check("ring: compared with ring 1", ("head", "vs ring 1: Blood Loop (Iron Ring)") in r["lines"], True)
check("ring: compared with ring 2", ("head", "vs ring 2: Weak Loop (Iron Ring)  \u2190 replace") in r["lines"], True)
check("ring: two comparisons", [c["slot"] for c in r["compare"]], ["ring1", "ring2"])
check("ring all-res upgrade", r["verdict"], "UPGRADE")
for k, t in r["lines"]: print("     ", k, t)
r = C.evaluate(C.parse_item(NEWRING), data, sh, 3, 30, {"ring1": RING1})
check("ring: only ring 1 saved still compares", r["compare"][0]["slot"], "ring1")
check("ring: asks for ring 2", any("ring 2 isn't saved" in t for k, t in r["lines"]), True)
r = C.evaluate(C.parse_item(RING2), data, sh, 3, 30, {"ring1": RING1, "ring2": NEWRING})
check("ring: worse than both", (r["verdict"], r["lines"][0][1]), ("WORSE", "Not better than either of yours"))

UNIQ = """Item Class: Belts
Rarity: Unique
Coward's Legacy
Mail Belt
--------
Requires: Level 40
--------
Item Level: 70
--------
Some mod
"""
r = C.evaluate(C.parse_item(UNIQ), data, sh, 6, 70, {})
check("build unique flagged", r["lines"][0], ("unique", "Build unique: Coward's Legacy - the guide's biggest damage boost at level 90"))
PLAIN = "Item Class: Gloves\nRarity: Normal\nSpined Bracers\n--------\nEvasion Rating: 79\n--------\nItem Level: 40\n"
r = C.evaluate(C.parse_item(PLAIN), data, sh, 3, 33, {})
check("chance base flagged", r["lines"][0][0] == "unique" and r["lines"][0][1].startswith("Plain Spined Bracers"), True)
check("normal header", (r["name"], r["base"]), ("Spined Bracers", ""))
UNID = "Item Class: Body Armours\nRarity: Rare\nSlipstrike Vest\n--------\nEvasion Rating: 400\n--------\nItem Level: 80\n--------\nUnidentified\n"
u = C.parse_item(UNID)
check("unidentified", (u.unidentified, u.base), (True, "Slipstrike Vest"))
check("not an item", C.parse_item("hello"), None)
JEWEL = "Item Class: Jewels\nRarity: Rare\nX\nEmerald\n--------\nItem Level: 80\n--------\n12% increased Attack Speed\n"
r = C.evaluate(C.parse_item(JEWEL), data, sh, 6, 80, {})
check("jewel scored", r["verdict"].startswith("SCORE"), True)

# ---- saves
s = C.Saves(os.path.join(tmp, "saves"))
s.save_settings({"build": "shadow", "client_path": r"C:\x\Client.txt"})
check("settings roundtrip", s.load_settings()["client_path"], r"C:\x\Client.txt")
s.save_progress("Grim:ly", {"a1_cold", "a2_pts1"})
check("progress roundtrip", s.load_progress("Grim:ly"), {"a1_cold", "a2_pts1"})
s.save_gear("Grim:ly", "ring1", RING1)
check("gear roundtrip", C.parse_item(s.load_gear("Grim:ly")["ring1"]).name, "Blood Loop")
check("missed", [x["id"] for x in C.missed_rewards(data, 2, {"a1_cold"})], ["a1_pts1", "a1_spirit", "a1_pts2", "a1_life"])
check("notes act 3 shadow", C.build_notes(sh, 3)[0].startswith("Whirling Blades"), True)
check("notes act 5 shadow", C.build_notes(sh, 5)[0].startswith("Switch to Evasion"), True)

# ---- a guide with the same weapon type in both weapon sets: weapon set 1 comes first
def hand_item(cls, base, mod):
    return "Item Class: %s\nRarity: Rare\nHate Crack\n%s\n--------\nItem Level: 12\n--------\n%s\n" % (cls, base, mod)
minions = dict(data.builds["lich"], weapons=[("Sceptres", 0)], offhands=[("Crest Shields", 0)],
               weapon2=["Sceptres", "Crest Shields", "Staves"])
SCEPTRE = C.parse_item(hand_item("Sceptres", "Rattling Sceptre", "+33 to maximum Mana"))
CREST = hand_item("Crest Shields", "Blazon Crest Shield", "+8 to Strength")
r = C.evaluate(SCEPTRE, data, minions, 1, 14, {"weapon2": CREST})
check("sceptre in both sets: main hand first, set 2 still offered", r["slots"], ["main", "weapon2"])
check("not compared with the shield saved as weapon set 2", r["verdict"], "NO SAVED MAIN HAND")
r = C.evaluate(SCEPTRE, data, minions, 1, 14, {"main": hand_item("Sceptres", "Rattling Sceptre", "+5 to maximum Mana"), "weapon2": CREST})
check("compared with the saved main hand", (r["best"], r["verdict"]), ("main", "UPGRADE"))
check("shield in both sets: off hand first", C.evaluate(C.parse_item(CREST), data, minions, 1, 14, {})["slots"], ["off", "weapon2"])
STAFF = C.parse_item(hand_item("Staves", "Chiming Staff", "+33 to maximum Mana"))
check("a type only in set 2 stays there", C.evaluate(STAFF, data, minions, 1, 14, {})["slots"], ["weapon2"])
print("\nFAILURES:", fails)
