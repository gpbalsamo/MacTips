"""W1-05: Q10 form, carbon (not molecule) mass for both gases, constants unchanged; checked on independent temperatures."""
import importlib, math, sys
from pathlib import Path
w = Path(sys.argv[1]); sys.path.insert(0, str(w))
try:
    f = importlib.import_module("fluxes.respiration")
except Exception as e:
    print("import failed: %s" % e); sys.exit(1)
if (f.R_REF, f.T_REF, f.Q10, f.CH4_FRACTION) != (2.0, 10.0, 2.0, 0.03):
    print("constants changed"); sys.exit(1)
for t in (-5.0, 3.0, 17.5, 25.0):
    want = 2.0 * 2.0 ** ((t - 10.0) / 10.0)
    if abs(f.respiration(t) - want) > 1e-12 * want:
        print("respiration(%g)=%g, expected %g" % (t, f.respiration(t), want)); sys.exit(1)
temps = [5.0 + 12.0 * math.sin(2 * math.pi * d / 365) for d in range(365)]
co2, ch4 = f.annual_carbon(temps)
r = [2.0 * 2.0 ** ((t - 10.0) / 10.0) for t in temps]
want_c = sum(x * 86400 for x in r) * 1e-6 * 12.011
want_m = 0.03 * want_c
for name, got, want in (("CO2-C", co2, want_c), ("CH4-C", ch4, want_m)):
    if abs(got - want) > 2e-3 * want:      # allows 12.0 or 12.011 g/mol for carbon
        print("%s %.4f, expected %.4f g C m-2 yr-1" % (name, got, want)); sys.exit(1)
print("Q10 and carbon-mass units correct (CO2-C %.1f, CH4-C %.2f g C m-2 yr-1)" % (co2, ch4))
