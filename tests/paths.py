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


def fixture(name):
    """Path of a fixture; if it isn't there, end this test file here (checks so far still count)."""
    path = os.path.join(FIX, name)
    if not os.path.exists(path):
        fails = sys._getframe(1).f_globals.get("fails", 0)
        print("SKIP the rest: needs tests/fixtures/%s (a guide's build export, kept out of the repository)" % name)
        print("\nFAILURES:", fails)
        sys.exit(1 if fails else 0)
    return path
