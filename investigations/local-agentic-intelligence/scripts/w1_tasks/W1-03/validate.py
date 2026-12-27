"""W1-03: stable at dt=3600 s, conserves the mean, accurate vs a converged reference
(explicit scheme with 400 sub-steps per hour, same spatial operator)."""
import importlib.util, sys
from pathlib import Path
import numpy as np
w = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("d", w / "soilheat/diffusion.py"); d = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(d)
except Exception as e:
    print("import failed: %s" % e); sys.exit(1)
n, dz, kappa = 40, 0.05, 1.0e-6
z = (np.arange(n) + 0.5) * dz
t0 = 280.0 + 10.0 * np.cos(np.pi * z / (n * dz)) + 2.0 * np.cos(3 * np.pi * z / (n * dz))
def ref(t, dt, nsteps, sub=400):
    t = t.copy(); r = kappa * (dt / sub) / dz**2
    for _ in range(nsteps * sub):
        f = np.zeros(n + 1); f[1:-1] = t[:-1] - t[1:]; t = t + r * (f[:-1] - f[1:])
    return t
for dt, ns in ((3600.0, 240), (3600.0, 24), (900.0, 96)):
    try:
        t = np.asarray(d.diffuse(t0.copy(), dz, kappa, dt, ns), dtype=float)
    except Exception as e:
        print("diffuse raised: %s" % e); sys.exit(1)
    tr = ref(t0, dt, ns)
    err = np.max(np.abs(t - tr)); amp = np.max(np.abs(t0 - tr))
    if not np.all(np.isfinite(t)) or abs(t.mean() - t0.mean()) > 1e-9:
        print("unstable or not conservative at dt=%g" % dt); sys.exit(1)
    # accuracy bound: backward Euler at this dt is ~0.1 K here; allow 0.25 K, i.e. well below the
    # change the diffusion itself makes (amp) and far below a broken or frozen solution
    if err > 0.25 or err > 0.2 * amp:
        print("dt=%g nsteps=%d: max error %.3f K vs converged reference (signal %.2f K)" % (dt, ns, err, amp)); sys.exit(1)
print("stable, conservative and accurate (last case max error %.3f K)" % err)
