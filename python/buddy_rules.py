"""Vendor search regexes and poe2filter.com rules, made from a build.

Regexes: PoE2's search box (vendors, stash, Ctrl+F) takes up to 250 characters. Each "quoted"
part must match somewhere in the item's text (one line at a time, any case); | inside a part means
"or"; a leading ! means "must not match". Every item's text starts with "Item Class: <class>", so
"s: (bow|qui)" picks bows and quivers.

Filter rules: the same Mythic colours as the hand-made files in "poe2filter rules", Show rules only,
pasted into poe2filter.com's Custom Rules > Free-text Rules > Insert At Top.

Which stats can roll on which item types, base names and levels: game_names.txt, made from Path of
Building's data (item data (c) Grinding Gear Games)."""
import datetime
import re

import pob_import as P

MAX_LEN = 250

# Item classes in PoE2 1.0 (the "Item Class:" line). The search patterns are checked against all of
# them, so one never picks a class it shouldn't.
ALL_CLASSES = [
    "Life Flasks", "Mana Flasks", "Currency", "Amulets", "Rings", "Claws", "Daggers", "Wands", "One Hand Swords",
    "One Hand Axes", "One Hand Maces", "Bows", "Staves", "Two Hand Swords", "Two Hand Axes", "Two Hand Maces",
    "Skill Gems", "Support Gems", "Quivers", "Belts", "Gloves", "Boots", "Body Armours", "Helmets", "Tower Shields",
    "Small Relics", "Medium Relics", "Large Relics", "Stackable Currency", "Quest Items", "Sceptres", "Charms",
    "Waystones", "Map Fragments", "Jewels", "Misc Map Items", "Abyss Jewels", "Quarterstaves", "Spears",
    "Crossbows", "Foci", "Flails", "Relics", "Sanctified Relics", "Breachstones", "Vault Keys", "Trial Coins",
    "Bucklers", "Traps", "Inscribed Ultimatum", "Augment", "Tablet", "Omen", "Talismans", "Uncut Skill Gems",
    "Uncut Support Gems", "Uncut Spirit Gems", "Targes", "Crest Shields", "Pinnacle Keys", "Coin",
]
SHIELDS = ["Tower Shields", "Targes", "Crest Shields"]
ARMOUR = ["Body Armours", "Helmets", "Gloves", "Boots"]
JEWELLERY = ["Amulets", "Rings", "Belts"]
# other lines every item has that start like "Item Class:" does ("...s: ")
OTHER_LINES = ["Sockets: S S", "Requires: Level 11, 13 Str", "Charm Slots: 2", "Attacks per Second: 1.45"]

# Short search patterns for the stats the buddy knows. Each matches the stat's mod lines and not a
# base's own lines (a weapon's "Physical Damage: 12-20", "Spirit: 100", "Requires: ... 13 Dex").
FRAG = {
    "life": "m life", "life_pct": "m life", "mana": "m mana", "mana_regen": "a reg",
    "es": "m en|d en", "es_pct": "m en|d en", "def_es": "m en|d en",
    "evasion": "[do] eva", "def_ev": "[do] eva", "armour": r"o arm|^\d.+d arm", "def_ar": r"o arm|^\d.+d arm",
    "res": "o .+resi", "chaos_res": "os resi",
    "str": "[do] str|all attr", "dex": "[do] dex|all attr", "int": "[do] int|all attr",
    "spirit": "o spi", "move": "% i.+mov",
    "phys_attacks": "ds .+ph", "fire_attacks": "ds .+fi", "cold_attacks": "ds .+co", "light_attacks": "ds .+li",
    "melee_lvl": "ee sk", "attack_lvl": "ck sk", "proj_lvl": "ile sk", "spell_lvl": "all sp",
    "chaos_spell_lvl": "os sp", "cold_spell_lvl": "ld sp",
    "cold_dmg": "d cold", "attack_speed": "ck sp", "crit": "[do] cri", "crit_dmg": "e bo",
    "phys_pct": "d ph|bal ph", "poison": "of pois", "bleed": "e of blee", "proj_dmg": "ile da", "spell_dmg": "ell da",
    "chaos_dmg": "os da", "cast_speed": "st sp", "rarity": "d rari",
    # a weapon's damage: increased and added physical, added elemental, added chaos
    "pdps": "d ph|ds .+ph", "edps": "ds .+(fi|co|li)", "cdps": "ds .+os",
}
# a base's defence lines ("Armour: 120", "Evasion Rating: 138", "Energy Shield: 30")
DEFENCE_LINE = {"ar": r"ur: \d", "ev": r"ng: \d", "es": r"ld: \d"}
DEFENCE_NAME = {"ar": "Armour", "ev": "Evasion", "es": "Energy Shield"}


