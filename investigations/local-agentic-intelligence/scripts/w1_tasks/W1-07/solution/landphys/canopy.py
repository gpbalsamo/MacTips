from .constants import LATENT_VAP, CP_AIR
import math

def bowen_ratio(h_w_m2, le_w_m2):
    return h_w_m2 / le_w_m2

def psychrometric_const(p_pa):
    return CP_AIR * p_pa / (0.622 * LATENT_VAP)
