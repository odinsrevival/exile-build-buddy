"""Run every test file; exit 1 if any check fails. python tests/run_all.py
With --full, a part skipped because tests/fixtures is missing also counts as a failure: use it before a release."""
import glob
import os
import re
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
full = "--full" in sys.argv[1:]
bad = 0
for path in sorted(glob.glob(os.path.join(here, "test_*.py"))):
    r = subprocess.run([sys.executable, path], cwd=here, capture_output=True, text=True)
    out = r.stdout + r.stderr
    m = re.findall(r"FAILURES: (\d+)", out)
    fails = int(m[-1]) if m else -1
    skipped = "SKIP the rest" in out
    ok = r.returncode == 0 and fails == 0 and not (full and skipped)
    print("%-24s %s%s" % (os.path.basename(path), "ok" if ok else "FAILED", "  (part skipped: fixture missing)" if skipped else ""))
    if not ok:
        bad += 1
        print("\n".join(line for line in out.splitlines() if line.startswith("FAIL") or "Error" in line)[-3000:])
sys.exit(1 if bad else 0)
