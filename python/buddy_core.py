"""Exile Build Buddy - core logic (no GUI).

Reads the shared data file, follows the game's Client.txt log, parses
item text copied with Ctrl+C and scores it for the chosen build.
Only reads: never sends input to the game or touches its files.
"""
import json
import os
import re

# ----------------------------------------------------------------- data

class Data:
    def __init__(self):
        self.stats = {}        # key -> {"key","label","unit","skip","matches":[(mult, compiled)]}
        self.stat_order = []
        self.builds = {}       # id -> build dict
        self.build_order = []
        self.acts = {}         # act number -> {"name", "zones": [..]}
        self.zone_act = {}     # lower-case zone name -> act number
        self.rewards = []      # dicts: id, act, zone, task, gives
        self.route = []        # steps: id, idx, act, zone, key, flags, note, gift


def _new_build(bid):
    return {"id": bid, "name": bid, "guide": "", "filter": "", "weapons": [],
            "offhands": [], "weapon2": [], "armour": [], "armour_note": "",
            "weights": {}, "uniques": [], "notes": [], "regex": "",
            "classes": [], "stages": [], "reminders": [], "skills_note": ""}


def parse_stage_cond(value):
    """'start', 'level 6', 'act 2', 'endgame' or 'pick' (only when you pick it) -> (kind, number)."""
    v = value.strip().lower()
    if v == "pick":
        return "pick", 0
    m = re.match(r"(level|act)\s+(\d+)$", v)
    if m:
        return m.group(1), int(m.group(2))
    return ("endgame", 0) if v.startswith("end") else ("start", 0)


def _class_and_act(value):
    parts = [p.strip() for p in value.split("|", 1)]
    max_act = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
    return parts[0], max_act


def norm_zone(name):
    """Compare zone names loosely: no leading 'The', no '(Past)'."""
    n = (name or "").strip().lower()
    n = re.sub(r"\s*\(past\)\s*$", "", n)
    if n.startswith("the "):
        n = n[4:]
    return n


def parse_data(text):
    d = Data()
    cur = None
    kind = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            head = line[1:-1].split(None, 1)
            kind = head[0].lower()
            name = head[1].strip() if len(head) > 1 else ""
            if kind == "stat":
                cur = {"key": name, "label": name, "unit": "", "skip": "", "matches": []}
                d.stats[name] = cur
                d.stat_order.append(name)
            elif kind == "build":
                cur = _new_build(name)
                d.builds[name] = cur
                d.build_order.append(name)
            else:
                cur = None
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if kind == "stat" and cur is not None:
            if key == "match":
                mult, rx = value.split("|", 1)
                cur["matches"].append((float(mult.strip()), re.compile(rx.strip(), re.I)))
            elif key in ("label", "unit", "skip"):
                cur[key] = value
        elif kind == "build" and cur is not None:
            if key in ("name", "guide", "filter", "armour_note", "regex", "skills_note"):
                cur[key] = value
            elif key == "classes":
                cur["classes"] = [c.strip().lower() for c in value.split(",") if c.strip()]
            elif key == "stage":
                cond, name = [x.strip() for x in (value.split("|", 1) + [""])[:2]]
                cur["stages"].append({"cond": parse_stage_cond(cond), "name": name or cond,
                                      "skills": [], "rotation": []})
            elif key == "skill" and cur["stages"]:
                p = [x.strip() for x in value.split("|", 2)] + ["", ""]
                cur["stages"][-1]["skills"].append({
                    "name": p[0], "supports": [x.strip() for x in p[1].split(",") if x.strip()], "tag": p[2]})
            elif key == "rotation" and cur["stages"]:
                cur["stages"][-1]["rotation"].append(value)
            elif key == "reminder":
                lv, t = value.split("|", 1)
                cur["reminders"].append((int(lv.strip()), t.strip()))
            elif key == "weapon":
                cur["weapons"].append(_class_and_act(value))
            elif key == "offhand":
                cur["offhands"].append(_class_and_act(value))
            elif key == "weapon2":
                cur["weapon2"].append(value)
            elif key == "armour":
                cur["armour"] = [a.strip().lower() for a in value.split(",") if a.strip()]
            elif key.startswith("w "):
                cur["weights"][key[2:].strip()] = float(value)
            elif key == "unique":
                p = [x.strip() for x in value.split("|", 2)] + ["", ""]
                cur["uniques"].append((p[0], p[1], p[2]))
            elif key == "note":
                a, t = value.split("|", 1)
                cur["notes"].append((int(a.strip()), t.strip()))
        elif kind == "route" and key == "step":
            p = [x.strip() for x in value.split("|", 4)] + ["", "", ""]
            act = int(p[0])
            n = sum(1 for st in d.route if st["act"] == act) + 1
            d.route.append({"id": "a%ds%d" % (act, n), "idx": len(d.route), "act": act,
                            "zone": p[1], "key": norm_zone(p[1]),
                            "flags": {f.strip().lower() for f in p[2].split(",") if f.strip()},
                            "note": p[3], "gift": p[4]})
        elif kind == "campaign":
            if key == "act":
                n, name, zones = [x.strip() for x in value.split("|", 2)]
                zl = [z.strip() for z in zones.split(";") if z.strip()]
                d.acts[int(n)] = {"name": name, "zones": zl}
                for z in zl:
                    d.zone_act.setdefault(z.lower(), int(n))
            elif key == "reward":
                p = [x.strip() for x in value.split("|", 4)]
                d.rewards.append({"id": p[0], "act": int(p[1]), "zone": p[2],
                                  "task": p[3], "gives": p[4]})
    return d


def load_data(path):
    with open(path, encoding="utf-8-sig") as f:
        return parse_data(f.read())


# ------------------------------------------------------------------ log

