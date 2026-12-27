"""Scalar Kalman filter analysis step for soil moisture."""


def analysis(xb, pb, y, r):
    """Combine a background xb (variance pb) with an observation y (variance r).
    Observation operator is the identity. Returns (xa, pa)."""
    gain = pb / (pb + r)
    xa = xb - gain * (y - xb)
    pa = (1.0 - gain) * pb
    return xa, pa
