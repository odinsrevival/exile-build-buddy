"""Print one version's section of CHANGELOG.md (the release page's text, which the buddy shows when
it offers the update): python tools/release_notes.py v1.2.0"""
import os
import re
import sys

tag = (sys.argv[1] if len(sys.argv) > 1 else "").strip().lstrip("vV")
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "CHANGELOG.md")
text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
m = re.search(r"(?ms)^## v?%s\b[^\n]*\n(.*?)(?=^## |\Z)" % re.escape(tag), text)
notes = m.group(1).strip() if m else ""
print(notes or "See the commits for what changed.")