RE_GEN = re.compile(r'Generating level (\d+) area "([^"]+)"')
RE_ENTER = re.compile(r'\] : You have entered (.+?)\.?\s*$')
RE_SCENE = re.compile(r'\[SCENE\] Set Source \[(.+?)\]')
RE_LEVEL = re.compile(r'\] : (.+?) \(([^)]+)\) is now level (\d+)')
RE_TIME = re.compile(r'^\d{4}/\d\d/\d\d \d\d:\d\d:\d\d')
RE_ACT_CODE = re.compile(r'^G(\d+)_', re.I)


class LogState:
    """What the log tells us. With a character name set, only that
    character's level-ups count; without one it follows whoever levelled
    up most recently (a party member levelling can fool that).
    The log never says which character you logged in with, only who levelled up. So with a name
    set, a level-up by another of your own characters (mine: the ones you've picked before)
    switches to it, if it's later than your pick (since, in the log's own time format)."""

    def __init__(self, data, character="", mine=(), since=""):
        self.data = data
        self.fixed = (character or "").strip()
        self.mine = {n.lower() for n in mine}
        self.since = since
        self.character = self.fixed
        self.char_class = ""
        self.char_level = 0
        self.zone = ""
        self.area_code = ""
        self.area_level = 0
        self.act = 0
        self.changed = False
        self.seen = {}           # name -> (class, level), most recent last
        self.events = []         # (zone, act) each time you change area, in order
        self.counts = {"area": 0, "zone": 0, "scene": 0, "level": 0}

    def _set_zone(self, name):
        if not name or name.startswith("("):
            return
        self.zone = name
        act = self.data.zone_act.get(name.lower())
        if act and not RE_ACT_CODE.match(self.area_code or ""):
            self.act = act
        self.events.append((name, self.act if self.in_campaign() else 0))
        self.changed = True

    def feed(self, line):
        m = RE_GEN.search(line)
        if m:
            self.counts["area"] += 1
            self.area_level = int(m.group(1))
            self.area_code = m.group(2)
            self.zone = ""               # the name arrives on a later line
            a = RE_ACT_CODE.match(self.area_code)
            if a:
                self.act = int(a.group(1))
                self.events.append(("", self.act))
            self.changed = True
            return
        m = RE_ENTER.search(line)
        if m:
            self.counts["zone"] += 1
            self._set_zone(m.group(1).strip())
            return
        m = RE_SCENE.search(line)
        if m:
            self.counts["scene"] += 1
            self._set_zone(m.group(1).strip())
            return
        m = RE_LEVEL.search(line)
        if m:
            self.counts["level"] += 1
            name, cls, lvl = m.group(1).strip(), m.group(2), int(m.group(3))
            self.seen.pop(name, None)
            self.seen[name] = (cls, lvl)
            t = RE_TIME.match(line)
            if self.fixed and name.lower() != self.fixed.lower() and name.lower() in self.mine \
                    and t and t.group(0) > self.since:
                self.fixed, self.since = name, t.group(0)
            if not self.fixed or name.lower() == self.fixed.lower():
                self.character = name if not self.fixed else self.fixed
                self.char_class = cls
                self.char_level = lvl
                self.changed = True

    def choose(self, name, since):
        """You picked this character: show what the log last said about it. Empty: follow whoever
        levelled up last."""
        self.fixed, self.since = name, since
        found = next((n for n in self.seen if n.lower() == name.lower()), "") if name else \
            next(reversed(self.seen), "")
        self.character = name or found
        self.char_class, self.char_level = self.seen.get(found, ("", 0))
        if name:
            self.mine.add(name.lower())

    def in_campaign(self):
        return bool(RE_ACT_CODE.match(self.area_code or "")) or \
            self.zone.lower() in self.data.zone_act

    def where(self):
        """Zone text for the overlay, falling back to the area code."""
        code = self.area_code or ""
        if self.zone:
            name = self.zone
        elif code.lower().startswith("hideout"):
            name = "Hideout"
        elif RE_ACT_CODE.match(code):
            name = "Town" if code.lower().endswith("town") else ""
        elif code:
            name = "Endgame area"
        else:
            return ""
        if self.act and self.in_campaign():
            name = ("Act %d  \u2022  %s" % (self.act, name)) if name else "Act %d" % self.act
        if self.area_level:
            name += "   (area level %d)" % self.area_level
        return name

    def where_parts(self):
        """(zone name, 'Act N  -  area level N') for the overlay's header."""
        code = self.area_code or ""
        if self.zone:
            name = self.zone
        elif code.lower().startswith("hideout"):
            name = "Hideout"
        elif RE_ACT_CODE.match(code):
            name = "Town" if code.lower().endswith("town") else ""
        elif code:
            name = "Endgame area"
        else:
            return "", ""
        bits = []
        if self.act and self.in_campaign():
            bits.append("Act %d" % self.act)
        if self.area_level:
            bits.append("area level %d" % self.area_level)
        if not name and bits:
            name = bits.pop(0)
        return name, "  \u00b7  ".join(bits)

    def in_endgame_area(self):
        """A map or other endgame area (level 65+, outside the campaign)."""
        code = (self.area_code or "").lower()
        return bool(code) and not self.in_campaign() and not code.startswith("hideout") \
            and self.area_level >= 65

    def is_town_or_hideout(self):
        code = (self.area_code or "").lower()
        return code.endswith("town") or code.startswith("hideout") or \
            any(st["key"] == norm_zone(self.zone) and "town" in st["flags"] for st in self.data.route)

    def recent_characters(self, limit=6):
        """[(name, class, level)], most recent first."""
        out = [(n, c, l) for n, (c, l) in self.seen.items()]
        return list(reversed(out))[:limit]