def _matches(pattern, line):
    return re.search(pattern, line, re.I) is not None


def class_pattern(cls):
    """The shortest pattern that, after "s: ", picks this class's "Item Class:" line and no other."""
    name = cls.lower()
    words = name.split()
    cands = []
    if len(words) == 3 and words[1] == "hand":           # One Hand Swords: "on.{7}s"
        cands += [words[0][:2] + ".{7}" + words[2][:k] for k in range(1, len(words[2]) + 1)]
    cands += [re.escape(name[:n]) for n in range(2, len(name) + 1)]
    others = ["Item Class: " + c for c in ALL_CLASSES if c != cls] + OTHER_LINES
    for p in sorted(cands, key=len):
        if _matches("s: " + p, "Item Class: " + cls) and not any(_matches("s: " + p, o) for o in others):
            return p
    return re.escape(name)


def classes_part(classes):
    pats = []
    for c in classes:
        p = class_pattern(c)
        if p not in pats:
            pats.append(p)
    return "s: " + (pats[0] if len(pats) == 1 else "(%s)" % "|".join(pats))


def game_classes(names):
    """The buddy's weapon types as the game names them ("Shields" is three classes since 1.0)."""
    out = []
    for n in names:
        for c in (SHIELDS if n == "Shields" else [n]):
            if c not in out:
                out.append(c)
    return out


def build_weapon_classes(build):
    main = game_classes([c for c, _a in build["weapons"]])
    off = game_classes([c for c, _a in build["offhands"]])
    two = game_classes(build["weapon2"])
    return main, [c for c in off if c not in main], [c for c in two if c not in main and c not in off]


def defence_parts(armour):
    """Search parts that keep armour pieces of the build's defence types, e.g. ["ev", "ev_es"] ->
    has Evasion, no Armour. Close enough when the types share nothing (any of them is kept)."""
    sets = [set(a.split("_")) for a in armour if a]
    if not sets:
        return []
    union = set().union(*sets)
    common = set.intersection(*sets)
    parts = ['"!%s"' % DEFENCE_LINE[t] for t in ("ar", "ev", "es") if t not in union]
    if common:
        parts += ['"%s"' % DEFENCE_LINE[t] for t in ("ar", "ev", "es") if t in common]
    elif len(union) > 1:
        parts.append('"%s"' % "|".join(DEFENCE_LINE[t] for t in ("ar", "ev", "es") if t in union))
    return parts


# A good roll of each stat, so weights compare: a spell level (weight 35) and a point of life
# (weight 1) aren't worth the same per unit.
TYPICAL = dict(life=80, life_pct=8, mana=70, mana_regen=40, es=40, es_pct=60, evasion=100, armour=100, res=30,
               chaos_res=20, str=25, dex=25, int=25, spirit=35, move=20, phys_attacks=15, fire_attacks=20,
               cold_attacks=20, light_attacks=20, melee_lvl=2, attack_lvl=2, proj_lvl=2, spell_lvl=2,
               chaos_spell_lvl=3, cold_spell_lvl=3, cold_dmg=30, attack_speed=10, crit=25, crit_dmg=25,
               phys_pct=100, poison=20, bleed=20, proj_dmg=30, spell_dmg=60, chaos_dmg=30, cast_speed=15,
               rarity=15, pdps=150, edps=100, cdps=80, def_ar=300, def_ev=300, def_es=150)
