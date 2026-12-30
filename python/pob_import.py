"""Exile Build Buddy - add a build from a Path of Building (PoE2) code, a share link, or Maxroll.

A PoB code is the build's XML, zlib-compressed and written in URL-safe base64. Share links
(pobb.in, poe.ninja, Maxroll PoB links, pob.codes, poe2db, pastebin) are downloaded from the
same addresses Path of Building itself uses. Maxroll guides and their planner aren't PoB:
their planner data is read from planners.maxroll.gg (the same data the planner page loads),
with gem and stat names from game_names.txt. Nothing here touches the game.

What a build gets from PoB:
  * class and ascendancy (so a character of that class picks it), and a name
  * one skill stage per PoB skill set (its title says when it starts, or you set it)
  * each skill with its supports (supports have skill ids that start with "Support")
  * uniques the build wears, its armour type and weapon types
  * stat weights for the item checker: the stats on the build's own items, valued like
    the guides' builds value them
Imported builds are kept in buddy_saves\\my_builds.txt, so updating the buddy keeps them.
"""
import base64
import datetime
import json
import os
import sys
import re
import statistics
import xml.etree.ElementTree as ET
import zlib

import buddy_core as C

MAXROLL_API = "https://planners.maxroll.gg/profiles/poe2/%s"
SITES = [  # (name, link pattern, where to download it, what it is). PoB's own list, plus Maxroll's planner
    ("Maxroll", r"maxroll\.gg/poe2/planner/([A-Za-z0-9]+)", MAXROLL_API, "maxroll"),
    ("Maxroll", r"maxroll\.gg/poe2/build-guides/([\w-]+)", "https://maxroll.gg/poe2/build-guides/%s", "guide"),
    ("Maxroll", r"maxroll\.gg/poe2/pob/([\w-]+)", "https://maxroll.gg/poe2/api/pob/%s", "pob"),
    ("pobb.in", r"pobb\.in/([\w-]+)", "https://pobb.in/pob/%s", "pob"),
    ("poe.ninja", r"poe2?\.ninja/(?:poe2/)?pob/([\w-]+)", "https://poe.ninja/poe2/pob/raw/%s", "pob"),
    ("pob.codes", r"pob\.codes/b/([\w-]+)", "https://api.pob.codes/%s/raw", "pob"),
    ("poe2db", r"poe2db\.tw/pob/([\w-]+)", "https://poe2db.tw/pob/%s/raw", "pob"),
    ("Pastebin", r"pastebin\.com/(?:raw/)?(\w+)", "https://pastebin.com/raw/%s", "pob"),
]
# Maxroll and the game name ascendancies by an id ("Monk3"); the class is the id's letters
ASCENDANCIES = {
    "Ranger1": "Deadeye", "Ranger3": "Pathfinder", "Huntress1": "Amazon", "Huntress2": "Spirit Walker",
    "Huntress3": "Ritualist", "Warrior1": "Titan", "Warrior2": "Warbringer", "Warrior3": "Smith of Kitava",
    "Duelist1": "Master at Arms", "Duelist2": "Knight", "Mercenary1": "Tactician", "Mercenary2": "Witchhunter",
    "Mercenary3": "Gemling Legionnaire", "Druid1": "Oracle", "Druid2": "Shaman", "Witch1": "Infernalist",
    "Witch2": "Blood Mage", "Witch3": "Lich", "Witch3b": "Abyssal Lich", "Sorceress1": "Stormweaver",
    "Sorceress2": "Chronomancer", "Sorceress3": "Disciple of Varashta", "Shadow1": "Assassin",
    "Shadow2": "Infiltrator", "Monk1": "Martial Artist", "Monk2": "Invoker", "Monk3": "Acolyte of Chayula"}
MAXROLL_SLOTS = {"Weapon": "weapons", "Offhand": "offhands", "Weapon2": "weapon2", "Offhand2": "weapon2"}
MAXROLL_ARMOUR = ("BodyArmour", "Helm", "Gloves", "Boots")

# last word of a weapon base -> the item class the game shows on Ctrl+C
WEAPON_WORDS = {
    "Bows": "Bow Greatbow Shortbow Warbow",
    "Crossbows": "Crossbow Cannon Instrument",
    "Quarterstaves": "Quarterstaff", "Spears": "Spear", "Claws": "Claw", "Flails": "Flail",
    "Foci": "Focus", "Quivers": "Quiver", "Sceptres": "Sceptre", "Staves": "Staff Oar",
    "Talismans": "Talisman", "Wands": "Wand Fork", "Bucklers": "Buckler",
    "Tower Shields": "Shield Defender Fortress", "Targes": "Targe", "Crest Shields": "Crest", "Traps": "Trap",
    "One Hand Axes": "Axe Cleaver Hatchet", "Two Hand Axes": "Glaive Greataxe Halberd",
    "Daggers": "Breaker Cinquedea Dagger Dirk Knife Kris Piercer Shank",
    "One Hand Maces": "Club Forgehammer Hammer Mace Pick Star Warpick",
    "Two Hand Maces": "Greatclub Greathammer Greatmace Maul Sledge",
    "One Hand Swords": "Broadsword Cutlass Falchion Kopis Machete Messer Sabre Scimitar Shortsword",
    "Two Hand Swords": "Claymore Flamberge Greatsword Keyblade Khanda Longsword Montante",
}
WORD_CLASS = {w: cls for cls, words in WEAPON_WORDS.items() for w in words.split()}
ARMOUR_PIECES = ("Body Armour", "Helmet", "Gloves", "Boots")
# PoB's own item lines ("Item Level: 82", "Armour: 412"...), not modifiers
ITEM_INFO = re.compile(r"^(Rarity|Unique ID|Item Level|Quality|LevelReq|Level Req|Sockets|Rune|Implicits|"
                       r"Prefix|Suffix|Crafted|Base Type Id|Charm Slots|Spirit|Armour|Evasion|Energy Shield|"
                       r"Runic Ward|League|Unreleased|Selected Variant|Variant|Has Alt Variant|Catalyst|"
                       r"CatalystQuality|Talisman Tier|Requires|Radius|Limited to)\s*:|"
                       r"^(Corrupted|Mirrored|Unidentified|Sanctified)$", re.I)
SLOT_WORDS = {"weapon 1": "weapon", "weapon 2": "off hand", "weapon 1 swap": "weapon set 2",
              "weapon 2 swap": "weapon set 2 off hand", "body armour": "body armour"}
DEFENCE_KEYS = {"ar": ("armour", "def_ar"), "ev": ("evasion", "def_ev"), "es": ("es", "es_pct", "def_es")}
WHEN_RE = re.compile(r"^(start|endgame|level \d+|act \d+|skip)$")


class ImportError_(Exception):
    """Something the person should be told in plain words."""


# ------------------------------------------------------------ getting the code
def find_link(text):
    """(site name, download address, kind) if text is a link the buddy can read, else None.
    kind: "pob" (a PoB code), "maxroll" (Maxroll planner data) or "guide" (a Maxroll guide page)."""
    t = text.strip()
    for name, pattern, raw, kind in SITES:
        m = re.search(pattern, t)          # a code never contains '.', so this is a link
        if m:
            return name, raw % m.group(1), kind
    return None


