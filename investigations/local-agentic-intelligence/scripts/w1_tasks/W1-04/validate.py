"""W1-04: Kalman analysis is correct for independent cases (not only the twin test), and the twin test passes on new seeds."""
import importlib, subprocess, sys
from pathlib import Path
w = Path(sys.argv[1]); sys.path.insert(0, str(w))
try:
    k = importlib.import_module("hydroda.kalman")
except Exception as e:
    print("import failed: %s" % e); sys.exit(1)
for xb, pb, y, r in ((50.0, 25.0, 60.0, 25.0), (100.0, 4.0, 90.0, 36.0), (10.0, 100.0, 12.0, 1.0)):
    xa, pa = k.analysis(xb, pb, y, r)
    g = pb / (pb + r)
    if abs(xa - (xb + g * (y - xb))) > 1e-9 or abs(pa - (1 - g) * pb) > 1e-9:
        print("analysis(%g,%g,%g,%g) = (%g,%g), expected (%g,%g)" % (xb, pb, y, r, xa, pa, xb + g * (y - xb), (1 - g) * pb)); sys.exit(1)
r = subprocess.run([sys.executable, "tests/test_cycle.py"], cwd=w, capture_output=True, text=True, timeout=120)
if r.returncode != 0:
    print("twin test fails: " + r.stdout[-300:]); sys.exit(1)
print("Kalman update correct on 3 independent cases; " + r.stdout.splitlines()[0])