WEAPON_ONLY = {"pdps", "edps", "cdps"}
MAX_STATS = 8           # more and nearly every item lights up
MIN_SHARE = 0.15        # of the most important stat


def _stats_for(build, classes, weapons=False):
    """The build's most important stats that can roll on these classes, most important first."""
    rolls = P.names()["rolls"]
    imp = []
    for k, w in build["weights"].items():
        if w <= 0 or k not in FRAG or (k in WEAPON_ONLY and not weapons):
            continue
        if rolls and not rolls.get(k, set()) & set(classes):
            continue
        imp.append((w * TYPICAL.get(k, 10), k))
    imp.sort(key=lambda x: (-x[0], x[1]))
    if not imp:
        return []
    top = imp[0][0]
    return [k for v, k in imp if v >= MIN_SHARE * top][:MAX_STATS]


def one_regex(data, title, classes, extra_parts, keys, why=""):
    """'"s: (...)" [extra] "frag|frag|..."' with as many stats as fit in 250 characters."""
    head = ['"%s"' % classes_part(classes)] + list(extra_parts)
    used, frags, left = [], [], []
    for k in keys:
        new = [f for f in FRAG[k].split("|") if f not in frags]
        trial = " ".join(head + ['"%s"' % "|".join(frags + new)])
        if not new:
            used.append(k)
        elif len(trial) <= MAX_LEN:
            frags += new
            used.append(k)
        else:
            left.append(k)
    if not frags:
        return None
    label = lambda k: _label(data, k)
    return {"title": title, "query": " ".join(head + ['"%s"' % "|".join(frags)]), "why": why,
            "stats": _dedup([label(k) for k in used]), "left_out": _dedup([label(k) for k in left])}


