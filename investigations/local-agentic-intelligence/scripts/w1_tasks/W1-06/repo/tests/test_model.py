import pathlib, sys
import numpy as np
root = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from emulator.model import fit, load, predict

def test_shapes_and_range():
    X, y = load(root / "data/train.csv")
    m = fit(X, y)
    p = predict(m, X)
    assert p.shape == y.shape and p.min() >= 0 and p.max() <= 1

if __name__ == "__main__":
    test_shapes_and_range(); print("TEST PASS")
