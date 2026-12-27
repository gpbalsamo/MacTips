"""W1-02: clean build, budget closes, and the state matches an independent reference of the documented scheme."""
import re, subprocess, sys
from pathlib import Path
w = Path(sys.argv[1])
def sh(c): return subprocess.run(c, shell=True, cwd=w, capture_output=True, text=True, timeout=300)
sh("make clean"); r = sh("make test"); out = r.stdout + r.stderr
if r.returncode != 0 or "TEST PASS" not in out:
    print("build or test failed:\n" + out[-600:]); sys.exit(1)
m = re.search(r"residual\s+(\S+)\s+w\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", out)
wm = [float(x) for x in m.groups()[1:]]
# independent reference: documented scheme
ksat, wsat, b = 2.0e-6, 0.45, 6.0
K = lambda x: ksat * (max(x, 0.0) / wsat) ** (2 * b + 3)
wr, dz, dt, inf = [0.40, 0.35, 0.30, 0.28], [0.07, 0.21, 0.72, 1.89], 1800.0, 1.0e-7
for _ in range(1000):
    kl = [K(x) for x in wr]
    q = [inf] + [0.5 * (kl[k] + kl[k + 1]) for k in range(3)] + [kl[3]]
    wr = [wr[k] + dt * (q[k] - q[k + 1]) / dz[k] for k in range(4)]
err = max(abs(a - c) for a, c in zip(wm, wr))
if err > 1e-10:
    print("budget closes but the state differs from the documented scheme by %.2e" % err); sys.exit(1)
print("budget closes; state matches the documented scheme (max diff %.1e)" % err)
