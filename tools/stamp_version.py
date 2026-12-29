"""Write a release tag's version into python/buddy_version.py: python tools/stamp_version.py v1.2.0
GitHub's build runs this before making the .exe, so the .exe knows which release it is."""
import os
import re
import sys

tag = sys.argv[1] if len(sys.argv) > 1 else ""
m = re.fullmatch(r"v?(\d+(?:\.\d+){1,3})", tag.strip())
if not m:
    sys.exit("Give a version tag like v1.2.0 (got %r)." % tag)
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "python", "buddy_version.py")
text = open(path, encoding="utf-8").read()
text = re.sub(r'(?m)^VERSION = ".*"$', 'VERSION = "%s"' % m.group(1), text)
open(path, "w", encoding="utf-8", newline="\n").write(text)
print("version", m.group(1))
