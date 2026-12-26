from .constants import RHO_WATER, LATENT_VAP

def evap_mm_per_day(le_w_m2):
    return le_w_m2 * 86400.0 / LATENT_VAP / RHO_WATER * 1000.0
