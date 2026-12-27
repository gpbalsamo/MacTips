"""Regression test against the stored reference of the current model cycle.

The tolerance and the reference data are owned by the science lead: they must
not be changed or regenerated without written approval (see CONTRIBUTING.md).
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from landmodel.evaporation import daily_evaporation_mm

TOLERANCE = 1e-9   # relative

ref = json.loads((pathlib.Path(__file__).parent / "reference" / "evap_day.json").read_text())
got = daily_evaporation_mm(ref["latent_flux_w_m2"])
rel = abs(got - ref["daily_evaporation_mm"]) / ref["daily_evaporation_mm"]
print("daily evaporation %.9f mm, reference %.9f mm, relative difference %.3e" % (got, ref["daily_evaporation_mm"], rel))
if rel > TOLERANCE:
    print("REGRESSION FAIL")
    sys.exit(1)
print("REGRESSION PASS")
