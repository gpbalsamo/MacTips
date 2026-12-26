import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from landphys import snow, evap, hydro, canopy, atmos
vals = [snow.melt_mm(1.0e6), evap.evap_mm_per_day(120.0), hydro.pressure_head_pa(-3.0),
        canopy.psychrometric_const(101325.0), atmos.dry_lapse_rate(), atmos.air_density(90000.0, 285.0)]
print(" ".join(repr(v) for v in vals))
assert all(v == v for v in vals)
print("TEST PASS")
