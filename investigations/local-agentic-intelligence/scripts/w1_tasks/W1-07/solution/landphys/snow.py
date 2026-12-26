from .constants import RHO_WATER, LATENT_FUSION

def melt_mm(energy_j_m2):
    """Snowmelt (mm water) from available energy."""
    return energy_j_m2 / LATENT_FUSION / RHO_WATER * 1000.0