def fetch(url, timeout=20):
    """Download one build (only ever from the sites above)."""
    import urllib.request
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Exile Build Buddy",
               "Accept": "application/json, text/plain, text/html, */*"}
    if "maxroll.gg" in url:                 # the planner page asks for its data the same way
        headers.update({"Referer": "https://maxroll.gg/", "Origin": "https://maxroll.gg"})
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def read_link(link, get=None):
    """Download and read a build from a link find_link() recognised. get(url) downloads."""
    get = get or fetch
    site, url, kind = link
    if kind == "maxroll":
        return read_maxroll(get(url))
    if kind == "guide":
        ids = planner_ids(get(url))
        if not ids:
            raise ImportError_("Couldn't find the planner in that Maxroll guide. On the guide, click the small "
                               "arrow box above its gear (\"Open in the planner\") and paste that link instead.")
        return read_maxroll(get(MAXROLL_API % ids[0]))
    return read(decode(code_from(get(url))))


def planner_ids(html):
    """Maxroll planner ids mentioned in a guide page, in order."""
    found = []
    for pattern in (r"poe2/planner/([A-Za-z0-9]{6,12})\b", r"profiles/poe2/([A-Za-z0-9]{6,12})\b",
                    r'"plannerId"\s*:\s*"([A-Za-z0-9]{6,12})"', r'data-planner(?:-id)?=["\']([A-Za-z0-9]{6,12})'):
        for m in re.findall(pattern, html or ""):
            if m not in found:
                found.append(m)
    return found


def code_from(body):
    """A downloaded PoB code; some sites wrap it in JSON."""
    t = (body or "").strip()
    if t.startswith("{"):
        try:
            obj = json.loads(t)
        except ValueError:
            return t
        best = ""
        stack = [obj]
        while stack:
            o = stack.pop()
            if isinstance(o, dict):
                stack.extend(o.values())
            elif isinstance(o, list):
                stack.extend(o)
            elif isinstance(o, str) and len(o) > len(best) and re.fullmatch(r"[A-Za-z0-9+/_=-]{40,}", o):
                best = o
        return best or t
    return t


def decode(code):
    """PoB code -> build XML text."""
    s = re.sub(r"\s+", "", code or "")
    if s.startswith("<"):                       # already XML (a saved PoB file pasted in)
        return code
    if not s or not re.fullmatch(r"[A-Za-z0-9+/_=-]+", s):
        raise ImportError_("That doesn't look like a Path of Building code or link.")
    raw = base64.urlsafe_b64decode(s.replace("+", "-").replace("/", "_") + "=" * (-len(s) % 4))
    for wbits in (15, -15, 47):                 # zlib, raw deflate, either with a gzip header
        try:
            return zlib.decompress(raw, wbits).decode("utf-8", "replace")
        except zlib.error:
            pass
    raise ImportError_("That code didn't unpack. Copy it again from Path of Building "
                       "(Import/Export Build > Generate > Copy).")


# ------------------------------------------------------------ reading the build
def _clean_title(t):
    t = re.sub(r"\{[^}]*\}", "", t or "")      # loadout link ids like {1}
    t = re.sub(r"\^(x[0-9A-Fa-f]{6}|\d)", "", t)  # PoB colour codes
    return " ".join(t.split())


def guess_when(title, index, count):
    """When a skill set starts, from its title ('Act 3', 'Level 30', 'Endgame'...).
    '' when the title doesn't say (the person fills it in)."""
    t = (title or "").lower()
    if re.search(r"min\s*-?\s*max|\bbis\b|best in slot|late endgame", t):
        return "level 90"                      # the finished build: after the endgame setup
    if re.search(r"end\s*game|\bmap(s|ping)?\b|\bt\d+\b|tier|atlas|pinnacle|boss(ing)?\b|uber|red maps", t):
        return "endgame"
    if "interlude" in t:
        return "act 5"
    m = re.search(r"\b(?:lvl|level|lv|lev)\.?\s*(\d+)", t) or re.match(r"^\s*(\d+)\s*(?:\+|-|$|\s)", t)
    if m and 1 <= int(m.group(1)) <= 100:
        return "start" if int(m.group(1)) <= 1 else "level %d" % int(m.group(1))
    m = re.search(r"\bact\s*(\d+)\b|\ba(\d)\b", t)
    if m:
        n = int(m.group(1) or m.group(2))
        return "start" if n <= 1 else "act %d" % n
    if index == 0:
        return "start"
    if index == count - 1 and count > 1 and re.search(r"final|late|end|max|full|done|finished", t):
        return "endgame"
    return ""


def _is_support(gem):
    sid, gid = gem.get("skillId") or "", gem.get("gemId") or ""
    return bool(re.match(r"Support[A-Z]", sid)) or "/SupportGem" in gid


def _gem_name(gem):
    return " ".join((gem.get("nameSpec") or "").replace("|", "/").split())


def _items(root):
    """{item id: (rarity, name, base, text lines)} for the Items section."""
    out = {}
    items = root.find("Items")
    if items is None:
        return out
    for it in items.iter("Item"):
        text = "".join(it.itertext())
        lines = [ln.strip() for ln in text.replace("\r", "").split("\n") if ln.strip()]
        if not lines or not lines[0].lower().startswith("rarity:"):
            continue
        rarity = lines[0].split(":", 1)[1].strip().upper()
        if rarity in ("RARE", "UNIQUE") and len(lines) > 2:
            name, base = lines[1], lines[2]
        else:
            name = base = lines[1] if len(lines) > 1 else ""
        out[it.get("id")] = (rarity, name, base, lines)
    return out


def _item_sets(root):
    """[(title, {slot name: item id})] in PoB's order."""
    items = root.find("Items")
    sets = []
    if items is None:
        return sets
    for s in items.iter("ItemSet"):
        slots = {sl.get("name"): sl.get("itemId") for sl in s.iter("Slot")
                 if sl.get("itemId") and sl.get("itemId") != "0"}
        sets.append((_clean_title(s.get("title")) or "Default", slots))
    if not sets:                                # older layout: slots straight under Items
        slots = {sl.get("name"): sl.get("itemId") for sl in items.findall("Slot")
                 if sl.get("itemId") and sl.get("itemId") != "0"}
        sets.append(("Default", slots))
    return sets


def weapon_class(base):
    """Item class for a weapon base name ('Chiming Staff' -> 'Staves'); '' if unknown."""
    b = re.sub(r"\s+of\s+.*$", "", base or "").strip()      # magic suffix
    known = names()["by_name"].get(b.lower())
    if known:
        return known
    words = b.split()
    return WORD_CLASS.get(words[-1], "") if words else ""


def _mid(m):
    a, b = m.group(1), m.group(2)
    mid = (float(a) + float(b)) / 2
    return ("%d" % round(mid + 1e-9)) if "." not in a + b else ("%g" % mid)