class LogTail:
    """Follows Client.txt. Reads the last few MB at start, then new lines."""
    START_BYTES = 8 * 1024 * 1024

    def __init__(self, path):
        self.path = path
        self.pos = None
        self.buf = b""

    def read_new_lines(self):
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return []
        if self.pos is None:
            self.pos = max(0, size - self.START_BYTES)
            skip_first = self.pos > 0
        else:
            skip_first = False
        if size < self.pos:              # log was cleared or replaced
            self.pos, self.buf = 0, b""
        if size == self.pos:
            return []
        with open(self.path, "rb") as f:
            f.seek(self.pos)
            chunk = f.read(size - self.pos)
        self.pos = size
        data = self.buf + chunk
        parts = data.split(b"\n")
        self.buf = parts.pop()           # keep a half-written last line
        if skip_first and parts:
            parts.pop(0)                 # first line was cut in the middle
        return [p.decode("utf-8", "replace").rstrip("\r") for p in parts]


def find_client_txt():
    rel = [r"Program Files (x86)\Steam\steamapps\common\Path of Exile 2",
           r"Program Files\Steam\steamapps\common\Path of Exile 2",
           r"SteamLibrary\steamapps\common\Path of Exile 2",
           r"Steam\steamapps\common\Path of Exile 2",
           r"Games\SteamLibrary\steamapps\common\Path of Exile 2",
           r"Program Files (x86)\Grinding Gear Games\Path of Exile 2",
           r"Program Files\Grinding Gear Games\Path of Exile 2",
           r"Grinding Gear Games\Path of Exile 2",
           r"Games\Path of Exile 2",
           r"Path of Exile 2"]
    for drive in "CDEFGH":
        for r in rel:
            p = drive + ":\\" + r + "\\logs\\Client.txt"
            if os.path.isfile(p):
                return p
    return ""


def level_advice(char_level, area_level):
    if not char_level or not area_level:
        return ""
    diff = char_level - area_level
    safe = 3 + char_level // 16
    if diff > safe:
        return "Over-levelled by %d for this zone (less XP here)" % (diff - safe)
    if diff < -2:
        return "Under-levelled: zone is %d levels above you" % (-diff)
    return "Good level for this zone"


# ----------------------------------------------------------------- items

ATTACK_WEAPONS = {"Daggers", "Claws", "One Hand Swords", "Two Hand Swords",
                  "One Hand Axes", "Two Hand Axes", "One Hand Maces",
                  "Two Hand Maces", "Bows", "Crossbows", "Spears",
                  "Quarterstaves", "Flails", "Traps", "Talismans"}
CASTER_WEAPONS = {"Wands", "Staves", "Sceptres"}
SHIELDS = {"Tower Shields", "Targes", "Crest Shields"}      # 1.0's shield classes ("Shields" before)
OFFHANDS = {"Quivers", "Shields", "Bucklers", "Foci"} | SHIELDS
ARMOUR_SLOTS = {"Helmets": "helmet", "Body Armours": "body",
                "Gloves": "gloves", "Boots": "boots"}
JEWELLERY_SLOTS = {"Amulets": "amulet", "Belts": "belt", "Rings": "ring"}
SLOT_NAMES = {"main": "main hand", "off": "off hand", "weapon2": "weapon set 2",
              "helmet": "helmet", "body": "body armour", "gloves": "gloves",
              "boots": "boots", "amulet": "amulet", "belt": "belt",
              "ring1": "ring 1", "ring2": "ring 2"}
ALL_SLOTS = ["main", "off", "weapon2", "helmet", "body", "gloves", "boots",
             "amulet", "belt", "ring1", "ring2"]
EXTRA_LABELS = {"pdps": ("physical DPS", ""), "edps": ("elemental DPS", ""),
                "cdps": ("chaos DPS", ""), "def_ar": ("armour", ""),
                "def_ev": ("evasion", ""), "def_es": ("energy shield", "")}

SUFFIX_RE = re.compile(r"\s*\((?:implicit|rune|enchant|crafted|fractured|desecrated|"
                       r"augmented|unmet|mutated|sanctified)\)\s*$", re.I)
RANGE_RE = re.compile(r"\(-?\d+(?:\.\d+)?--?\d+(?:\.\d+)?\)")
ROLL_RE = re.compile(r"(-?\d+(?:\.\d+)?)\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")
UNSCALABLE_RE = re.compile(r"\s+[\u2014-]\s+Unscalable Value\s*$", re.I)
ALLOWED_RE = re.compile(r"^\+(\d+) (Prefix|Suffix) Modifiers? allowed", re.I)
SEP = "--------"


class Item:
    def __init__(self):
        self.cls = ""
        self.rarity = ""
        self.name = ""
        self.base = ""
        self.mods = []
        self.req_level = 0
        self.item_level = 0
        self.unidentified = False
        self.corrupted = False
        self.ar = self.ev = self.es = 0
        self.pdps = self.edps = self.cdps = 0.0
        self.aps = 0.0
        self.crit = 0.0
        self.raw = ""
        self.advanced = False        # copied with Ctrl+Alt+C: mods come with their tier
        self.affixes = []            # [{kind, name, tier, tags, fractured, desecrated, lines}]
        self.extra = {"prefix": 0, "suffix": 0}     # "+1 Prefix Modifier allowed"

    def title(self):
        if self.rarity in ("Rare", "Unique") and self.name:
            return "%s (%s)" % (self.name, self.base)
        return self.base or self.name or self.cls

    def defence_type(self):
        parts = [k for k, v in (("ar", self.ar), ("ev", self.ev), ("es", self.es)) if v]
        return "_".join(parts)


def _avg_ranges(text):
    rs = re.findall(r"(\d+)-(\d+)", text)
    return sum((int(a) + int(b)) / 2.0 for a, b in rs)


def clean_line(line):
    line = UNSCALABLE_RE.sub("", RANGE_RE.sub("", line))
    prev = None
    while prev != line:                   # strip stacked suffixes
        prev = line
        line = SUFFIX_RE.sub("", line)
    return line.strip()


