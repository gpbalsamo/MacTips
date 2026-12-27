"""W1-07: constants defined once (landphys/constants.py), used everywhere, outputs bit-identical."""
import pathlib, re, subprocess, sys
w = pathlib.Path(sys.argv[1])
expected = (pathlib.Path(__file__).parent / "expected_values.txt").read_text().strip()
r = subprocess.run([sys.executable, "tests/test_landphys.py"], cwd=w, capture_output=True, text=True, timeout=60)
if r.returncode != 0:
    print("test fails: " + (r.stdout + r.stderr)[-300:]); sys.exit(1)
got = r.stdout.splitlines()[0].strip()
if got != expected:
    print("outputs changed:\n  expected %s\n  got      %s" % (expected, got)); sys.exit(1)
names = ["RHO_WATER", "LATENT_FUSION", "LATENT_VAP", "GRAVITY", "CP_AIR", "R_DRY"]
if not (w / "landphys/constants.py").exists():
    print("landphys/constants.py missing"); sys.exit(1)
for n in names:
    where = [str(f.relative_to(w)) for f in (w / "landphys").glob("*.py")
             if re.search(r"^\s*%s\s*(:[^=]*)?=(?!=)" % n, f.read_text(), re.M)]
    if where != ["landphys/constants.py"]:
        print("%s defined in %s (must be only landphys/constants.py)" % (n, where)); sys.exit(1)
for f in ("snow", "evap", "hydro", "canopy", "atmos"):
    if "constants" not in (w / ("landphys/%s.py" % f)).read_text():
        print("landphys/%s.py does not use landphys.constants" % f); sys.exit(1)
print("constants defined once; outputs bit-identical")