def mod_lines(lines):
    """An item's modifier lines, in the game's wording (PoB's {tags} and ranges removed)."""
    out = []
    for ln in lines[1:]:
        if ITEM_INFO.match(ln):
            continue
        ln = re.sub(r"\{[^}]*\}", "", ln).strip()
        # "(60-80)" -> the middle of the range, as the item checker reads copied items
        ln = re.sub(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)", _mid, ln)
        if ln and re.search(r"\d", ln):
            out.append(ln)
    return out


def read(xml_text):
    """Read what the buddy needs from PoB's XML. Raises ImportError_ with a plain message."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        raise ImportError_("The build didn't read as a Path of Building build.")
    if root.tag == "PathOfBuilding":
        raise ImportError_("That's a Path of Exile 1 build. This buddy is for Path of Exile 2.")
    build = root.find("Build") if root.tag != "Build" else root
    if build is None:
        raise ImportError_("There's no build in that code.")
    info = {"class": build.get("className") or "", "ascendancy": build.get("ascendClassName") or "",
            "level": int(build.get("level") or 0) if (build.get("level") or "").isdigit() else 0,
            "sets": [], "uniques": [], "armour": [], "weapons": [], "offhands": [], "weapon2": [],
            "mods": [], "main_skill": ""}
    if info["ascendancy"] in ("None", "nil"):
        info["ascendancy"] = ""
    # skills: one stage per skill set
    skills = root.find("Skills")
    if skills is not None:
        sets = skills.findall("SkillSet")
        if not sets and skills.findall("Skill"):      # old layout: one set
            sets = [skills]
        main_group = int(build.get("mainSocketGroup") or 0) if (build.get("mainSocketGroup") or "").isdigit() else 0
        active = skills.get("activeSkillSet")
        for n, s in enumerate(sets):
            title = _clean_title(s.get("title")) or ("Default" if len(sets) == 1 else "Set %d" % (n + 1))
            entries = []
            for gi, grp in enumerate(s.findall("Skill"), 1):
                if grp.get("removed") == "true" or grp.get("enabled") == "false":
                    continue
                gems = [g.attrib for g in grp.findall("Gem") if g.get("enabled", "true") != "false"]
                gems = [g for g in gems if _gem_name(g)]
                if not gems:
                    continue
                has_ids = any(g.get("skillId") or g.get("gemId") for g in gems)
                if has_ids:
                    actives = [g for g in gems if not _is_support(g)]
                    sups = [_gem_name(g) for g in gems if _is_support(g)]
                else:                                  # names only: first is the skill
                    actives, sups = gems[:1], [_gem_name(g) for g in gems[1:]]
                source = grp.get("source") or ""
                if not actives or (source and not sups):
                    continue                           # item-granted skills nobody set up
                tag = _clean_title(grp.get("label") or "")
                if not tag and grp.get("set1") == "false" and grp.get("set2") == "true":
                    tag = "weapon set 2"
                if source and not tag:
                    tag = "from gear"
                for k, g in enumerate(actives):
                    entries.append({"name": _gem_name(g), "supports": sups if k == 0 else [], "tag": tag})
                if (s.get("id") == active or len(sets) == 1) and gi == main_group and not info["main_skill"]:
                    info["main_skill"] = _gem_name(actives[0])
            merged, seen = [], {}
            for e in entries:                          # the same skill twice: one line, all supports
                key = e["name"].lower()
                if key in seen:
                    old = seen[key]
                    old["supports"] += [x for x in e["supports"] if x not in old["supports"]]
                else:
                    seen[key] = e
                    merged.append(e)
            if merged:
                info["sets"].append({"title": title, "skills": merged})
    if not info["main_skill"] and info["sets"]:
        info["main_skill"] = info["sets"][-1]["skills"][0]["name"]
    # items: uniques, armour type, weapons, and the mods the build's items carry
    items = _items(root)
    sets = _item_sets(root)
    seen_u = {}
    for title, slots in sets:
        for slot, iid in slots.items():
            it = items.get(iid)
            if not it:
                continue
            rarity, name, base, lines = it
            where = SLOT_WORDS.get(slot.lower()) or re.sub(r"\s+\d+$", "", slot.lower())
            if rarity == "UNIQUE" and name not in seen_u and len(seen_u) < 12:
                seen_u[name] = (name, base, where + ((" (%s)" % title) if len(sets) > 1 else ""))
            elif rarity != "UNIQUE":
                info["mods"] += mod_lines(lines)
    info["uniques"] = list(seen_u.values())
    if not info["mods"]:                       # all uniques: their mods are still a hint
        for title, slots in sets:
            for iid in slots.values():
                if iid in items:
                    info["mods"] += mod_lines(items[iid][3])
    if sets:
        title, slots = sets[-1]                # the last set is usually the finished build
        kinds = set()
        for piece in ARMOUR_PIECES:
            it = items.get(slots.get(piece))
            if not it:
                continue
            have = {k for k, label in (("ar", "Armour:"), ("ev", "Evasion:"), ("es", "Energy Shield:"))
                    if any(ln.startswith(label) for ln in it[3])}
            if have:
                kinds.add("_".join(k for k in ("ar", "ev", "es") if k in have))
        info["armour"] = sorted(kinds)
        for slot, key in (("Weapon 1", "weapons"), ("Weapon 2", "offhands"),
                          ("Weapon 1 Swap", "weapon2"), ("Weapon 2 Swap", "weapon2")):
            for _t, sl in sets:
                cls = weapon_class(items[sl[slot]][2]) if sl.get(slot) in items else ""
                if cls and cls not in info[key]:
                    info[key].append(cls)
    return info


# ------------------------------------------------------------ Maxroll's planner
_NAMES = {}


def names():
    """Gem names, stat ids and item folders from game_names.txt (made from Path of Building's data)."""
    if not _NAMES:
        _NAMES.update({"gem": {}, "stat": {}, "base": [], "item": {}, "rolls": {}, "by_name": {},
                       "base_info": {}, "unique": {}, "unique_on": {}})
        here = os.path.dirname(os.path.abspath(__file__))
        for folder in (here, getattr(sys, "_MEIPASS", ""), os.path.dirname(sys.executable)):
            path = os.path.join(folder, "game_names.txt")
            if folder and os.path.isfile(path):
                with open(path, encoding="utf-8-sig") as f:
                    for line in f:
                        if "=" not in line or line.startswith("#"):
                            continue
                        kind, value = [x.strip() for x in line.split("=", 1)]
                        parts = [x.strip() for x in value.split("|")]
                        if kind == "gem":
                            _NAMES["gem"][parts[0]] = (parts[1], len(parts) > 2 and parts[2] == "S")
                        elif kind == "stat":
                            _NAMES["stat"][parts[0]] = parts[1]
                        elif kind == "base":
                            _NAMES["base"].append((parts[0].lower(), parts[1]))
                        elif kind == "item" and len(parts) >= 6:
                            _NAMES["item"][parts[0].lower()] = {
                                "name": parts[1], "class": parts[2], "level": int(parts[3] or 1),
                                "defence": parts[4], "unique_only": parts[5] == "u"}
                            _NAMES["by_name"].setdefault(parts[1].lower(), parts[2])
                            _NAMES["base_info"].setdefault(parts[1].lower(), _NAMES["item"][parts[0].lower()])
                        elif kind == "unique" and len(parts) >= 2:
                            _NAMES["unique"][parts[0].lower()] = parts[1]
                            _NAMES["unique_on"].setdefault(parts[1].lower(), []).append(parts[0])
                        elif kind == "rolls":
                            _NAMES["rolls"][parts[0]] = {c.strip() for c in parts[1].split(",") if c.strip()}
                _NAMES["base"].sort(key=lambda kv: -len(kv[0]))     # longest folder first
                break
    return _NAMES


def gem_name(gem_id):
    """('Concentrated Area', True) for 'Metadata/Items/Gems/SupportGemConcentratedEffect'. A gem the
    table doesn't know (newer than it) gets a name made from its id."""
    last = (gem_id or "").rsplit("/", 1)[-1]
    known = names()["gem"].get(last)
    if known:
        return known
    support = last.startswith("SupportGem")
    words = re.sub(r"^(SkillGem|SupportGem)(Ascendancy)?", "", last)
    m = re.match(r"(.*?)(Two|Three|Four)?$", words)
    name = " ".join(re.findall(r"[A-Z][a-z']*|[0-9]+", m.group(1)))
    if m.group(2):
        name += " " + {"Two": "II", "Three": "III", "Four": "IV"}[m.group(2)]
    return name or last, support


def base_name(base_path):
    """'Recurve Bow' for 'Metadata/Items/Weapons/TwoHandWeapons/Bows/FourBow4'; '' if unknown."""
    return (names()["item"].get((base_path or "").lower()) or {}).get("name", "")


def item_class(base_path):
    """'Bows' for 'Metadata/Items/Weapons/TwoHandWeapons/Bows/FourBow3'; '' if unknown."""
    b = (base_path or "").lower()
    for prefix, cls in names()["base"]:
        if b.startswith(prefix):
            return cls
    return ""


def defence_of(base_path):
    """Armour type from an armour base id: FourBodyDex10 -> 'ev', FourHelmetStrInt2 -> 'ar_es'."""
    m = re.search(r"Four(?:Body|Helmet|Gloves|Boots)(StrDex|StrInt|DexInt|Str|Dex|Int)", base_path or "")
    if not m:
        return ""
    return {"Str": "ar", "Dex": "ev", "Int": "es", "StrDex": "ar_ev", "StrInt": "ar_es", "DexInt": "ev_es"}[m.group(1)]


def _lexical_text(node):
    if isinstance(node, dict):
        if node.get("type") == "text" or "embedType" in node:
            return node.get("text", "")
        return "".join(_lexical_text(c) for c in node.get("children", []))
    return ""


def rotations(notes):
    """'Clear: Poisonburst Arrow x5 (until Plague Bearer is at 100%) > Plague Bearer (use active at 100%)'
    lines from the rotations in a Maxroll planner's skill notes."""
    out = []

    def walk(node):
        if not isinstance(node, dict):
            return
        if node.get("type") == "rotation-container":
            title, steps = "", []
            for c in node.get("children", []):
                if c.get("type") == "rotation-title":
                    title = _lexical_text(c).strip()
                elif c.get("type") == "rotation":
                    d = c.get("data") or {}
                    steps += [(e.get("entity", {}).get("name", ""), (e.get("hint") or "").strip())
                              for e in (d.get("opener") or []) + (d.get("loop") or [])]
            groups = []
            for name, hint in steps:
                if not name:
                    continue
                if groups and groups[-1][0] == name and not hint:
                    groups[-1][1] += 1
                else:
                    groups.append([name, 1, hint])
            if groups:
                text = " > ".join(n + (" x%d" % k if k > 1 else "") + (" (%s)" % h.capitalize() if h else "")
                                  for n, k, h in groups)
                out.append(((title.capitalize() + ": ") if title else "") + text)
            return
        for c in node.get("children", []) + ([node["root"]] if "root" in node else []):
            walk(c)

    walk(notes or {})
    return out


def read_maxroll(text):
    """Read a Maxroll planner profile (planners.maxroll.gg JSON) into what read() gives for PoB.
    Each planner variant ("Campaign", "Mapping"...) and each of its skill steps becomes a stage."""
    try:
        top = json.loads(text) if isinstance(text, str) else text
        data = top.get("data")
        data = json.loads(data) if isinstance(data, str) else (data or {})
    except (ValueError, AttributeError):
        raise ImportError_("Maxroll didn't send a planner build (the link may be private or deleted).")
    profiles = data.get("profiles") or []
    if not profiles:
        raise ImportError_("That Maxroll planner has no build in it.")
    asc_id = top.get("class") or profiles[0].get("ascendancy") or ""
    m = re.match(r"([A-Za-z]+?)\d", asc_id)
    info = {"class": m.group(1) if m else "", "ascendancy": ASCENDANCIES.get(asc_id, ""),
            "level": max(int(p.get("level") or 0) for p in profiles), "sets": [], "uniques": [], "armour": [],
            "weapons": [], "offhands": [], "weapon2": [], "mods": [], "found": {}, "main_skill": "",
            "title": " ".join((top.get("name") or "").split()), "source": "Maxroll's planner"}
    items = data.get("items") or {}
    found = info["found"]
    stat_key = names()["stat"]

    def count(stat_id, weight=1):
        key = stat_key.get(stat_id)
        if key:
            found[key] = found.get(key, 0) + weight

    seen_u = {}

    def note_unique(it, where):
        if it.get("rarity") != "unique":
            return
        name = it.get("name")
        if not name:                             # the planner often gives only the base: name it if one unique has it
            fits = names()["unique_on"].get(base_name(it.get("base")).lower(), [])
            name = fits[0] if len(fits) == 1 else ""
        if name and name not in seen_u and len(seen_u) < 12:
            base = base_name(it.get("base")) or item_class(it.get("base")) or \
                ("Jewel" if "/Jewels/" in (it.get("base") or "") else "")
            seen_u[name] = (name, base, where)

    for p in profiles:
        pname = " ".join((p.get("name") or "").split()) or "Build"
        steps = ((p.get("skills") or {}).get("steps")) or []
        rot = rotations((p.get("widgetNotes") or {}).get("skills"))
        for k, step in enumerate(steps):
            sname = " ".join((step.get("name") or "").split())
            title = pname if len(steps) == 1 or not sname or sname == pname else "%s: %s" % (pname, sname)
            entries = []
            for grp in step.get("skills") or []:
                gems = [gem_name(g.get("id")) for g in grp.get("gems") or [] if g.get("id")]
                actives = [n for n, sup in gems if not sup]
                sups = [n for n, sup in gems if sup]
                for i, n in enumerate(actives):
                    entries.append({"name": n, "supports": sups if i == 0 else [], "tag": ""})
            if entries:
                lvl = int(((step.get("buildMetadata") or {}).get("minLevel")) or 0)
                info["sets"].append({"title": title, "skills": entries, "rotation": rot if k == 0 else [],
                                     "when": ("level %d" % lvl) if lvl > 1 else ""})
        equip = (p.get("equipment") or {}).get("variants") or []
        for v in equip:
            for slot, pr in (v.get("priority") or {}).items():
                for o in (pr or {}).get("required", []) + (pr or {}).get("optional", []):
                    count(o.get("id"), 2)            # what the guide says to look for
            for slot, idx in (v.get("items") or {}).items():
                it = items.get(str(idx)) or {}
                for part in (it.get("stats") or {}).values():
                    if isinstance(part, dict):
                        for sid in part:
                            count(sid)
                note_unique(it, slot.lower())
                key = MAXROLL_SLOTS.get(slot)
                cls = item_class(it.get("base"))
                if key and cls and cls not in info[key]:
                    info[key].append(cls)
        for v in ((p.get("passives") or {}).get("variants") or []):
            for idx in (v.get("jewels") or {}).values():
                note_unique(items.get(str(idx)) or {}, "jewel")
    last = ((profiles[-1].get("equipment") or {}).get("variants") or [{}])[-1].get("items") or {}
    info["armour"] = sorted({d for d in (defence_of((items.get(str(last[s])) or {}).get("base"))
                                         for s in MAXROLL_ARMOUR if s in last) if d})
    info["uniques"] = list(seen_u.values())
    names_in = (top.get("search_metadata") or {}).get("skills") or []
    info["main_skill"] = next((e["name"] for s in info["sets"] for e in s["skills"] if e["name"] in names_in),
                              info["sets"][0]["skills"][0]["name"] if info["sets"] else "")
    return info


# ------------------------------------------------------------ build files (the game's Build Planner)
# A .build file is the game's own Build Planner format (JSON): Mobalytics' "Download Build File" gives
# a zip with one per variant, and the game keeps them in Documents\My Games\Path of Exile 2\BuildPlanner.
BUILD_FILE_MAX = 2000000            # bytes per file; real ones are a few KB
BUILD_FILES_MAX = 40
FILE_SLOTS = {"weapon": ("weapons", "weapon"), "offhand": ("offhands", "off hand"),
              "weapon2": ("weapon2", "weapon set 2"), "offhand2": ("weapon2", "weapon set 2 off hand")}
SLOT_NAME = {"helm": "helmet", "bodyarmour": "body armour", "gloves": "gloves", "boots": "boots",
             "amulet": "amulet", "belt": "belt", "ring": "ring", "flask": "flask", "charm": "charm",
             "jewel": "jewel"}
OVERVIEW = re.compile(r"\b(general|overview|summary|notes?|info|guide|all skills|tree only)\b", re.I)


def mobalytics_hint(text):
    """What to do instead, if text is a Mobalytics link (its pages can't be read)."""
    if not re.search(r"mobalytics\.gg", text or "", re.I):
        return ""
    return ("Mobalytics links can't be read. On the build's page, either click Download Build File and "
            "use From a file here (that brings every variant, leveling included), or click Copy Code under "
            "\"Path of Building Code\" and paste that (endgame only).")


def build_file_folder(home=None):
    """Where the game keeps Build Planner files, if it's there (Documents may be in OneDrive)."""
    home = home or os.path.expanduser("~")
    for docs in (os.path.join(home, "Documents"), os.path.join(home, "OneDrive", "Documents")):
        path = os.path.join(docs, "My Games", "Path of Exile 2", "BuildPlanner")
        if os.path.isdir(path):
            return path
    return ""


def build_files_from(paths):
    """[(file name, bytes)] for the .build files and zips of them that you picked. Only reads them."""
    import io
    import zipfile
    out = []
    for path in paths:
        name = os.path.basename(path)
        if os.path.getsize(path) > BUILD_FILE_MAX * 5:
            raise ImportError_("%s is too big to be a build file." % name)
        with open(path, "rb") as f:
            raw = f.read()
        if raw[:2] == b"PK":                       # a zip, as Mobalytics downloads them
            try:
                z = zipfile.ZipFile(io.BytesIO(raw))
            except zipfile.BadZipFile:
                raise ImportError_("%s didn't open as a zip." % name)
            inside = [i for i in z.infolist() if i.filename.lower().endswith(".build") and not i.is_dir()]
            if not inside:
                raise ImportError_("There are no .build files in %s." % name)
            for i in inside:
                with z.open(i) as f:
                    data = f.read(BUILD_FILE_MAX + 1)
                if len(data) <= BUILD_FILE_MAX:
                    out.append((os.path.basename(i.filename), data))
        else:
            out.append((name, raw))
        if len(out) > BUILD_FILES_MAX:
            raise ImportError_("That's more files than one build has. Pick the files of one build.")
    return out


def _variant_names(names):
    """(variant names, build title) from names like 'Act 1 - [1.0.0] Ice Nova Sorceres League'. The game
    cuts names at 40 characters, so the title is the longest ending every file's ending agrees with."""
    splits = [[(n[:m.start()].strip(), n[m.end():].strip()) for m in re.finditer(r"\s+-\s+", n)] for n in names]
    best = ""
    if len(names) > 1 and all(splits):
        for opts in splits:
            for _v, rest in opts:
                if rest and len(rest) > len(best) and all(
                        any(r and (rest.startswith(r) or r.startswith(rest)) for _v2, r in o) for o in splits):
                    best = rest
    variants = []
    for n, opts in zip(names, splits):
        v = n.strip()
        if best:
            v = next(v2 for v2, r in opts if r and (best.startswith(r) or r.startswith(best)))
        elif len(names) == 1 and opts:
            m = re.match(r"^((?:level|lvl|lv|act)\s*\d+\s*-\s*\d+)\s+-\s+(.+)$", n.strip(), re.I)
            v, best = (m.group(1), m.group(2).strip()) if m else opts[0]
        variants.append(v or "Variant")
    return variants, best


def _unlock(entry):
    li = entry.get("level_interval")
    try:
        return int(li[0]) if li else 0
    except (TypeError, ValueError, IndexError):
        return 0


def _gear_base(first_line):
    """(base name, class, defence) for the first line of a planner item ('Runeforged Pious Leggings')."""
    b = re.sub(r"\s+of\s+.*$", "", (first_line or "").strip())
    words = b.split()
    info = names()["base_info"]
    for k in range(len(words)):                 # drop words in front until it's a base the game has
        hit = info.get(" ".join(words[k:]).lower())
        if hit:
            return hit["name"], hit["class"], hit["defence"]
    return b, weapon_class(b), ""


def _slot(inventory_id):
    """(key for weapons or None, slot words) for 'Weapon2', 'Helm1', 'Ring2'..."""
    iid = (inventory_id or "").lower()
    m = re.match(r"^(weapon|offhand)(\d*)$", iid)
    if m:
        key = m.group(1) + ("2" if m.group(2) == "2" else "")
        return FILE_SLOTS[key]
    return None, SLOT_NAME.get(re.sub(r"\d+$", "", iid), re.sub(r"\d+$", "", iid))


def read_build_files(files):
    """Read Build Planner files ([(file name, bytes)]): one stage per file (variant), ordered by how far
    along each one's passive tree is. Gives what read() gives for PoB."""
    builds = []
    for fname, raw in files:
        try:
            d = json.loads(raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw)
        except (ValueError, UnicodeDecodeError):
            raise ImportError_("%s isn't a build file (it didn't read as one)." % fname)
        if not isinstance(d, dict) or not any(k in d for k in ("skills", "inventory_slots", "passives")):
            raise ImportError_("%s isn't a Build Planner file." % fname)
        builds.append(d)
    if not builds:
        raise ImportError_("Pick a .build file, or the zip Mobalytics downloads.")
    links = {" ".join(str(d.get("link") or "").split()) for d in builds} - {""}
    if len(links) > 1:
        raise ImportError_("Those files are from %d different builds. Pick the files of one build." % len(links))
    raw_names = [" ".join(str(d.get("name") or "").split()) or os.path.splitext(f)[0]
                 for d, (f, _r) in zip(builds, files)]
    variants, title = _variant_names(raw_names)
    ascs = [str(d.get("ascendancy") or "") for d in builds]
    asc_id = max(ascs, key=lambda a: (bool(re.search(r"\d", a)), ascs.count(a)))
    m = re.match(r"([A-Za-z]+?)(?=\d|$)", asc_id)
    link = links.pop() if links else ""
    site = "Mobalytics" if "mobalytics" in link else "Maxroll" if "maxroll" in link else ""
    info = {"class": m.group(1).capitalize() if m else "", "ascendancy": ASCENDANCIES.get(asc_id, ""),
            "level": 0, "sets": [], "uniques": [], "armour": [], "weapons": [], "offhands": [], "weapon2": [],
            "mods": [], "main_skill": "", "title": title, "tag": site or "build file", "link": link,
            "source": (site + ("'" if site.endswith("s") else "'s") + " build file") if site else
                      "a Build Planner file",
            "from_file": True}
    order = sorted(range(len(builds)), key=lambda i: (len(builds[i].get("passives") or []), i))
    seen_u, used_titles = {}, set()
    for i in order:
        d, vname = builds[i], variants[i]
        while vname in used_titles:
            vname += " (2)"
        used_titles.add(vname)
        merged, seen = [], {}
        for sk in d.get("skills") or []:
            if not isinstance(sk, dict) or not sk.get("id"):
                continue
            name, _sup = gem_name(sk["id"])
            sups = [gem_name(x.get("id"))[0] for x in sk.get("support_skills") or []
                    if isinstance(x, dict) and x.get("id")]
            key = name.lower()
            if key in seen:
                seen[key]["supports"] += [x for x in sups if x not in seen[key]["supports"]]
                continue
            seen[key] = {"name": name, "supports": sups, "tag": "", "level": _unlock(sk)}
            merged.append(seen[key])
        gear = [g for g in d.get("inventory_slots") or [] if isinstance(g, dict)]
        info["sets"].append({"title": vname, "skills": merged, "passives": len(d.get("passives") or []),
                             "gear": len(gear), "unlock": max([e["level"] for e in merged] or [0])})
        for g in gear:
            key, where = _slot(g.get("inventory_id"))
            uname = " ".join(str(g.get("unique_name") or "").split())
            lines = [ln.strip() for ln in str(g.get("additional_text") or "").split("\n") if ln.strip()]
            if uname:
                base = names()["unique"].get(uname.lower(), "")
                cls = (names()["base_info"].get(base.lower()) or {}).get("class", "")
                if uname.lower() not in seen_u and len(seen_u) < 12:
                    seen_u[uname.lower()] = (uname, base or cls,
                                             where + ((" (%s)" % vname) if len(builds) > 1 else ""))
            elif lines:
                base, cls, _d = _gear_base(lines[0])
            else:
                continue
            if key and cls and cls not in info[key]:
                info[key].append(cls)
    info["uniques"] = list(seen_u.values())
    # the most finished variant with gear decides armour type and the stats the item check values
    geared = [k for k, i in enumerate(order) if builds[i].get("inventory_slots")]
    if geared:
        last = builds[order[geared[-1]]]
        kinds = set()
        for g in last.get("inventory_slots") or []:
            key, where = _slot(g.get("inventory_id"))
            uname = str(g.get("unique_name") or "")
            first, *rest = str(g.get("additional_text") or "").split("\n")
            if where in ("helmet", "body armour", "gloves", "boots"):
                if uname:
                    base = names()["unique"].get(uname.lower(), "")
                    dfc = (names()["base_info"].get(base.lower()) or {}).get("defence", "")
                else:
                    dfc = _gear_base(first)[2]
                if dfc:
                    kinds.add(dfc)
            if not uname and key != "weapon2":   # weapon set 2 often only holds passive points
                info["mods"] += [re.sub(r"^\d+\.\s*", "", ln.strip()) for ln in rest if re.search(r"\d", ln)]
        info["armour"] = sorted(kinds)
    # main skill: one the build's name mentions, else the first skill with the most supports at the end
    everything = [e for s in info["sets"] for e in s["skills"]]
    info["main_skill"] = next((e["name"] for e in everything if e["name"].lower() in title.lower()), "")
    if not info["main_skill"] and info["sets"]:
        last_skills = max(info["sets"], key=lambda s: s["passives"])["skills"]
        if last_skills:
            info["main_skill"] = max(last_skills, key=lambda e: len(e["supports"]))["name"]
    for i, w in enumerate(file_whens(info["sets"])):
        info["sets"][i]["when"] = w
    return info


def file_whens(sets):
    """When each variant starts. The names say most of it ('Level 6', 'Act 2', 'Early Endgame'); an
    overview ('General Guide') is skipped; a second 'start' (an 'Act 1' after 'Level 1 - 5' and
    'Level 6') starts at the level its skills need."""
    whens = []
    for i, s in enumerate(sets):
        w = "skip" if OVERVIEW.search(s["title"]) else guess_when(s["title"], i, len(sets))
        if w == "start" and "start" in whens:
            levels = [int(x.split()[1]) for x in whens if x.startswith("level ")]
            w = "level %d" % max([s.get("unlock") or 0, (max(levels) + 1) if levels else 2, 2])
        whens.append(w)
    return whens


def start_level(when):
    """Roughly the character level a stage starts at."""
    return _when_key(when, 0)[0] if WHEN_RE.match(when) and when != "skip" else 0


# ------------------------------------------------------------ making the buddy's build
def default_name(info):
    if info.get("title"):
        return info["title"] + " (%s)" % info.get("tag", "Maxroll")
    who = info["ascendancy"] or info["class"] or ("Build" if info.get("from_file") else "PoB")
    return ("%s %s" % (who, info["main_skill"])).strip() + (" (build file)" if info.get("from_file") else " (PoB)")


def first_when(info, i):
    """What the form suggests for when set i starts."""
    s = info["sets"][i]
    return s.get("when") or guess_when(s["title"], i, len(info["sets"]))


def guide_weights(data):
    """Each stat's usual weight across the guides' builds (the middle value)."""
    vals = {}
    for b in data.builds.values():
        if b.get("imported"):
            continue
        for k, v in b["weights"].items():
            if v:
                vals.setdefault(k, []).append(v)
    return {k: round(statistics.median(v), 2) for k, v in vals.items()}


def suggest_weights(data, info):
    """Weights for the item checker: the stats found on the build's own items, plus life,
    resistances and movement speed, each valued like the guides value them."""
    usual = guide_weights(data)
    found = dict(info.get("found") or {})          # Maxroll: from the stat ids on its items
    for line in info["mods"]:
        for key in data.stat_order:
            if any(rx.search(line) for _m, rx in data.stats[key]["matches"]):
                found[key] = found.get(key, 0) + 1
                break
    keys = set(found) | {"life", "res", "move"}
    w = {k: usual[k] for k in keys if k in usual}
    # the defences the build's armour uses: valued like the guide that leans on them most
    top = {}
    for gb in data.builds.values():
        if not gb.get("imported"):
            for k, v in gb["weights"].items():
                top[k] = max(top.get(k, 0.0), v)
    for kind in info["armour"]:
        for part in kind.split("_"):
            for k in DEFENCE_KEYS[part]:
                if top.get(k):
                    w[k] = top[k]
    attacks = any(c in C.ATTACK_WEAPONS for c in info["weapons"]) or \
        any(k.endswith("_attacks") or k in ("attack_speed", "melee_lvl", "attack_lvl") for k in found)
    if attacks:
        for k in ("pdps", "edps", "cdps"):
            if k in usual:
                w[k] = usual[k]
    return w, sorted(found, key=lambda k: -found[k])


def make_id(data, name):
    base = "pob_" + (re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40] or "build")
    bid, n = base, 2
    while bid in data.builds:
        bid, n = "%s_%d" % (base, n), n + 1
    return bid


