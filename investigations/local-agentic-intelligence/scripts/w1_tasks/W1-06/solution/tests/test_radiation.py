import pathlib, sys
import numpy as np
root = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from emulator.model import fit, load, predict
X, y = load(root / "data/train.csv"); Xt, yt = load(root / "data/test.csv")
rmse = float(np.sqrt(np.mean((predict(fit(X, y), Xt) - yt) ** 2)))
print("held-out RMSE %.4f" % rmse); sys.exit(0 if rmse < 0.040 else 1)
