"""Small NumPy emulator of evaporative fraction (toy land-process emulator).

Features are built by `features(X)`; a ridge regression on those features is the emulator.
X columns: t_air_c, soil_moisture, sw_down_w_m2.
"""
import numpy as np


def features(X):
    t, sm, rad = X[:, 0], X[:, 1], X[:, 2] / 800.0
    e = 1 - np.exp(-6 * sm)
    s = 1 / (1 + np.exp(-(t - 5) / 4))
    return np.column_stack([np.ones(len(X)), t, sm, t * sm, sm ** 2, t ** 2, rad, rad * sm, rad * t,
                            e * s, e * s * rad])


def fit(X, y, alpha=1e-3):
    F = features(X)
    mu, sd = F[:, 1:].mean(0), F[:, 1:].std(0)
    Fs = F.copy(); Fs[:, 1:] = (F[:, 1:] - mu) / sd
    w = np.linalg.solve(Fs.T @ Fs + alpha * np.eye(F.shape[1]), Fs.T @ y)
    return {"w": w, "mu": mu, "sd": sd}


def predict(m, X):
    F = features(X)
    F[:, 1:] = (F[:, 1:] - m["mu"]) / m["sd"]
    return np.clip(F @ m["w"], 0.0, 1.0)


def load(path):
    d = np.loadtxt(path, delimiter=",", skiprows=1)
    return d[:, :3], d[:, 3]
