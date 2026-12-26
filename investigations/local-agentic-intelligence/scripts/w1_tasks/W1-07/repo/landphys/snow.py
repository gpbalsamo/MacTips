RHO_WATER = 1000.0      # kg m-3
LATENT_FUSION = 3.337e5  # J kg-1

def melt_mm(energy_j_m2):
    """Snowmelt (mm water) from available energy."""
    return energy_j_m2 / LATENT_FUSION / RHO_WATER * 1000.0
