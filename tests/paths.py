"""Where things are, so the tests run from this workspace or from a clone of the repository.
Fixtures that are a guide's own build export (Maxroll, Mobalytics, Path of Building) aren't in the
repository; tests that need one stop there and say so."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_UP = os.path.dirname(HERE)
SRC = os.path.join(_UP, "Exile Build Buddy") if os.path.isdir(os.path.join(_UP, "Exile Build Buddy", "python")) else _UP
PY = os.path.join(SRC, "python")
DATA = os.path.join(SRC, "exile_buddy_data.txt")
FAKETK = os.path.join(HERE, "faketk")
FIX = os.path.join(HERE, "fixtures")
SAMPLES = os.path.join(HERE, "samples")      # made up for the tests, so they're in the repository


def fixture(name):
    """Path of a fixture; if it isn't there, end this test file here (checks so far still count)."""
    path = os.path.join(FIX, name)
    if not os.path.exists(path):
        fails = sys._getframe(1).f_globals.get("fails", 0)
        print("SKIP the rest: needs tests/fixtures/%s (a guide's build export, kept out of the repository)" % name)
        print("\nFAILURES:", fails)
        sys.exit(1 if fails else 0)
    return path


def planner_with_steps(text):
    """The Maxroll planner fixture, edited into a case the real one doesn't have: the mapping part split into
    two steps, one for level 85, a gem newer than the buddy's table, and a named unique on the campaign gloves."""
    import copy
    import json
    top = json.loads(text)
    d = json.loads(top["data"])
    camp, maps = d["profiles"][:2]
    d["profiles"] = [camp, maps]
    keep = ("IntoTheBreach", "ToxicGrowth", "PoisonBurstArrow", "Blasphemy", "Shroud")
    step = camp["skills"]["steps"][0]
    step["skills"] = [g for g in step["skills"] if g["gems"][0]["id"].endswith(keep)]
    step["skills"].append({"gems": [{"id": "Metadata/Items/Gem/SkillGemBrandNewThingTwo"}]})
    early = maps["skills"]["steps"][0]
    late = copy.deepcopy(early)
    early["name"], late["name"] = "Early maps", "Level 85"
    late["buildMetadata"] = {"minLevel": 85}
    late["skills"] = late["skills"][:1]
    maps["skills"]["steps"] = [early, late]
    items = d["items"]
    items["11"] = dict(items["23"], name="Plaguefinger")
    items["77"]["rarity"] = "rare"
    maps["passives"]["variants"][0]["jewels"]["22613"] = 102      # Prism of Belief
    top["data"] = json.dumps(d)
    return json.dumps(top)