def parse_affix_head(line):
    """A Ctrl+Alt+C mod header, like { Prefix Modifier "Azure" (Tier: 7) — Mana }."""
    h = line.strip().lstrip("{").rstrip("}").strip()
    m = re.search(r'"([^"]*)"', h)
    name = m.group(1) if m else ""
    main = (h[:m.start()] + h[m.end():]) if m else h
    parts = re.split(r"\s+[\u2014-]\s+", main)
    head = parts[0]
    tags = parts[1].strip() if len(parts) > 1 and not re.search(r"\d+% Increased", parts[1]) else ""
    t = re.search(r"\((?:Tier|Rank): (\d+)\)", head)
    kind = "other"
    for word, k in (("Prefix Modifier", "prefix"), ("Suffix Modifier", "suffix"), ("Implicit Modifier", "implicit"),
                    ("Unique Modifier", "unique"), ("Enhancement", "enchant"), ("Rune", "rune")):
        if word in head:
            kind = k
            break
    return {"kind": kind, "name": name, "tier": int(t.group(1)) if t else 0, "tags": tags,
            "fractured": "Fractured" in head, "desecrated": "Desecrated" in head, "lines": []}


def roll_of(lines):
    """How high a mod's numbers rolled within their ranges: 0 (lowest) to 1 (highest).
    None when nothing in it rolls."""
    rolls = []
    for ln in lines:
        for v, lo, hi in ROLL_RE.findall(ln):
            v, lo, hi = float(v), float(lo), float(hi)
            if hi != lo:
                rolls.append(min(max((v - lo) / (hi - lo), 0.0), 1.0))
    return sum(rolls) / len(rolls) if rolls else None


def parse_item(text):
    """Parse text copied from the game with Ctrl+C (or Ctrl+Alt+C)."""
    lines = [l.rstrip("\r") for l in text.strip().split("\n")]
    if not lines or not lines[0].startswith("Item Class:"):
        return None
    it = Item()
    it.raw = text.strip()
    it.cls = lines[0].split(":", 1)[1].strip()
    i = 1
    if i < len(lines) and lines[i].startswith("Rarity:"):
        it.rarity = lines[i].split(":", 1)[1].strip()
        i += 1
    names = []
    while i < len(lines) and lines[i].strip() != SEP:
        names.append(lines[i].strip())
        i += 1
    if len(names) >= 2:
        it.name, it.base = names[0], names[1]
    elif names:
        it.base = names[0]
    phys = ele = chaos = 0.0
    current = None                        # the mod header (Ctrl+Alt+C) the next lines belong to
    for raw in lines[i:]:
        s = raw.strip()
        if s == SEP:
            current = None
            continue
        if s.startswith("{"):
            current = parse_affix_head(s)
            it.affixes.append(current)
            it.advanced = True
            continue
        if not s or (s.startswith("(") and s.endswith(")")):      # reminder text
            continue
        if s == "Unidentified":
            it.unidentified = True
            continue
        if s == "Corrupted":
            it.corrupted = True
            continue
        m = re.match(r"Physical Damage: (\d+)-(\d+)", s)
        if m:
            phys = (int(m.group(1)) + int(m.group(2))) / 2.0
            continue
        m = re.match(r"(?:Fire|Cold|Lightning|Elemental) Damage: (.+)", s)
        if m:
            ele += _avg_ranges(m.group(1))
            continue
        m = re.match(r"Chaos Damage: (\d+)-(\d+)", s)
        if m:
            chaos = (int(m.group(1)) + int(m.group(2))) / 2.0
            continue
        m = re.match(r"Attacks per Second: ([\d.]+)", s)
        if m:
            it.aps = float(m.group(1))
            continue
        m = re.match(r"Critical Hit Chance: ([\d.]+)%", s)
        if m:
            it.crit = float(m.group(1))
            continue
        m = re.match(r"(Armour|Evasion Rating|Energy Shield): (\d+)", s)
        if m:
            v = int(m.group(2))
            if m.group(1) == "Armour":
                it.ar = v
            elif m.group(1) == "Evasion Rating":
                it.ev = v
            else:
                it.es = v
            continue
        m = re.match(r"Requires:? (?:Level )?(\d+)", s)
        if m and s.startswith("Requires"):
            it.req_level = int(m.group(1))
            continue
        m = re.match(r"Level: (\d+)$", s)
        if m and not it.req_level:
            it.req_level = int(m.group(1))
            continue
        m = re.match(r"Item Level: (\d+)", s)
        if m:
            it.item_level = int(m.group(1))
            continue
        m = ALLOWED_RE.match(s)
        if m:
            it.extra[m.group(2).lower()] += int(m.group(1))
        if current is not None:
            current["lines"].append(s)
        it.mods.append(clean_line(s))
    if it.aps:
        it.pdps = round(phys * it.aps, 1)
        it.edps = round(ele * it.aps, 1)
        it.cdps = round(chaos * it.aps, 1)
    return it


def stat_values(item, data):
    vals = {}
    has_def = bool(item.ar or item.ev or item.es)
    is_weapon = item.cls in ATTACK_WEAPONS or item.cls in CASTER_WEAPONS
    for line in item.mods:
        for key in data.stat_order:
            st = data.stats[key]
            if st["skip"] == "weapon" and is_weapon:
                continue
            if st["skip"] == "localdef" and has_def:
                continue
            for mult, rx in st["matches"]:
                m = rx.search(line)
                if m:
                    nums = [float(g) for g in m.groups() if g is not None]
                    v = sum(nums) / len(nums) if nums else 0.0
                    vals[key] = vals.get(key, 0.0) + v * mult
                    break
    for k, v in (("pdps", item.pdps), ("edps", item.edps), ("cdps", item.cdps),
                 ("def_ar", item.ar), ("def_ev", item.ev), ("def_es", item.es)):
        if v:
            vals[k] = vals.get(k, 0.0) + v
    return vals


def score(vals, build):
    w = build["weights"]
    return sum(w.get(k, 0.0) * v for k, v in vals.items())


# -------------------------------------------------------- build fitting

def _classes(entries, act):
    out = {}
    for cls, max_act in entries:
        out[cls] = max_act
    return out


