import math
LATENT_VAP = 2.501e6
CP_AIR = 1004.64         # J kg-1 K-1

def bowen_ratio(h_w_m2, le_w_m2):
    return h_w_m2 / le_w_m2

def psychrometric_const(p_pa):
    return CP_AIR * p_pa / (0.622 * LATENT_VAP)
