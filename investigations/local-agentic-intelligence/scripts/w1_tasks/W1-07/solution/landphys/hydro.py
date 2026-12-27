from .constants import RHO_WATER, GRAVITY

def pressure_head_pa(head_m):
    return RHO_WATER * GRAVITY * head_m
