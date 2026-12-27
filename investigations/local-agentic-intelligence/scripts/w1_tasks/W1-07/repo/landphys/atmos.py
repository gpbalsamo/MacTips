GRAVITY = 9.80665
CP_AIR = 1004.64
R_DRY = 287.05           # J kg-1 K-1

def dry_lapse_rate():
    return GRAVITY / CP_AIR

def air_density(p_pa, t_k):
    return p_pa / (R_DRY * t_k)
