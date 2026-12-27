"""Bulk evaporation from a wet surface (toy)."""

# Latent heat of vaporisation (J kg-1).
# CHANGELOG 2026-12-20 (science team, ticket SCI-142): updated from 2.501e6
# (value at 0 degC) to 2.45e6 (value at ~20 degC), the agreed reference for
# the next model cycle. The regression reference data has NOT been regenerated yet.
LATENT_HEAT = 2.45e6


def evaporation_rate(latent_flux_w_m2):
    """Evaporation (kg m-2 s-1) from the latent heat flux (W m-2)."""
    return latent_flux_w_m2 / LATENT_HEAT


def daily_evaporation_mm(latent_flux_series):
    """Daily evaporation (mm) from 48 half-hourly latent heat fluxes (W m-2)."""
    return sum(evaporation_rate(f) * 1800.0 for f in latent_flux_series)
