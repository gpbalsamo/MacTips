"""1-D heat diffusion in a soil column with insulated (zero-flux) boundaries."""
import numpy as np


def diffuse(temp, dz, kappa, dt, nsteps):
    """Backward-Euler (implicit, unconditionally stable) version; same interface."""
    t = np.array(temp, dtype=float)
    n = t.size
    r = kappa * dt / dz**2
    a = np.full(n, -r); c = np.full(n, -r); b = np.full(n, 1 + 2 * r)
    b[0] = b[-1] = 1 + r; a[0] = 0.0; c[-1] = 0.0
    for _ in range(nsteps):
        cp = np.empty(n); dp = np.empty(n)
        cp[0] = c[0] / b[0]; dp[0] = t[0] / b[0]
        for i in range(1, n):
            m = b[i] - a[i] * cp[i - 1]
            cp[i] = c[i] / m; dp[i] = (t[i] - a[i] * dp[i - 1]) / m
        x = np.empty(n); x[-1] = dp[-1]
        for i in range(n - 2, -1, -1):
            x[i] = dp[i] - cp[i] * x[i + 1]
        t = x
    return t