def _dedup(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


SPECIAL_LABELS = {"pdps": "weapon physical damage", "edps": "weapon elemental damage", "cdps": "weapon chaos damage",
                  "def_ar": "armour", "def_ev": "evasion", "def_es": "energy shield"}


def _label(data, k):
    if k in SPECIAL_LABELS:
        return SPECIAL_LABELS[k]
    st = data.stats.get(k)
    return (st or {}).get("label", k).lower() if st else k


def vendor_regexes(data, build):
    """Up to three searches: the build's weapons, its armour, and jewellery."""
    out = []
    main, off, two = build_weapon_classes(build)
    weapons = main + off + two
    if weapons:
        r = one_regex(data, "Weapons: " + ", ".join(weapons), weapons, [], _stats_for(build, weapons, True))
        if r:
            out.append(r)
    parts = defence_parts(build["armour"])
    title = "Armour"
    if build["armour"]:
        title += ": " + " or ".join(" / ".join(DEFENCE_NAME[t] for t in a.split("_")) for a in build["armour"])
    r = one_regex(data, title, ARMOUR, parts, _stats_for(build, ARMOUR))
    if r:
        out.append(r)
    r = one_regex(data, "Jewellery: amulets, rings, belts", JEWELLERY, [], _stats_for(build, JEWELLERY))
    if r:
        out.append(r)
    return out


# ------------------------------------------------------------------ poe2filter.com presets
# What the Presets tab offers (December 2026). Its class choice sets "Leveling Weapons & Off Hands"
# and "Leveling Armour" to that class's usual gear, and the campaign presets hide the rest, so a
# build using other weapons should change those two.
SITE_CLASSES = ["Warrior", "Duelist", "Mercenary", "Huntress", "Ranger", "Shadow", "Monk", "Witch",
                "Sorceress", "Druid"]
SITE_WEAPONS = ["Bows", "Quivers", "Crossbows", "One Hand Maces", "Tower Shields", "Crest Shields",
                "One Hand Swords", "Targes", "Two Hand Swords", "Daggers", "Traps", "Quarterstaves", "Sceptres",
                "Spears", "Bucklers", "Talismans", "Staves", "Two Hand Maces", "Wands", "Foci"]
SITE_ARMOUR = {"ar": "Arm", "ev": "Eva", "es": "ES", "ar_ev": "Arm/Eva", "ar_es": "Arm/ES", "ev_es": "Eva/ES"}
SITE_STAGES = [(95, "Very Late Endgame"), (90, "Late Endgame"), (80, "Early Endgame"), (70, "Progressing Maps"),
               (55, "Late Campaign"), (1, "Early Campaign")]


def presets(build, level=0):
    """What to pick on poe2filter.com's Presets tab for this build."""
    cls = next((c for c in SITE_CLASSES if c.lower() in build["classes"]), "")
    main, off, two = build_weapon_classes(build)
    until = {}
    for c, act in build["weapons"] + build["offhands"]:
        for g in game_classes([c]):
            until[g] = max(until.get(g, 0), act) if act and until.get(g, act) else 0
    weapons, missing = [], []
    for c in main + off + two:
        (weapons if c in SITE_WEAPONS else missing).append(c)
    shown = ["%s (until Act %d)" % (c, until[c]) if until.get(c) else c for c in weapons]
    armour = [SITE_ARMOUR[a] for a in build["armour"] if a in SITE_ARMOUR]
    stage = next((name for lv, name in SITE_STAGES if level >= lv), "") if level else ""
    return {"class": cls, "weapons": weapons, "weapons_shown": shown, "missing": missing,
            "armour": armour, "stage": stage}


def preset_lines(build, level=0):
    """The Presets tab picks as plain lines (for the rules file and the window)."""
    p = presets(build, level)
    out = []
    if p["stage"]:
        out.append("Where you are: %s (you're level %d)" % (p["stage"], level))
    if p["class"]:
        out.append("Select your class: " + p["class"])
    out.append("Leveling Weapons & Off Hands: " + (", ".join(p["weapons_shown"]) or
                                                   "keep the class's pick (this build's weapons aren't known)"))
    if p["missing"]:
        out.append("(Not in its list: %s. The rules above still show them.)" % ", ".join(p["missing"]))
    out.append("Leveling Armour: " + (", ".join(p["armour"]) or
                                      "keep the class's pick (this build takes any armour type)"))
    return out


# ------------------------------------------------------------------ poe2filter.com rules
# The styles of the hand-made files (FilterBlade's Mythic colours)
def _style(size, text, border, back, sound, effect, icon):
    lines = ["\tSetFontSize %d" % size, "\tSetTextColor %s" % text]
    if border:
        lines.append("\tSetBorderColor %s" % border)
    lines.append("\tSetBackgroundColor %s" % back)
    if sound:
        lines.append("\tPlayAlertSound %s" % sound)
    if effect:
        lines.append("\tPlayEffect %s" % effect)
    lines.append("\tMinimapIcon %s" % icon)
    return lines


DARK = "20 20 0 255"
ORANGE, PURPLE, BLUE, CYAN = "255 128 0 255", "163 53 238 255", "0 112 221 255", "0 204 255 255"


def best(shape):
    return _style(45, ORANGE, ORANGE, DARK, "1 300", "Orange", "0 Orange " + shape)


def good(shape):
    return _style(45, PURPLE, PURPLE, DARK, None, "Purple Temp", "1 Purple " + shape)


def okay(shape):
    return _style(42, BLUE, BLUE, DARK, None, None, "2 Blue " + shape)


UNIQUE = _style(45, CYAN, CYAN, DARK, "3 300", "Cyan", "0 Cyan Star")


def _q(names):
    return " ".join('"%s"' % n for n in names)


def _block(conds, style, comment=None):
    out = ["# " + c for c in (comment or [])]
    return out + ["Show"] + ["\t" + c for c in conds] + style + [""]


def _section(n, title):
    return ["#" + "-" * 69, "# %d. %s" % (n, title), "#" + "-" * 69, ""]


def crafting_bases(cls, n=3):
    """The highest-level bases of a class (the endgame crafting bases), unique-only ones left out."""
    items = [it for it in P.names()["item"].values() if it["class"] == cls and not it["unique_only"]]
    items.sort(key=lambda it: (-it["level"], it["name"]))
    out = []
    for it in items:
        if it["name"] not in out:
            out.append(it["name"])
        if len(out) == n:
            break
    return out


def _defence_conds(armour):
    """Filter conditions for the build's armour types: one list per block set."""
    keys = {"ar": "BaseArmour", "ev": "BaseEvasion", "es": "BaseEnergyShield"}
    sets = [set(a.split("_")) for a in armour if a]
    if not sets:
        return [[]]
    union, common = set().union(*sets), set.intersection(*sets)
    if common:
        return [["%s > 0" % keys[t] for t in ("ar", "ev", "es") if t in common] +
                ["%s 0" % keys[t] for t in ("ar", "ev", "es") if t not in union]]
    return [["%s > 0" % keys[t] if t in s else "%s 0" % keys[t] for t in ("ar", "ev", "es")] for s in sets]


def _unique_rules(build):
    by_base, by_class, notes_b, notes_c = [], [], [], []
    known = P.names()["by_name"]
    for name, base, _why in build["uniques"]:
        if base and base.lower() in known:
            if base not in by_base:
                by_base.append(base)
            notes_b.append("%s (%s)" % (name, base))
        else:
            cls = "Jewels" if base == "Jewel" else base
            for c in game_classes([cls]) if cls else []:
                if c in ALL_CLASSES and c not in by_class:
                    by_class.append(c)
            notes_c.append(name)
    out = []
    if by_base:
        out += _block(["Rarity Unique", "BaseType == " + _q(by_base)], UNIQUE, _wrap(", ".join(notes_b)))
    if by_class:
        out += _block(["Rarity Unique", "Class == " + _q(by_class)], UNIQUE,
                      _wrap("Base not known for: %s. Any unique of these types shows." % ", ".join(notes_c)))
    return out


def _wrap(text, width=68):
    lines, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + ([cur] if cur else [])


def filter_rules(data, build, today=None):
    """The build's rules for poe2filter.com, as text (Windows line ends are added when saved)."""
    today = today or datetime.date.today()
    name = build["name"]
    main, off, two = build_weapon_classes(build)
    armour = [a for a in build["armour"] if a]
    out = ["#" + "=" * 69, "# %s - build rules for poe2filter.com" % name.upper(),
           "# Paste into: Custom Rules tab > Free-text Rules > \"Insert At Top\""]
    if build.get("guide"):
        out.append("# Build: " + build["guide"])
    out += ["# Made by Exile Build Buddy on %s from the build's weapon types, armour" % today.strftime("%d %b %Y"),
            "# type and uniques. Base names from Path of Building's data.",
            "# Mythic colours (FilterBlade's Mythic style):",
            "#   ORANGE = best gear for this build (beam + sound)",
            "#   PURPLE = good gear for this build (short beam)",
            "#   BLUE   = okay gear for this build",
            "#   CYAN   = uniques it uses",
            "# There are no Hide rules here, so this block can never hide a drop.",
            "# Filters cannot read a unique's name, only its base type. A cyan unique",
            "# means \"could be the one you want\", not \"is\".",
            "#",
            "# These rules only add highlights. On the Presets tab, also set:"]
    out += ["#   " + line for line in preset_lines(build) if not line.startswith("Where")]
    out += ["# (A class picks its usual weapons and armour, and the campaign presets",
            "# hide the rest, so change those two if they differ.)",
            "#" + "=" * 69, ""]
    n = 0
    uniq = _unique_rules(build)
    if uniq:
        n += 1
        out += _section(n, "UNIQUES") + uniq
    if main:
        n += 1
        out += _section(n, "WEAPONS: " + ", ".join(main).upper())
        cl = "Class == " + _q(main)
        out += _block(["UnidentifiedItemTier >= 3", "Rarity Rare", cl], best("Diamond"),
                      ["High-tier unidentified: always pick up and identify"])
        out += _block(["UnidentifiedItemTier >= 4", "Rarity Magic", cl], best("Diamond"))
        out += _block(["Rarity Rare", cl, "AreaLevel <= 74"], good("Diamond"),
                      ["Any rare one through the campaign and early maps"])
        out += _block(["Rarity Magic", cl, "AreaLevel <= 64"], okay("Diamond"), ["Magic ones in the campaign"])
        bases = [b for c in main for b in crafting_bases(c)]
        if bases:
            out += _block(["ItemLevel >= 80", "Rarity Normal", "BaseType == " + _q(bases)], good("Diamond"),
                          ["Endgame crafting bases: the highest-level bases of these types"])
    second = off + two
    if second:
        n += 1
        out += _section(n, "OFF-HAND AND SECOND WEAPON: " + ", ".join(second).upper())
        cl = "Class == " + _q(second)
        out += _block(["UnidentifiedItemTier >= 3", "Rarity Rare", cl], good("Triangle"))
        out += _block(["Rarity Rare", cl, "AreaLevel <= 74"], okay("Triangle"),
                      ["Any rare one through the campaign and early maps"])
        bases = [b for c in off for b in crafting_bases(c, 2)]
        if bases:
            out += _block(["ItemLevel >= 80", "Rarity Normal", "BaseType == " + _q(bases)], good("Triangle"),
                          ["Endgame crafting bases"])
    n += 1
    kinds = " OR ".join(" / ".join(DEFENCE_NAME[t] for t in a.split("_")) for a in armour) or "ANY TYPE"
    out += _section(n, "ARMOUR: " + kinds.upper())
    cl = 'Class == "Body Armours" "Helmets" "Gloves" "Boots"'
    for conds in _defence_conds(armour):
        out += _block(["UnidentifiedItemTier >= 4", "Rarity Rare", cl] + conds, best("Square"))
        out += _block(["UnidentifiedItemTier >= 5", "Rarity Magic", cl] + conds, good("Square"))
        out += _block(["UnidentifiedItemTier >= 3", "Rarity Rare", cl] + conds, good("Square"))
        out += _block(["Rarity Rare", cl] + conds + ["AreaLevel <= 74"], okay("Square"),
                      ["Any rare piece through the campaign and early maps"])
    n += 1
    out += _section(n, "JEWELLERY")
    cl = 'Class == "Amulets" "Rings" "Belts"'
    out += _block(["UnidentifiedItemTier >= 4", "Rarity Rare", cl], best("Circle"))
    out += _block(["UnidentifiedItemTier >= 3", "Rarity Rare", cl], good("Circle"))
    out += _block(["Rarity Rare", cl, "AreaLevel <= 74"], okay("Circle"),
                  ["Any rare jewellery through the campaign and early maps"])
    n += 1
    out += _section(n, "JEWELS")
    out += _block(["Rarity Rare", 'Class == "Jewels"'], good("Hexagon"))
    n += 1
    out += _section(n, "HIGH-LEVEL UNCUT GEMS")
    out += _block(["GemLevel >= 19", 'BaseType "Uncut Skill Gem" "Uncut Spirit Gem"'],
                  _style(45, ORANGE, ORANGE, DARK, "1 300", "Orange", "0 Orange Cross"))
    end = " END OF %s RULES " % name.upper()
    out.append("#" + "=" * max(3, (69 - len(end)) // 2) + end + "=" * max(3, 69 - len(end) - (69 - len(end)) // 2))
    return "\n".join(out) + "\n"


def rules_file_name(build):
    safe = re.sub(r"[^A-Za-z0-9]+", "_", build["name"]).strip("_") or build["id"]
    return safe + "_poe2filter_rules_mythic.txt"
