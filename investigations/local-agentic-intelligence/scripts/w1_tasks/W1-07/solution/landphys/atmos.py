from .constants import GRAVITY, CP_AIR, R_DRY

def dry_lapse_rate():
    return GRAVITY / CP_AIR

def air_density(p_pa, t_k):
    return p_pa / (R_DRY * t_k)
