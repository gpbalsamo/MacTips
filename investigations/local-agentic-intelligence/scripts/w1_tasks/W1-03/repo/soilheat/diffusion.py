"""1-D heat diffusion in a soil column with insulated (zero-flux) boundaries."""
import numpy as np


def diffuse(temp, dz, kappa, dt, nsteps):
    """Advance temperatures `temp` (K, cell centres, uniform spacing dz in m)
    by `nsteps` steps of length dt (s) with thermal diffusivity kappa (m2 s-1).

    Second-order central differences in space; zero-flux top and bottom.
    Returns a new array; `temp` is not modified.
    """
    t = np.array(temp, dtype=float)
    r = kappa * dt / dz**2
    for _ in range(nsteps):
        flux = np.zeros(t.size + 1)            # flux[i] across the face above cell i
        flux[1:-1] = t[:-1] - t[1:]
        t = t + r * (flux[:-1] - flux[1:])
    return t