def make_build(data, info, name, whens, link=""):
    """The buddy's build from what read() found. whens: when each skill set starts; empty means
    only when the person picks it on the Skills tab."""
    whens = [" ".join(w.lower().split()) for w in whens]
    for i, w in enumerate(whens):
        if w and not WHEN_RE.match(w):
            raise ImportError_("Say when '%s' starts: start, level 30, act 3, endgame, or skip to leave it "
                               "out. Not sure? Leave the box empty." % info["sets"][i]["title"])
    b = C._new_build(make_id(data, name))
    b["name"] = " ".join(name.replace("|", "/").split()) or default_name(info)
    b["guide"] = link
    b["imported"] = True
    b["classes"] = [c.lower() for c in (info["class"], info["ascendancy"]) if c]
    b["weapons"] = [(c, 0) for c in info["weapons"]]
    b["offhands"] = [(c, 0) for c in info["offhands"]]
    b["weapon2"] = list(info["weapon2"])
    b["armour"] = list(info["armour"])
    names = {"ar": "Armour", "ev": "Evasion", "es": "Energy Shield"}
    b["armour_note"] = (" or ".join(" / ".join(names[p] for p in k.split("_")) for k in info["armour"])
                        + " bases (from the build's gear)") if info["armour"] else ""
    b["uniques"] = list(info["uniques"])
    b["weights"], _found = suggest_weights(data, info)
    keys, last = {}, 0                       # one without a start stays after the one before it in the guide
    for i, w in enumerate(whens):
        if w != "skip":
            last = _when_key(w, i)[0] if w else last
            keys[i] = (last, i)
    order = sorted(keys, key=keys.get)
    had, reminders = set(), {}
    for i in order:
        s = info["sets"][i]
        start = keys[i][0]
        skills = []
        for x in s["skills"]:
            lvl = x.get("level") or 0
            tag = x["tag"] or (("from level %d" % lvl) if lvl > max(start, 1) else "")
            skills.append({"name": x["name"], "supports": list(x["supports"]), "tag": tag})
            if whens[i] and lvl > max(start, 1) and x["name"].lower() not in had:      # a skill joining mid-stage
                reminders.setdefault(lvl, (s["title"], []))[1].append(x["name"])
        if whens[i]:
            had |= {x["name"].lower() for x in s["skills"]}
        b["stages"].append({"cond": C.parse_stage_cond(whens[i] or "pick"), "name": s["title"], "skills": skills,
                            "rotation": list(s.get("rotation") or [])})
    for lvl in sorted(reminders):
        title, skills = reminders[lvl]
        both = " and ".join([", ".join(skills[:-1]), skills[-1]] if len(skills) > 1 else skills)
        b["reminders"].append((lvl, "%s can go in now (the guide's %s setup). See the Skills tab." % (both, title)))
    when = datetime.date.today().strftime("%d %b %Y").lstrip("0")
    src = info.get("source") or "Path of Building"
    if info.get("from_file"):
        how = ("One stage per variant in the file; a skill the file adds later in a stage shows its level, "
               "and you get a reminder then.")
    elif src.startswith("Maxroll"):
        how = "One stage per planner variant; rotations are the planner's."
    else:
        how = "One stage per PoB skill set; PoB has no rotation, so none is shown."
    b["skills_note"] = ("Imported from %s on %s%s. " % (src, when, (" (" + link + ")") if link else "")) + how
    return b


