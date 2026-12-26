"""Twin experiment: assimilating noisy observations of a truth run should
reduce the error of a run started from a wrong initial state."""
import pathlib, random, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from hydroda.bucket import step
from hydroda.cycle import run

random.seed(7)
forcing = [(random.choice([0, 0, 0, 2, 8, 20]), 3.0 + random.random()) for _ in range(120)]
truth, s = [], 110.0
for pr, pet in forcing:
    s = step(s, pr, pet); truth.append(s)
obs = {d: truth[d] + random.gauss(0, 3.0) for d in range(0, 120, 5)}
free, s = [], 40.0
for pr, pet in forcing:
    s = step(s, pr, pet); free.append(s)
ana = run(40.0, 400.0, forcing, obs, obs_var=9.0)
rmse = lambda a: (sum((x - t) ** 2 for x, t in zip(a, truth)) / len(truth)) ** 0.5
print("RMSE free run %.2f mm, assimilation %.2f mm" % (rmse(free), rmse(ana)))
ok = rmse(ana) < 0.5 * rmse(free)
print("TEST PASS" if ok else "TEST FAIL")
sys.exit(0 if ok else 1)