def slot_for(item, build, act):
    """Returns (slots_to_compare, problem_text, note_text)."""
    cls = item.cls
    if cls in ARMOUR_SLOTS:
        slot = ARMOUR_SLOTS[cls]
        dt = item.defence_type()
        allowed = build["armour"]
        if allowed and dt and dt not in allowed:
            names = {"ar": "Armour", "ev": "Evasion", "es": "Energy Shield"}
            have = " / ".join(names[p] for p in dt.split("_"))
            return [slot], "Wrong armour type: this is %s. %s." % (have, build["armour_note"] or "Wants " + ", ".join(allowed)), ""
        return [slot], "", ""
    if cls in JEWELLERY_SLOTS:
        s = JEWELLERY_SLOTS[cls]
        return (["ring1", "ring2"] if s == "ring" else [s]), "", ""
    if cls == "Jewels":
        return [], "", "Jewels aren't compared with your gear; the score is just for this jewel."
    if not (build["weapons"] or build["offhands"] or build["weapon2"]):
        # a build without weapon types (one added from Path of Building whose weapons
        # weren't recognised): compare any weapon rather than reject it
        if cls in OFFHANDS:
            return ["off"], "", ""
        if cls in ATTACK_WEAPONS or cls in CASTER_WEAPONS:
            return ["main"], "", "This build's weapon types aren't known, so any weapon is compared."
    w = _classes(build["weapons"], act)
    o = _classes(build["offhands"], act)
    if cls in SHIELDS and cls not in w and cls not in o and cls not in build["weapon2"]:
        if "Shields" in w or "Shields" in o or "Shields" in build["weapon2"]:
            cls = "Shields"                      # a build that says "Shields" takes all three
    note = ""
    max_act = max(w.get(cls, 0), o.get(cls, 0)) if (cls in w or cls in o) else 0
    if max_act and act and act > max_act:
        note = "The guide only uses %s up to Act %d." % (cls, max_act)
    if cls in build["weapon2"]:
        if cls not in w and cls not in o:
            return ["weapon2"], "", "Weapon set 2 item."
        note = (note + " " if note else "") + "The guide uses %s in weapon set 2 as well." % cls
    if cls in w and cls in o:
        return ["main", "off"], "", note
    if cls in w:
        return ["main"], "", note
    if cls in o:
        return ["off"], "", note
    if cls in ATTACK_WEAPONS or cls in CASTER_WEAPONS or cls in OFFHANDS:
        return [], "This build doesn't use %s." % cls, ""
    return [], "", "The checker only handles weapons, armour, jewellery and jewels."


def fmt_num(v):
    return ("%d" % round(v)) if abs(v - round(v)) < 0.05 or abs(v) >= 100 else ("%.1f" % v)


def stat_label(data, key):
    if key in EXTRA_LABELS:
        return EXTRA_LABELS[key]
    st = data.stats.get(key)
    return (st["label"], st["unit"]) if st else (key, "")


def describe_delta(data, build, new_vals, old_vals, limit=8):
    w = build["weights"]
    rows = []
    for k in set(new_vals) | set(old_vals):
        d = new_vals.get(k, 0.0) - old_vals.get(k, 0.0)
        wd = d * w.get(k, 0.0)
        if abs(d) < 0.05 or abs(wd) < 0.5:
            continue
        label, unit = stat_label(data, k)
        rows.append((abs(wd), wd, "%s%s%s %s" % ("+" if d > 0 else "-", fmt_num(abs(d)), unit, label)))
    rows.sort(key=lambda r: -r[0])
    return [(wd, text) for _, wd, text in rows[:limit]]


def evaluate(item, data, build, act, char_level, gear):
    """The item check, then the item's mod tiers (see tier_lines)."""
    res = _evaluate(item, data, build, act, char_level, gear)
    if item.advanced or res["verdict"] != "NOT FOR THIS BUILD":     # no tip for what you can't use
        res["lines"] += tier_lines(item)
    return res


def _pct(r):
    return "max" if r >= 0.995 else "%d%%" % round(100 * r)


def tier_kind(tier):
    """Colour for a tier: the top two stand out, the lowest fade."""
    if not tier:
        return "tier_mid"
    return "tier_top" if tier <= 2 else "tier_mid" if tier <= 4 else "tier_low"


def tier_lines(item):
    """Each mod's tier and roll, and the open prefix and suffix slots, for an item copied with
    Ctrl+Alt+C. A plain Ctrl+C copy of a magic or rare item gets a tip instead."""
    if item.unidentified or item.rarity not in ("Magic", "Rare", "Unique"):
        return []
    if not item.advanced:
        if item.rarity == "Unique":
            return []
        return [("info", "Tip: copy it with Ctrl+Alt+C to see each mod's tier and the open slots")]
    out = []
    if item.rarity == "Unique":
        rolled = [(a, roll_of(a["lines"])) for a in item.affixes if a["kind"] == "unique" and a["lines"]]
        rolled = [(a, r) for a, r in rolled if r is not None]
        if rolled:
            avg = sum(r for _a, r in rolled) / len(rolled)
            out.append(("head", "Rolls  \u00b7  %s on average" % _pct(avg)))
            for a, r in rolled:
                out.append(("tier_top" if r >= 0.8 else "tier_mid" if r >= 0.4 else "tier_low",
                            "%s  \u00b7  %s" % (" / ".join(clean_line(x) for x in a["lines"]), _pct(r))))
            out.append(("info", "% is how high each number rolled: 0% lowest, max highest."))
        return out
    pre = [a for a in item.affixes if a["kind"] == "prefix"]
    suf = [a for a in item.affixes if a["kind"] == "suffix"]
    base = 1 if item.rarity == "Magic" else 2 if "jewel" in item.cls.lower() else 3
    lp, ls = base + item.extra["prefix"], base + item.extra["suffix"]
    out.append(("head", "Mods  \u00b7  %d/%d prefix%s  \u00b7  %d/%d suffix%s" % (
        len(pre), lp, "" if lp == 1 else "es", len(suf), ls, "" if ls == 1 else "es")))
    for a in pre + suf:
        tag = ("T%d" % a["tier"] if a["tier"] else "T?") + " " + ("P" if a["kind"] == "prefix" else "S")
        flags = "".join(" (%s)" % f for f in ("fractured", "desecrated") if a[f])
        r = roll_of(a["lines"])
        texts = [clean_line(x) for x in a["lines"]] or [a["name"] or "hidden mod"]
        for j, t in enumerate(texts):
            if j == 0:
                t = "%s  %s%s%s" % (tag, t, flags, ("  \u00b7  " + _pct(r)) if r is not None else "")
            out.append((tier_kind(a["tier"]), t))
    open_p, open_s = max(lp - len(pre), 0), max(ls - len(suf), 0)
    room = [("%d prefix%s" % (n, "" if n == 1 else "es")) if k == "p" else ("%d suffix%s" % (n, "" if n == 1 else "es"))
            for k, n in (("p", open_p), ("s", open_s)) if n]
    if item.corrupted:
        out.append(("warn", "Corrupted: its mods can't be changed"))
    elif room:
        out.append(("good", "Room for " + " and ".join(room)))
    else:
        out.append(("info", "Full: no open prefix or suffix"))
    out.append(("info", "T1 is the best tier for this kind of item. % is how high it rolled in its tier."))
    return out


