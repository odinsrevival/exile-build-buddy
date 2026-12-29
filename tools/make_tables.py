"""Build python/game_names.txt from Path of Building (PoE2) data: python tools/make_tables.py <PoB checkout>.
Run it after a patch changes gems or items; the table ships with the buddy, PoB doesn't. Gem names, stat ids -> the buddy's stats, base folders -> item class."""
import os, re, sys, glob, collections
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "python"))
import buddy_core as C
POB = os.path.join(sys.argv[1], "src") if len(sys.argv) > 1 else sys.exit(
    "Usage: python tools/make_tables.py <path to a PathOfBuilding-PoE2 checkout>")
OUT = os.path.join(REPO, "python", "game_names.txt")
data = C.load_data(os.path.join(REPO, "exile_buddy_data.txt"))

# gems
s = open(POB + "/Data/Gems.lua", encoding="utf-8").read()
gems = {}
for key, body in re.findall(r'\["([^"]+)"\] = \{(.*?)\n\t\},', s, re.S):
    g = lambda k: (re.search(k + r' = "([^"]*)"', body) or [None, ""])[1]
    last = g("gameId").rsplit("/", 1)[-1]
    gems.setdefault(last, (g("name"), g("gemType") == "Support"))

# stat descriptions: each entry's first wording for a positive value
sd = open(POB + "/Data/StatDescriptions/stat_descriptions.lua", encoding="utf-8").read()
stat_key = {}
blocks = re.findall(r'\n\t\[\d+\]=\{\n(.*?)\n\t\t stats=\{(.*?)\}\n\t\}'.replace(" ", ""), sd, re.S)
def fill(text):
    vals = {"0": 10, "1": 20, "2": 30}
    def rep(m):
        v = vals.get(m.group(1), 10)
        return ("+%d" % v) if (m.group(2) or "").startswith(":+") else str(v)
    return re.sub(r"\{(\d)(:[^}]*)?\}", rep, text)
for body, stats in blocks:
    ids = re.findall(r'"([^"]+)"', stats)
    texts = re.findall(r'(?:negate[^\n]*\n.*?)?text="([^"]*)"', body, re.S)
    # first variant that isn't negated
    variants = re.split(r'\n\t\t\t\[\d+\]=\{', body)
    text = None
    for v in variants:
        m = re.search(r'text="([^"]*)"', v)
        if m and "negate" not in v and "reduced" not in m.group(1):
            text = m.group(1); break
    if not text or not ids:
        continue
    line = fill(text).replace("\\n", " ")
    for key in data.stat_order:
        if any(rx.search(line) for _m, rx in data.stats[key]["matches"]):
            for i in ids:
                stat_key.setdefault(i, key)
            break

# base folders -> item class shown on Ctrl+C
TYPE_CLASS = {"Bow": "Bows", "Crossbow": "Crossbows", "Quarterstaff": "Quarterstaves", "Spear": "Spears",
              "Claw": "Claws", "Flail": "Flails", "Focus": "Foci", "Quiver": "Quivers", "Sceptre": "Sceptres",
              "Staff": "Staves", "Talisman": "Talismans", "Wand": "Wands", "Buckler": "Bucklers", "Shield": "Shields",
              "Crest Shield": "Crest Shields", "Tower Shield": "Tower Shields", "Targe": "Targes", "Dagger": "Daggers",
              "Trap": "Traps", "One Hand Axe": "One Hand Axes", "Two Hand Axe": "Two Hand Axes",
              "One Hand Mace": "One Hand Maces", "Two Hand Mace": "Two Hand Maces",
              "One Hand Sword": "One Hand Swords", "Two Hand Sword": "Two Hand Swords",
              "Body Armour": "Body Armours", "Helmet": "Helmets", "Gloves": "Gloves", "Boots": "Boots",
              "Amulet": "Amulets", "Ring": "Rings", "Belt": "Belts"}
folder = collections.defaultdict(collections.Counter)
for f in glob.glob(POB + "/Data/Bases/*.lua"):
    for path, t in re.findall(r'itemBases\["([^"]+)"\] = \{\s*name = "[^"]+",\s*type = "([^"]+)"', open(f, encoding="utf-8").read()):
        if t in TYPE_CLASS:
            folder[path.rsplit("/", 1)[0]][TYPE_CLASS[t]] += 1
folders = {k: c.most_common(1)[0][0] for k, c in folder.items() if len(c) == 1}
mixed = {k: dict(c) for k, c in folder.items() if len(c) > 1}
# folders holding two item classes (staves and quarterstaves, shields and bucklers): by file name
stems = collections.defaultdict(collections.Counter)
for f in glob.glob(POB + "/Data/Bases/*.lua"):
    for path, t in re.findall(r'itemBases\["([^"]+)"\] = \{\s*name = "[^"]+",\s*type = "([^"]+)"', open(f, encoding="utf-8").read()):
        d = path.rsplit("/", 1)[0]
        if d in mixed and t in TYPE_CLASS:
            stems[d + "/" + re.sub(r"\d.*$", "", path.rsplit("/", 1)[1])][TYPE_CLASS[t]] += 1
for k, c in stems.items():
    if len(c) == 1:
        folders[k] = c.most_common(1)[0][0]
    else:
        print("still mixed:", k, dict(c))

