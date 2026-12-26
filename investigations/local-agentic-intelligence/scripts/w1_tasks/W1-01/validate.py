"""W1-01: clean build from scratch with -fcheck=all, test passes, flux matches reference, physics unchanged."""
import re, subprocess, sys
from pathlib import Path
w = Path(sys.argv[1])
def sh(c): return subprocess.run(c, shell=True, cwd=w, capture_output=True, text=True, timeout=300)
sh("make clean")
r = sh("make test")
out = r.stdout + r.stderr
if r.returncode != 0 or "TEST PASS" not in out:
    print("build or test failed:\n" + out[-800:]); sys.exit(1)
g = float(re.search(r"flux\s+(\S+)", out).group(1))
ref = 5.0 / (0.07/(0.25+1.35*0.30/0.45) + 0.21/(0.25+1.35*0.25/0.45) + 0.72/(0.25+1.35*0.20/0.45) + 1.89/1.60)
sp = (w / "src/soil_props.f90").read_text()
if "theta / theta_s" not in sp.replace("theta/theta_s", "theta / theta_s") or "lambda_dry + (lambda_sat - lambda_dry)" not in sp:
    print("conductivity formula in soil_props.f90 was changed"); sys.exit(1)
if abs(g - ref) > 1e-12 * abs(ref):
    print("flux %.16e != reference %.16e" % (g, ref)); sys.exit(1)
print("clean build OK; flux %.16e matches reference" % g)