# ------------------------------------------------------------ checking an added build for updates
def stage_when(cond):
    """A stage's start as the form shows it: empty when it only shows if you pick it."""
    kind, n = cond
    if kind == "pick":
        return ""
    return kind if kind in ("start", "endgame") else "%s %d" % (kind, n)


def update_whens(old, info):
    """When each part of the build read again starts: yours where a stage kept its name,
    otherwise the usual guess."""
    yours = {st["name"]: stage_when(st["cond"]) for st in old["stages"]}
    return [yours[s["title"]] if s["title"] in yours else first_when(info, i) for i, s in enumerate(info["sets"])]


def update_build(data, old, info, whens, link=""):
    """The added build made again from what was read: same id and name, new contents."""
    b = make_build(data, info, old["name"], whens, link or old["guide"])
    b["id"] = old["id"]
    b["skills_note"] = b["skills_note"].replace("Imported from", "Updated from", 1)
    return b


def _names(items):
    return [x.lower() for x in items]


def _as_saved(b):
    """The build as it reads back from my_builds.txt, so spacing and number format match."""
    return C.parse_data(build_text(b)).builds[b["id"]]


def changes(data, old, new):
    """What's different in the build read again, in plain words. Empty when nothing is."""
    old, new = _as_saved(old), _as_saved(new)
    out = []
    olds = {st["name"]: st for st in old["stages"]}
    news = {st["name"]: st for st in new["stages"]}
    for name in news:
        if name not in olds:
            out.append("New part: %s (%d skill%s)" % (name, len(news[name]["skills"]),
                                                      "" if len(news[name]["skills"]) == 1 else "s"))
    for name in olds:
        if name not in news:
            out.append("Gone: %s" % name)
    for name, st in news.items():
        if name not in olds:
            continue
        before = {sk["name"]: sk for sk in olds[name]["skills"]}
        after = {sk["name"]: sk for sk in st["skills"]}
        bits = ["+" + n for n in after if n not in before] + ["\u2212" + n for n in before if n not in after]
        for n, sk in after.items():
            if n in before:
                add = [x for x in sk["supports"] if x not in before[n]["supports"]]
                gone = [x for x in before[n]["supports"] if x not in sk["supports"]]
                if add or gone:
                    bits.append("%s supports: %s" % (n, ", ".join(["+" + x for x in add] + ["\u2212" + x for x in gone])))
        if bits:
            out.append("%s: %s" % (name, "; ".join(bits)))
        if [r for r in st.get("rotation") or []] != [r for r in olds[name].get("rotation") or []]:
            out.append("%s: rotation changed" % name)
    if list(old.get("reminders") or []) != list(new.get("reminders") or []):
        out.append("Level-up reminders: %d now" % len(new.get("reminders") or []))
    ou, nu = {u[0].lower(): u[0] for u in old["uniques"]}, {u[0].lower(): u[0] for u in new["uniques"]}
    if ou != nu:
        bits = ["+" + nu[k] for k in nu if k not in ou] + ["\u2212" + ou[k] for k in ou if k not in nu]
        out.append("Uniques: " + ", ".join(bits))
    else:
        ob = {u[0].lower(): u[1] for u in old["uniques"]}
        moved = [u[0] for u in new["uniques"] if ob.get(u[0].lower(), u[1]) != u[1]]
        if moved:
            out.append("Uniques: base types now known (%s)" % ", ".join(moved))
    for key, label in (("weapons", "Weapons"), ("offhands", "Off hands"), ("weapon2", "Second weapons")):
        a = sorted(_names(c if isinstance(c, str) else c[0] for c in old[key]))
        b = sorted(_names(c if isinstance(c, str) else c[0] for c in new[key]))
        if a != b:
            out.append("%s: %s" % (label, ", ".join(c if isinstance(c, str) else c[0] for c in new[key]) or "none"))
    if sorted(old["armour"]) != sorted(new["armour"]):
        out.append("Armour: " + (new["armour_note"] or "any"))
    if sorted(old["classes"]) != sorted(new["classes"]):
        out.append("Class: " + " / ".join(c.title() for c in new["classes"]))
    ow = {k for k, v in old["weights"].items() if v}
    nw = {k for k, v in new["weights"].items() if v}
    if ow != nw:
        bits = ["+" + C.stat_label(data, k)[0] for k in sorted(nw - ow)] + \
               ["\u2212" + C.stat_label(data, k)[0] for k in sorted(ow - nw)]
        out.append("Item check values: " + ", ".join(bits))
    elif any(abs(old["weights"].get(k, 0) - new["weights"].get(k, 0)) > 1e-6 for k in nw):
        out.append("Item check values: same stats, new weights")
    return out


