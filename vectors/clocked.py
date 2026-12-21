"""Recover a VEL vertex using the actual sample times, including collinear changes of speed.

All sequences are local to one trace. Times are seconds relative to the file origin.
Do not pass positions, heights or any auxiliary measurements.
"""

from dataclasses import dataclass

import numpy as np
from decode import forward, inverse, lookup


@dataclass
class Signal:
    t: np.ndarray
    raw: np.ndarray
    angle: np.ndarray
    speed: np.ndarray
    value: np.ndarray
    miss: np.ndarray
    residual: np.ndarray
    stats: dict


def count(a):
    return int(np.count_nonzero(a))


def clean(u):
    v = np.asarray(u, dtype=complex)
    return np.where(np.isfinite(v) & (abs(v) < 100), v, np.nan + 1j * np.nan)


def turns(t, z):
    dt = np.diff(t)
    h = np.diff(z) / dt
    a, b, c = h[:-2], h[1:-1], h[2:]
    jump = a - c
    with np.errstate(divide="ignore", invalid="ignore"):
        # Solve b-c = u*(a-c). Residual is measured in fractions of a sample.
        u = (np.conj(jump) * (b - c)).real / abs(jump) ** 2
        q = abs((b - c) - u * jump) / abs(jump)
    i = np.flatnonzero(
        (abs(jump) > 0.001) & (q < 1.0e-9) & (u > 1.0e-7) & (u < 1.0 - 1.0e-7)
    )
    w = u[i] * dt[i + 1]
    return t[i + 1] + w, z[i + 1] + a[i] * w


def assign(x):
    speed = np.rint(100 * abs(x)).astype(np.int64)
    mag = abs(abs(x) - speed / 100.0) < 1.0e-8
    a, e = lookup(x)
    # The original pilot excludes exactly 360.00. Here accept either convention.
    extra = np.abs(np.angle(x * np.exp(-360j)))
    a = np.where(extra < e, 36000, a)
    e = np.minimum(e, extra)
    angular = e < 1.0e-8
    nz = (speed > 0) & mag
    zero = abs(x) < 1.0e-10
    good = (angular & nz) | zero
    ordinary = np.abs(np.angle(x) * 180.0 / np.pi)
    plain = np.abs(ordinary - np.rint(100 * ordinary) / 100.0) * np.pi / 180.0
    shift = 0.4142135623730951
    _, wrong = lookup(x, shift)
    wrong = np.minimum(wrong, abs(np.angle(x * np.exp(-1j * (shift + 360.0)))))
    # A shift by .01 rad is a positive control for an unidentifiable degree origin.
    _, adj = lookup(x, 0.01)
    stats = dict(
        vertices=len(x),
        magnitude=count(nz),
        joint=count(nz & angular),
        ordinary=count(nz & (plain < 1.0e-8)),
        rotated=count(nz & (wrong < 1.0e-8)),
        offset=count(nz & (adj < 1.0e-8)),
        tenth=count(nz & angular & (a % 10 == 0)),
        endpoint=count(nz & angular & (a == 36000)),
        zero=count(zero),
    )
    return good, np.where(zero, -1, a), speed, stats


def restore(t, z):
    t = np.asarray(t, dtype=float)
    z = clean(z)
    if (
        t.ndim != 1
        or t.shape != z.shape
        or not np.isfinite(t).all()
        or np.any(np.diff(t) <= 0)
    ):
        raise ValueError("one finite, increasing time grid per row")
    u, x = turns(t, z)
    ok, a, s, stats = assign(x)
    u, x, a, s = u[ok], x[ok], a[ok], s[ok]
    assert np.all(np.diff(u) > 0)
    tag = forward(a, s)
    residual = abs(x - tag)
    assert np.all(residual < 1.001e-8 * (1.0 + abs(x)))
    v = inverse(a, s)
    stats.update(grid=len(z), available=count(np.isfinite(z)), knots=len(u))
    # For each proposed connection, verify *all* intervening raw samples.
    miss = np.zeros(max(0, len(u) - 1), float)
    if len(u) > 1:
        i = np.flatnonzero((t >= u[0]) & (t < u[-1]))
        left = np.searchsorted(u, t[i], side="right") - 1
        delta = abs(np.interp(t[i], u, tag) - z[i])
        np.maximum.at(miss, left, np.where(np.isfinite(delta), delta, np.inf))
    return Signal(u, tag, a, s, v, miss, residual, stats)


def edges(d, mode="faithful"):
    gaps = np.diff(d.t)
    if mode == "loose":
        return gaps <= 0.60
    if mode == "faithful":
        return (gaps <= 0.60) & (d.miss <= 1.0e-7)
    if mode == "dense":
        return (gaps <= 0.32) & (d.miss <= 1.0e-7)
    raise ValueError(mode)


def grid(d, t, mode="faithful"):
    out = np.full(len(t), np.nan + 1j * np.nan)
    if len(d.t) < 2:
        return out
    k = np.flatnonzero((t >= d.t[0]) & (t < d.t[-1]))
    take = edges(d, mode)[np.searchsorted(d.t, t[k], side="right") - 1]
    j = k[take]
    out[j] = np.interp(t[j], d.t, d.value)
    return out


def integral(t, y, q):
    # Evaluate the primitive of a piecewise-linear complex function in support.
    if len(q) == 0:
        return np.empty(0, complex)
    if len(t) < 2 or q.min() < t[0] or q.max() > t[-1]:
        raise ValueError("no extrapolation")
    i = np.searchsorted(t, q, side="right") - 1
    i = np.minimum(i, len(t) - 2)
    acc = np.r_[0j, np.cumsum((y[1:] + y[:-1]) * 0.5 * np.diff(t))]
    h = q - t[i]
    return acc[i] + h * y[i] + 0.5 * h * h * (y[i + 1] - y[i]) / (t[i + 1] - t[i])


def admissible(d, start, end, mode):
    yes = (
        (start >= d.t[0]) & (end <= d.t[-1])
        if len(d.t) >= 2
        else np.zeros(len(start), bool)
    )
    k = np.flatnonzero(yes)
    if len(k):
        left = np.searchsorted(d.t, start[k], side="right") - 1
        right = np.searchsorted(d.t, end[k], side="left")
        bad = np.r_[0, np.cumsum(~edges(d, mode))]
        yes[k] = bad[left] == bad[right]
    return yes