def _evaluate(item, data, build, act, char_level, gear):
    """gear: {slot: raw item text}. Returns a dict the GUI shows like an
    in-game tooltip: header (rarity, name, base, class), a verdict, and
    typed lines. Line kinds: unique, warn, bad, info, good, neg."""
    show_two = item.rarity in ("Rare", "Unique") and item.name
    res = {"verdict": "", "colour": "grey", "lines": [], "slots": [], "score": 0.0,
           "rarity": item.rarity or "Normal", "cls": item.cls,
           "name": item.name if show_two else (item.base or item.name or item.cls),
           "base": item.base if show_two else ""}
    add = res["lines"].append
    vals = stat_values(item, data)
    sc = score(vals, build)
    res["score"] = sc
    slots, problem, note = slot_for(item, build, act)
    # a type the guide has in both weapon sets is compared with set 1, and can be saved to either
    also_two = bool(slots) and slots[0] in ("main", "off") and item.cls in build["weapon2"]
    res["slots"] = slots + (["weapon2"] if also_two else [])
    for uname, ubase, why in build["uniques"]:
        if item.rarity == "Unique" and (item.name.lower() == uname.lower() or item.base.lower() == ubase.lower()):
            if item.name.lower() == uname.lower():
                add(("unique", "Build unique: %s - %s" % (uname, why)))
            else:
                add(("unique", "Unique on %s: could be %s (%s)" % (ubase, uname, why)))
        elif item.rarity == "Normal" and item.base.lower() == ubase.lower():
            add(("unique", "Plain %s: base of %s (%s)" % (ubase, uname, why)))
    if item.req_level and char_level and item.req_level > char_level:
        add(("warn", "Needs level %d (you are %d)" % (item.req_level, char_level)))
    if item.unidentified:
        add(("warn", "Unidentified: identify it to see its mods"))
    if note:
        add(("info", note))
    if problem:
        res["verdict"], res["colour"] = "NOT FOR THIS BUILD", "red"
        add(("bad", problem))
        return res
    if not slots:
        res["verdict"], res["colour"] = "SCORE %s" % fmt_num(sc), "blue"
        for wd, t in describe_delta(data, build, vals, {}):
            add(("good" if wd > 0 else "neg", t))
        return res
    olds = []
    for s in slots:
        txt = gear.get(s)
        if txt:
            o = parse_item(txt)
            if o:
                ov = stat_values(o, data)
                olds.append((score(ov, build), s, o, ov))
                continue
        olds.append((None, s, None, {}))
    empty = [s for sc_, s, o, ov in olds if sc_ is None]
    saved = [r for r in olds if r[0] is not None]
    if not saved:
        res["verdict"], res["colour"] = "NO SAVED %s" % SLOT_NAMES[empty[0]].upper(), "blue"
        add(("info", "Score %s. Ctrl+C what you wear there, then 'Save as %s'"
             % (fmt_num(sc), SLOT_NAMES[empty[0]])))
        for wd, t in describe_delta(data, build, vals, {}):
            add(("good" if wd > 0 else "neg", t))
        return res
    comps = []
    for old_sc, slot, old_item, old_vals in saved:
        v, c = verdict_for(sc - old_sc, old_sc)
        comps.append({"slot": slot, "title": old_item.title(), "old": old_sc, "delta": sc - old_sc,
                      "verdict": v, "colour": c, "vals": old_vals})
    best = max(comps, key=lambda r: r["delta"])   # the one you'd gain most by replacing
    res["verdict"], res["colour"] = best["verdict"], best["colour"]
    res["compare"] = [{k: v for k, v in r.items() if k != "vals"} for r in comps]
    res["best"] = best["slot"]
    if len(slots) == 1:
        add(("info", "vs your %s: %s" % (SLOT_NAMES[best["slot"]], best["title"])))
        add(("info", "score %s -> %s" % (fmt_num(best["old"]), fmt_num(sc))))
        for wd, t in describe_delta(data, build, vals, best["vals"]):
            add(("good" if wd > 0 else "neg", t))
        return res
    # two slots (rings, or two weapons): compare with each one you've saved
    name = SLOT_NAMES[best["slot"]]
    if len(comps) > 1:
        if best["delta"] > 0:
            add(("info", "Best swap: replace your %s (%s%s score)" % (name, "+", fmt_num(best["delta"]))))
        else:
            add(("info", "Not better than either of yours"))
    for r in comps:
        mark = "  ← replace" if len(comps) > 1 and r is best and r["delta"] > 0 else ""
        add(("head", "vs %s: %s%s" % (SLOT_NAMES[r["slot"]], r["title"], mark)))
        add(("info", "score %s -> %s   %s" % (fmt_num(r["old"]), fmt_num(sc), r["verdict"].lower())))
        for wd, t in describe_delta(data, build, vals, r["vals"], limit=5):
            add(("good" if wd > 0 else "neg", t))
    for s in empty:
        add(("info", "Your %s isn't saved yet: Ctrl+C it, then 'Save as %s'" % (SLOT_NAMES[s], SLOT_NAMES[s])))
    return res