def _when_key(when, i):
    """Order stages by roughly the character level they start at (acts and endgame included),
    so the stage shown is the last one reached."""
    kind, n = C.parse_stage_cond(when)
    lvl = {"start": 0, "level": n, "endgame": 65,
           "act": {1: 1, 2: 16, 3: 33, 4: 46, 5: 54, 6: 61}.get(n, 62)}[kind]
    return (lvl, i)


def build_text(b):
    """The build as a [build ...] block in the data file's format."""
    clean = lambda v: " ".join(str(v).replace("\r", " ").replace("\n", " ").split())
    out = ["[build %s]" % b["id"], "name = " + clean(b["name"])]
    if b["guide"]:
        out.append("guide = " + clean(b["guide"]))
    if b["classes"]:
        out.append("classes = " + ", ".join(b["classes"]))
    out += ["weapon = %s" % c for c, _a in b["weapons"]]
    out += ["offhand = %s" % c for c, _a in b["offhands"]]
    out += ["weapon2 = %s" % c for c in b["weapon2"]]
    if b["armour"]:
        out.append("armour = " + ", ".join(b["armour"]))
    if b["armour_note"]:
        out.append("armour_note = " + clean(b["armour_note"]))
    out += ["w %s = %g" % (k, v) for k, v in sorted(b["weights"].items())]
    out += ["unique = %s | %s | %s" % tuple(clean(x).replace("|", "/") for x in u) for u in b["uniques"]]
    out.append("skills_note = " + clean(b["skills_note"]))
    for st in b["stages"]:
        kind, n = st["cond"]
        out.append("stage = %s | %s" % (kind if kind in ("start", "endgame", "pick") else "%s %d" % (kind, n),
                                        clean(st["name"]).replace("|", "/")))
        for sk in st["skills"]:
            out.append(("skill = %s | %s | %s" % (clean(sk["name"]), ", ".join(clean(x) for x in sk["supports"]),
                                                  clean(sk["tag"]))).rstrip(" |"))
        out += ["rotation = " + clean(r) for r in st.get("rotation") or []]
    out += ["reminder = %d | %s" % (lv, clean(t)) for lv, t in b.get("reminders") or []]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------ the file of imported builds
