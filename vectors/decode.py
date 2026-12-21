"""Identify isolated vertices of the interpolated two-dimensional track.

Inputs are the released east and north values at the 12 Hz grid only.
All times returned are fractional grid indices. Missing intervals stay missing.
"""

from dataclasses import dataclass
import numpy as np


def cross(x, y):
    return x.real * y.imag - x.imag * y.real


def book(q=100):
    ticks = np.arange(360 * q)
    theta = np.angle(np.exp(1j * ticks / q))
    idx = np.argsort(theta)
    phi = theta[idx]
    return np.r_[phi[-1] - 2 * np.pi, phi, phi[0] + 2 * np.pi], np.r_[
        idx[-1], idx, idx[0]
    ]


ANGLE, CODE = book()
SEPARATION = float(np.min(np.diff(ANGLE)))
DIR_TOL = 5.0e-8
MAG_TOL = 1.0e-8
assert SEPARATION > 2 * DIR_TOL


def lookup(x, turn=0.0):
    y = np.angle(x * np.exp(-1j * turn))
    k = np.searchsorted(ANGLE, y)
    j = k - (abs(ANGLE[k - 1] - y) < abs(ANGLE[k] - y))
    return CODE[j], abs(y - ANGLE[j])


def inverse(angles, speeds):
    phase = np.radians(angles.astype(float) * 0.01)
    return (speeds / 360.0) * (np.sin(phase) + 1j * np.cos(phase))


def forward(angles, speeds):
    phase = angles / 100.0
    return (speeds / 100.0) * np.exp(1j * phase)


@dataclass
class Points:
    t: np.ndarray
    raw: np.ndarray
    a: np.ndarray
    s: np.ndarray
    value: np.ndarray
    stats: dict


def candidates(z):
    if z.ndim != 1:
        raise ValueError("one trace per call")
    d = np.diff(z)
    p, m, n = d[:-2], d[1:-1], d[2:]
    det = cross(p, n)
    with np.errstate(divide="ignore", invalid="ignore"):
        u = cross(m, n) / det
        v = cross(p, m) / det
        keep = (
            (abs(det) > 1.0e-5 * abs(p) * abs(n))
            & (u >= -1.0e-4)
            & (v >= -1.0e-4)
            & (abs(u + v - 1) < 0.01)
        )
    j = np.flatnonzero(keep)
    x = z[j + 1] + u[j] * p[j]
    return j + 1 + u[j], x


def decode(z):
    z = np.asarray(z, dtype=complex)
    z = np.where((abs(z) < 100) & np.isfinite(z), z, np.nan + 1j * np.nan)
    t, x = candidates(z)
    h, r = lookup(x)
    _, r2 = lookup(x, 0.4142135623730951)
    speed = np.rint(100 * abs(x)).astype(np.int32)
    ok = (speed > 0) & (abs(abs(x) - speed / 100.0) < MAG_TOL)
    ordinary = np.mod(np.angle(x) * 180 / np.pi, 360.0)
    direct = abs(ordinary - np.rint(100 * ordinary) / 100.0) * np.pi / 180.0
    good = ok & (r < DIR_TOL)
    count = lambda v: int(np.count_nonzero(v))
    stats = dict(
        valid=count(np.isfinite(z)),
        candidates=len(x),
        magnitude=count(ok),
        unusual=count(good),
        rotated=count(ok & (r2 < DIR_TOL)),
        ordinary=count(ok & (direct < DIR_TOL)),
    )
    t, x, h, s = t[good], x[good], h[good], speed[good]
    assert np.all(abs(x - forward(h, s)) <= MAG_TOL + DIR_TOL * abs(x) + 1.0e-12)
    if len(t):
        idx = np.argsort(t, kind="stable")
        k = idx[np.r_[True, np.diff(t[idx]) > 1.0e-3]]
        t, x, h, s = t[k], x[k], h[k], s[k]
    stats["knots"] = len(t)
    return Points(t, x, h, s, inverse(h, s), stats)


def onto(seq, n, max_gap=9.01):
    out = np.full(n, np.nan + 1j * np.nan)
    if len(seq.t) < 2:
        return out
    grid = np.arange(n)
    i = np.searchsorted(seq.t, grid, side="right")
    k = np.flatnonzero((i > 0) & (i < len(seq.t)))
    hi = i[k]
    k = k[seq.t[hi] - seq.t[hi - 1] <= max_gap]
    out[k] = np.interp(k, seq.t, seq.value)
    return out
