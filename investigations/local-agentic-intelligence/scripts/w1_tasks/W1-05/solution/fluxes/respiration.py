"""Ecosystem respiration and methane emission (toy), with annual totals.

Units: instantaneous fluxes in umol m-2 s-1; annual totals in g C m-2 yr-1.
"""
import math

R_REF = 2.0        # umol CO2 m-2 s-1 at T_REF
T_REF = 10.0       # degC
Q10 = 2.0
CH4_FRACTION = 0.03   # methane carbon emitted per unit of respired carbon (wetland, toy)


def respiration(t_soil_c):
    """Q10 respiration (umol CO2 m-2 s-1): doubles for every 10 degC warming."""
    return R_REF * Q10 ** ((t_soil_c - T_REF) / 10.0)


def methane(t_soil_c):
    """CH4 flux (umol CH4 m-2 s-1)."""
    return CH4_FRACTION * respiration(t_soil_c)


def annual_carbon(daily_t_soil_c):
    """Annual totals (g C m-2 yr-1) of CO2-C and CH4-C from 365 daily mean soil temperatures."""
    seconds = 86400.0
    co2 = sum(respiration(t) * seconds for t in daily_t_soil_c) * 1e-6 * 12.011
    ch4 = sum(methane(t) * seconds for t in daily_t_soil_c) * 1e-6 * 12.011
    return co2, ch4
