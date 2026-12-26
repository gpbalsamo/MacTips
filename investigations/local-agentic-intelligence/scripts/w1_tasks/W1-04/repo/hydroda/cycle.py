"""Assimilation cycle: forecast with the bucket model, analyse when observed."""
from .bucket import step
from .kalman import analysis


def run(s0, p0, forcing, obs, obs_var, q_var=4.0):
    """forcing: list of (precip, pet); obs: dict day -> observed storage (mm).
    Model error variance q_var is added at each forecast step. Returns analyses."""
    s, p, out = s0, p0, []
    for day, (pr, pet) in enumerate(forcing):
        s = step(s, pr, pet)
        p = p + q_var
        if day in obs:
            s, p = analysis(s, p, obs[day], obs_var)
        out.append(s)
    return out