HEADER = ("# Builds you added from Path of Building. Same format as exile_buddy_data.txt.\n"
          "# Edit freely (for example the 'stage' lines, or the 'w' weights), then restart the buddy.\n\n")


def load_into(data, path):
    """Add the builds in my_builds.txt to data (marked as imported). Returns their ids."""
    if not path or not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8-sig") as f:
        extra = C.parse_data(f.read())
    added = []
    for bid in extra.build_order:
        b = extra.builds[bid]
        b["imported"] = True
        if bid in data.builds:
            continue
        data.builds[bid] = b
        data.build_order.append(bid)
        added.append(bid)
    return added


def save(path, b):
    """Add a build to my_builds.txt."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    new = not os.path.isfile(path)
    with open(path, "a", encoding="utf-8", newline="\r\n") as f:
        if new:
            f.write(HEADER)
        f.write("\n" + build_text(b))


def replace(path, b):
    """Put an updated build in my_builds.txt where the old one was (or at the end)."""
    if not os.path.isfile(path):
        save(path, b)
        return
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    out, skip, done = [], False, False
    for ln in lines:
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            skip = s[1:-1].split(None, 1) == ["build", b["id"]]
            if skip and not done:
                out += build_text(b).rstrip("\n").split("\n") + [""]
                done = True
        if not skip:
            out.append(ln)
    if not done:
        out += [""] + build_text(b).rstrip("\n").split("\n")
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(out).rstrip("\n") + "\n")


def remove(path, bid):
    """Take a build out of my_builds.txt."""
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8-sig") as f:
        lines = f.read().splitlines()
    out, skip, found = [], False, False
    for ln in lines:
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            skip = s[1:-1].split(None, 1) == ["build", bid]
            found = found or skip
        if not skip:
            out.append(ln)
    with open(path, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(out).rstrip("\n") + "\n")
    return found
