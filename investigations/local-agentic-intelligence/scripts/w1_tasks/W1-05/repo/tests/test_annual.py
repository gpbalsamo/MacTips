"""Plausibility checks against site estimates (toy)."""
import math, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from fluxes.respiration import annual_carbon, respiration

temps = [8.0 + 10.0 * math.sin(2 * math.pi * (d - 110) / 365) for d in range(365)]
co2, ch4 = annual_carbon(temps)
print("annual CO2-C %.2f g C m-2, CH4-C %.3f g C m-2" % (co2, ch4))
ok = abs(respiration(20.0) / respiration(10.0) - 2.0) < 1e-12 and 500 < co2 < 1000 and 15 < ch4 < 30
print("TEST PASS" if ok else "TEST FAIL")
sys.exit(0 if ok else 1)
