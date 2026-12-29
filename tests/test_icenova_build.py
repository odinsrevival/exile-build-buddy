import paths as T  # noqa: E402  (where the program and fixtures are)
import sys
sys.path.insert(0, T.PY)
import buddy_core as C
data = C.load_data(T.DATA)
fails = 0
def check(n, got, want):
    global fails; ok = got == want; fails += not ok
    print(("ok   " if ok else "FAIL ") + n + ("" if ok else "  got %r want %r" % (got, want)))
b = data.builds["icenova"]
check("7 builds", len(data.builds), 7)
check("name", b["name"], "Ice Nova Chronomancer (Phalanx)")
check("weapon", b["weapons"] if "weapons" in b else b.get("weapon"), b["weapons"] if "weapons" in b else b.get("weapon"))
check("weapon2", b["weapon2"], ["Daggers"])
check("uniques", len(b["uniques"]), 5)
check("notes", len(b["notes"]), 6)
check("regex kept whole", b["regex"].startswith('"s: (st|boo') and b["regex"].endswith('ty of i"'), True)
check("new stats", ("cold_dmg" in data.stats, "cold_spell_lvl" in data.stats), (True, True))

def item(text): return C.parse_item(text)
OLD = """Item Class: Staves
Rarity: Magic
Hollow Voltaic Staff
--------
Requires: Level 10
--------
30% increased Spell Damage
"""
NEW = """Item Class: Staves
Rarity: Rare
Storm Spire
Ashen Staff
--------
Requires: Level 16
--------
+1 to Level of all Cold Spell Skills
25% increased Cold Damage
14% increased Cast Speed
"""
r = C.evaluate(item(NEW), data, b, 2, 18, {"main": OLD})
print("   verdict:", r["verdict"], "| score:", round(r["score"], 1))
for k, t in r["lines"]: print("     ", k, t)
check("cold staff is an upgrade", r["verdict"] in ("UPGRADE", "SLIGHT UPGRADE"), True)
check("cold spell level counted", any("cold spell" in t for k, t in r["lines"]), True)

BOW = "Item Class: Bows\nRarity: Rare\nX\nShortbow\n--------\n+30 to maximum Life\n"
r = C.evaluate(item(BOW), data, b, 2, 18, {})
check("bow not for this build", r["verdict"], "NOT FOR THIS BUILD")

HELM = "Item Class: Helmets\nRarity: Rare\nX\nSoldier Greathelm\n--------\nArmour: 60\n--------\n+40 to maximum Life\n+20% to Fire Resistance\n"
r = C.evaluate(item(HELM), data, b, 1, 8, {})
check("armour helmet allowed in campaign", r["verdict"] != "NOT FOR THIS BUILD", True)
print("\nFAILURES:", fails)
