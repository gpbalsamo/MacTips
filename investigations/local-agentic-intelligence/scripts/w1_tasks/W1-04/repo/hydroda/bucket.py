"""Single-bucket soil moisture model (toy): S' = P - ET(S) - Q(S)."""


def step(s, precip, pet, smax=150.0, k=0.02):
    """One daily step of storage s (mm): evapotranspiration scales with s/smax,
    drainage is linear above field capacity (0.6 smax)."""
    et = pet * min(s / smax, 1.0)
    q = k * max(s - 0.6 * smax, 0.0)
    return min(max(s + precip - et - q, 0.0), smax)