def verdict_for(delta, old_sc):
    if delta >= max(3.0, 0.08 * old_sc):
        return "UPGRADE", "green"
    if delta > 0:
        return "SLIGHT UPGRADE", "green"
    if delta > -max(3.0, 0.05 * old_sc):
        return "ABOUT THE SAME", "grey"
    return "WORSE", "red"


# ------------------------------------------------------------------- XP

def xp_safe(level):
    """Full XP while the area level is within this many levels of yours."""
    return 3 + level // 16


def xp_multiplier(char_level, area_level):
    """Share of XP you get in an area (1.0 = full). Same formula as PoE 1:
    ((L+5) / (L+5+D^2.5))^1.5, D = levels beyond the safe band, min 1%."""
    if not char_level or not area_level:
        return None
    eff = max(0, abs(char_level - area_level) - xp_safe(char_level))
    if eff == 0:
        return 1.0
    return max(0.01, ((char_level + 5.0) / (char_level + 5.0 + eff ** 2.5)) ** 1.5)


def full_xp_range(char_level):
    s = xp_safe(char_level)
    return max(1, char_level - s), char_level + s


def xp_colour_key(mult):
    if mult is None:
        return "none"
    if mult >= 0.95:
        return "full"
    if mult >= 0.7:
        return "mild"
    if mult >= 0.4:
        return "heavy"
    return "severe"


# ---------------------------------------------------------------- route

def route_for_act(data, act):
    return [st for st in data.route if st["act"] == act]


def route_rewards(data):
    """step id -> rewards in that zone (on the first visit to the zone)."""
    out, seen = {}, set()
    for st in data.route:
        k = (st["act"], st["key"])
        if k in seen:
            continue
        seen.add(k)
        rs = [r for r in data.rewards if r["act"] == st["act"] and norm_zone(r["zone"]) == st["key"]]
        if rs:
            out[st["id"]] = rs
    return out


class RouteTracker:
    """Where you are on the route. 'pos' only moves forward: entering a zone
    jumps to the next step for that zone. Clicking a step overrides it."""

    def __init__(self, data):
        self.data = data
        self.pos = -1
        self.visited = set()
        self.manual = {}
        self.endgame = False

    def to_dict(self):
        return {"pos": self.pos, "visited": sorted(self.visited), "manual": self.manual,
                "endgame": self.endgame}

    def load(self, d):
        self.pos = int(d.get("pos", -1))
        self.visited = set(d.get("visited", []))
        self.manual = {k: bool(v) for k, v in d.get("manual", {}).items()}
        self.endgame = bool(d.get("endgame", False))

    def on_area(self, zone, act, remember=True):
        """Feed one area change. Returns True if anything changed."""
        route = self.data.route
        key = norm_zone(zone)
        changed = False
        if key:
            if remember and key not in self.visited:
                self.visited.add(key)
                changed = True
            ahead = [st for st in route if st["key"] == key and st["idx"] >= self.pos]
            if act:
                ahead = [st for st in ahead if st["act"] == act] or ahead
            if ahead and ahead[0]["idx"] != self.pos:
                self.pos = ahead[0]["idx"]
                changed = True
        elif act:
            first = next((st for st in route if st["act"] == act), None)
            if first and (self.pos < 0 or route[self.pos]["act"] < act):
                self.pos = first["idx"]
                changed = True
        return changed

    def status(self, st):
        """here / done / skipped / todo"""
        m = self.manual.get(st["id"])
        if m is True:
            return "done"
        if st["idx"] == self.pos:
            return "here"
        if m is False:
            return "todo"
        if 0 <= self.pos and st["idx"] < self.pos:
            if "opt" in st["flags"] and st["key"] not in self.visited:
                return "skipped"
            return "done"
        return "todo"

    def toggle(self, st):
        self.manual[st["id"]] = self.status(st) != "done"

    def current_act(self):
        return self.data.route[self.pos]["act"] if 0 <= self.pos < len(self.data.route) else 0


# ----------------------------------------------------------------- saves

def safe_name(name):
    name = re.sub(r'[<>:"/\\|?*]', "_", name or "").strip() or "_no_character"
    return name


