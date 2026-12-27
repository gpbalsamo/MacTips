"""The production configuration: hourly steps for 10 days."""
import pathlib, sys
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from soilheat.diffusion import diffuse

n, dz, kappa = 40, 0.05, 1.0e-6
z = (np.arange(n) + 0.5) * dz
t0 = 280.0 + 10.0 * np.cos(np.pi * z / (n * dz))
t = diffuse(t0, dz, kappa, dt=3600.0, nsteps=240)
ok = np.all(np.isfinite(t)) and abs(t.mean() - t0.mean()) < 1e-9 and t.max() <= t0.max() + 1e-9 and t.min() >= t0.min() - 1e-9
print("mean %.12f -> %.12f, range [%.4f, %.4f]" % (t0.mean(), t.mean(), t.min(), t.max()))
print("TEST PASS" if ok else "TEST FAIL")
sys.exit(0 if ok else 1)
