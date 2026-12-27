GRAVITY = 9.80665        # m s-2
RHO_WATER = 1000.0

def pressure_head_pa(head_m):
    return RHO_WATER * GRAVITY * head_m