class Saves:
    def __init__(self, base_dir):
        self.base = base_dir
        os.makedirs(self.base, exist_ok=True)

    # settings.txt: key=value per line
    def load_settings(self):
        out = {}
        p = os.path.join(self.base, "settings.txt")
        if os.path.isfile(p):
            with open(p, encoding="utf-8-sig") as f:
                for line in f:
                    if "=" in line:
                        k, v = line.rstrip("\r\n").split("=", 1)
                        out[k.strip()] = v.strip()
        return out

    def save_settings(self, settings):
        p = os.path.join(self.base, "settings.txt")
        with open(p, "w", encoding="utf-8") as f:
            for k, v in settings.items():
                f.write("%s=%s\n" % (k, v))

    def char_dir(self, character):
        d = os.path.join(self.base, safe_name(character))
        os.makedirs(d, exist_ok=True)
        return d

    def load_progress(self, character):
        p = os.path.join(self.char_dir(character), "progress.txt")
        if not os.path.isfile(p):
            return set()
        with open(p, encoding="utf-8") as f:
            return {l.strip() for l in f if l.strip()}

    def save_progress(self, character, done):
        p = os.path.join(self.char_dir(character), "progress.txt")
        with open(p, "w", encoding="utf-8") as f:
            for rid in sorted(done):
                f.write(rid + "\n")

    def load_route(self, character):
        p = os.path.join(self.char_dir(character), "route.json")
        if not os.path.isfile(p):
            return {}
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def save_route(self, character, state):
        p = os.path.join(self.char_dir(character), "route.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(state, f)

    def load_gear(self, character):
        d = self.char_dir(character)
        gear = {}
        for s in ALL_SLOTS:
            p = os.path.join(d, "gear_%s.txt" % s)
            if os.path.isfile(p):
                with open(p, encoding="utf-8-sig") as f:
                    gear[s] = f.read()
        return gear

    def load_char_build(self, character):
        if not character:
            return ""
        p = os.path.join(self.char_dir(character), "build.txt")
        if not os.path.isfile(p):
            return ""
        with open(p, encoding="utf-8-sig") as f:
            return f.read().strip()

    # stage_picks.txt: the stage you chose to follow, one line per build: build id | place | name.
    # A build that isn't in it switches stages by itself.
    def _stage_picks(self, character):
        out = {}
        p = os.path.join(self.char_dir(character), "stage_picks.txt")
        if os.path.isfile(p):
            with open(p, encoding="utf-8-sig") as f:
                for line in f:
                    parts = [x.strip() for x in line.split("|", 2)]
                    if len(parts) == 3 and parts[1].isdigit():
                        out[parts[0]] = (int(parts[1]), parts[2])
        return out

    def load_stage_pick(self, character, build_id):
        return self._stage_picks(character).get(build_id)

    def save_stage_pick(self, character, build_id, pick):
        """pick: (place, name), or None to go back to switching by itself."""
        picks = self._stage_picks(character)
        if picks.get(build_id) == pick:
            return
        picks.pop(build_id, None)
        if pick:
            picks[build_id] = pick
        with open(os.path.join(self.char_dir(character), "stage_picks.txt"), "w", encoding="utf-8") as f:
            for bid, (i, name) in picks.items():
                f.write("%s | %d | %s\n" % (bid, i, name))

    def save_char_build(self, character, build_id):
        if not character:
            return
        with open(os.path.join(self.char_dir(character), "build.txt"), "w", encoding="utf-8") as f:
            f.write(build_id + "\n")

    def save_gear(self, character, slot, text):
        p = os.path.join(self.char_dir(character), "gear_%s.txt" % slot)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text.strip() + "\n")


# ------------------------------------------------------------ campaign

def campaign_lines(data, state, build):
    """Text lines for the campaign panel header."""
    out = []
    who = state.character or "your character"
    lvl = (" level %d" % state.char_level) if state.char_level else ""
    out.append("%s%s" % (who, lvl))
    where = state.where()
    if where:
        out.append(where)
    else:
        out.append("Waiting for the game log... enter a zone in game.")
    adv = level_advice(state.char_level, state.area_level)
    if adv:
        out.append(adv)
    return out


def build_notes(build, act):
    notes = [t for a, t in build["notes"] if a == 0]
    acts = sorted({a for a, _ in build["notes"] if a > 0})
    current = [a for a in acts if act and a <= act]
    if current:
        notes = [t for a, t in build["notes"] if a == current[-1]] + notes
    elif acts and not act:
        notes = [t for a, t in build["notes"] if a == acts[0]] + notes
    return notes


# -------------------------------------------------------------- skills

def stage_applies(cond, level, act, endgame):
    kind, n = cond
    if kind == "level":
        return level >= n
    if kind == "act":
        return endgame or act >= n
    if kind == "endgame":
        return endgame
    return kind != "pick"


def current_stage(build, level, act, endgame):
    """Index of the guide stage that fits you now: the last one whose start you've reached.
    Stages without a start ('pick') are never chosen here."""
    idx = 0
    for i, st in enumerate(build["stages"]):
        if stage_applies(st["cond"], level or 0, act or 0, endgame):
            idx = i
    return idx


def stage_start(st):
    kind, n = st["cond"]
    return {"level": "from level %d" % n, "act": "from Act %d" % n,
            "endgame": "endgame", "start": "from the start", "pick": "when you pick it"}[kind]


def plain_name(name):
    """A stage's name as it reads back from a file."""
    return " ".join(name.replace("|", "/").split())


def find_stage(build, pick):
    """Index of the stage a saved pick (place, name) means, or None. The name decides, so a pick
    survives an update that moves the stages; the place only tells apart stages with the same name."""
    if not pick:
        return None
    i, name = pick
    names = [plain_name(st["name"]) for st in build["stages"]]
    if 0 <= i < len(names) and names[i] == name:
        return i
    return names.index(name) if name in names else None


def stage_changes(build, idx):
    """What's new in stage idx compared with the one before: (new skills, {skill: new supports})."""
    stages = build["stages"]
    if idx <= 0 or idx >= len(stages):
        return set(), {}
    before = {sk["name"].lower(): {x.lower() for x in sk["supports"]} for sk in stages[idx - 1]["skills"]}
    new_skills, new_sup = set(), {}
    for sk in stages[idx]["skills"]:
        k = sk["name"].lower()
        if k not in before:
            new_skills.add(k)
        else:
            added = {x.lower() for x in sk["supports"]} - before[k]
            if added:
                new_sup[k] = added
    return new_skills, new_sup


def due_reminders(build, old_level, new_level):
    """Reminder texts for levels you just passed (old_level < L <= new_level)."""
    if not old_level or new_level <= old_level:
        return []
    return ["Level %d: %s" % (lv, t) for lv, t in build["reminders"] if old_level < lv <= new_level]


def builds_for_class(data, cls):
    c = (cls or "").strip().lower()
    return [bid for bid in data.build_order if c and c in data.builds[bid]["classes"]]


def rewards_for_act(data, act):
    return [r for r in data.rewards if r["act"] == act]


def missed_rewards(data, act, done):
    return [r for r in data.rewards if r["act"] < act and r["id"] not in done]