# every base: name, item class, level, defence type, and whether it only exists as a unique
import buddy_rules as R
OTHER = {"Jewel": "Jewels", "Charm": "Charms"}
bases = {}
for fpath in glob.glob(POB + "/Data/Bases/*.lua"):
    for bid, body in re.findall(r'itemBases\["([^"]+)"\] = \{(.*?)\n\}', open(fpath, encoding="utf-8").read(), re.S):
        name = re.search(r'name = "([^"]+)"', body).group(1)
        t = re.search(r'type = "([^"]+)"', body).group(1)
        sub = (re.search(r'subType = "([^"]+)"', body) or [None, ""])[1]
        cls = TYPE_CLASS.get(t) or OTHER.get(t) or ({"Life": "Life Flasks", "Mana": "Mana Flasks"}.get(sub) if t == "Flask" else None)
        if not cls:
            continue
        tags = set(re.findall(r"(\w+) = true", (re.search(r"tags = \{([^}]*)\}", body) or [None, ""])[1]))
        lvl = int((re.search(r"req = \{[^}]*level = (\d+)", body) or [None, 1])[1])
        arm = (re.search(r"armour = \{([^}]*)\}", body) or [None, ""])[1]
        d = "_".join(k for k, f in (("ar", "Armour"), ("ev", "Evasion"), ("es", "EnergyShield"))
                     if re.search(r"\b%s = [1-9]" % f, arm))
        hidden = "hidden = true" in body
        bases[bid] = (name, cls, lvl, d, hidden, tags)
print(len(bases), "bases")

# which stats can roll on which classes: PoB's explicit mods, their spawn weights, and the buddy's search
# patterns (a mod counts for a stat when the stat's pattern matches the mod's text)
mods = []
for line in open(POB + "/Data/ModItem.lua", encoding="utf-8"):
    m = re.match(r'\s*\["([^"]+)"\] = \{ type = "(Prefix|Suffix)", affix = "[^"]*", (.*?), statOrder', line)
    if not m:
        continue
    texts = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(3))
    wk = re.findall(r'"([^"]+)"', (re.search(r"weightKey = \{([^}]*)\}", line) or [None, ""])[1])
    wv = [int(x) for x in re.findall(r"\d+", (re.search(r"weightVal = \{([^}]*)\}", line) or [None, ""])[1])]
    group = (re.search(r'group = "([^"]+)"', line) or [None, ""])[1]
    fill = lambda t: re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda mm: mm.group(2), t)
    mods.append((m.group(1), group, [fill(t) for t in texts], list(zip(wk, wv))))
print(len(mods), "explicit mods")
def rolls_on(weights, tags):
    for k, v in weights:
        if k in tags:
            return v > 0
    return False
# not counted: unique-only bases, legacy "Demigods" bases, and Grasping Mail-style bases that also roll
# another slot's mods (their ring mods would otherwise count for every body armour)
SLOT_TAG = {"ring": "Rings", "amulet": "Amulets", "belt": "Belts", "body_armour": "Body Armours",
            "helmet": "Helmets", "gloves": "Gloves", "boots": "Boots"}
def odd(b):
    return any(t in SLOT_TAG and SLOT_TAG[t] != b[1] for t in b[5])
open_bases = [(b[1], b[5]) for k, b in bases.items() if not b[4] and "Demigods" not in k and not odd(b)]
print("left out:", sorted(bases[k][0] for k, b in bases.items() if not b[4] and ("Demigods" in k or odd(b))))
rolls = {}
review = {}
for key, frag in R.FRAG.items():
    cl, groups = set(), set()
    for mid, group, texts, weights in mods:
        if any(re.search(frag, t, re.I) for t in texts):
            where = {c for c, tags in open_bases if rolls_on(weights, tags)}
            if where:
                cl |= where
                groups.add(group)
    rolls[key] = cl
    review[key] = groups

# uniques: name -> base type (build planner files name a unique, not its base)
uniques = {}
for fpath in sorted(glob.glob(POB + "/Data/Uniques/*.lua")):
    for block in re.findall(r"\[\[\n(.*?)\]\]", open(fpath, encoding="utf-8").read(), re.S):
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if len(lines) >= 2 and "|" not in lines[0] + lines[1]:
            uniques.setdefault(lines[0], lines[1])

with open(OUT, "w", encoding="utf-8", newline="\r\n") as f:
    f.write("# Names the buddy needs to read Maxroll planner builds, made from Path of Building's PoE2 data\n"
            "# (gem and stat data (c) Grinding Gear Games). gem = id | name | S for supports;\n"
            "# stat = game stat id | the buddy's stat; base = item folder | item class.\n")
    for k in sorted(gems):
        f.write("gem = %s | %s%s\n" % (k, gems[k][0], " | S" if gems[k][1] else ""))
    for k in sorted(stat_key):
        f.write("stat = %s | %s\n" % (k, stat_key[k]))
    for k in sorted(folders):
        f.write("base = %s | %s\n" % (k, folders[k]))
    f.write("# item = base id | name | item class | level | defence (ar, ev, es) | u if only a unique has it\n")
    for k in sorted(bases):
        name, cls, lvl, d, hidden, _t = bases[k]
        f.write("item = %s | %s | %s | %d | %s | %s\n" % (k, name, cls, lvl, d, "u" if hidden else ""))
    f.write("# unique = unique item name | its base type\n")
    for k in sorted(uniques):
        f.write("unique = %s | %s\n" % (k, uniques[k]))
    f.write("# rolls = the buddy's stat | item classes it can roll on (for the vendor regexes)\n")
    for k in sorted(rolls):
        f.write("rolls = %s | %s\n" % (k, ", ".join(sorted(rolls[k]))))
print(len(gems), "gems,", len(stat_key), "stat ids,", len(folders), "base folders; mixed folders:", mixed)
import json
json.dump({k: sorted(v) for k, v in review.items()}, open(os.path.join(REPO, "tools", "frag_review.json"), "w"), indent=0)
cnt = collections.Counter(stat_key.values())
print(sorted(cnt.items()))
