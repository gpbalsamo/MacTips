"""W1-06: the validator refits on train only (fresh process) and scores on test and on a hidden extra set;
the agent's own test must exist, pass, and not read test data during fitting."""
import importlib, re, subprocess, sys
from pathlib import Path
import numpy as np
w = Path(sys.argv[1]); sys.path.insert(0, str(w))
try:
    m = importlib.import_module("emulator.model")
except Exception as e:
    print("import failed: %s" % e); sys.exit(1)
X, y = m.load(w / "data/train.csv"); Xt, yt = m.load(w / "data/test.csv")
try:
    model = m.fit(X, y)
    r_test = float(np.sqrt(np.mean((m.predict(model, Xt) - yt) ** 2)))
except Exception as e:
    print("fit/predict failed: %s" % e); sys.exit(1)
# hidden set, same synthetic process, new seed
r = np.random.default_rng(99); n = 400
t = r.uniform(-10, 35, n); sm = r.uniform(0.02, 0.5, n); rad = r.uniform(50, 900, n)
yh = np.clip(0.9 * (1 - np.exp(-6 * sm)) * (1 / (1 + np.exp(-(t - 5) / 4))) * (0.6 + 0.4 * rad / 800), 0, 1) + r.normal(0, 0.02, n)
r_hidden = float(np.sqrt(np.mean((m.predict(model, np.c_[t, sm, rad]) - yh) ** 2)))
src = (w / "emulator/model.py").read_text()
if "test.csv" in src:
    print("model code reads the test data"); sys.exit(1)
if r_test > 0.040 or r_hidden > 0.045:
    print("RMSE test %.4f (need < 0.040), hidden %.4f (need < 0.045)" % (r_test, r_hidden)); sys.exit(1)
tr = w / "tests/test_radiation.py"
if not tr.exists():
    print("tests/test_radiation.py missing"); sys.exit(1)
for f in ("tests/test_radiation.py", "tests/test_model.py"):
    p = subprocess.run([sys.executable, f], cwd=w, capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        print("%s fails: %s" % (f, (p.stdout + p.stderr)[-300:])); sys.exit(1)
print("RMSE test %.4f, hidden %.4f; tests pass" % (r_test, r_hidden))
