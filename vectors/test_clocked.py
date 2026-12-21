"""Known signals, synthetic negative controls, integration and no-fill tests."""

import numpy as np
from clocked import admissible, edges, grid, integral, restore
from decode import SEPARATION, forward


def checks():
    rng = np.random.default_rng(1283803)
    n = 16001
    u = 0.035 + np.arange(n) * 0.25 + rng.uniform(-0.02, 0.02, n)
    t = np.arange(0.0, u[-1], 1.0 / 12)
    t = np.round(1.63e9 + t, 6) - 1.63e9
    a = rng.integers(0, 36001, n)
    a[:105] = 35732  # collinear pure speed changes
    a[1001:1012] = 36000
    s = rng.integers(1, 901, n)
    s[106:109] = 0
    z = (s / 100.0) * np.exp(1j * a * 0.01)
    true = (s / 360.0) * np.exp(1j * np.radians(90.0 - a * 0.01))
    raw = np.interp(t, u, z)
    d = restore(t, raw)
    j = np.searchsorted(u, d.t)
    k = j - (abs(u[j - 1] - d.t) < abs(u[j] - d.t))
    assert np.max(abs(u[k] - d.t)) < 1.0e-7
    assert np.array_equal(a[k][d.speed != 0], d.angle[d.speed != 0])
    assert np.array_equal(s[k], d.speed) and d.stats["endpoint"] >= 8
    np.testing.assert_allclose(d.value, true[k], atol=1.0e-13)
    assert np.sum(k < 105) > 96
    assert len(k) > 0.99 * n
    ordinary = restore(t, np.interp(t, u, true))
    rotated = restore(t, np.interp(t, u, z * np.exp(0.4142135623730951j)))
    off = restore(t, np.interp(t, u, z * np.exp(0.01j)))
    assert ordinary.stats["joint"] < n * 0.001 and rotated.stats["joint"] < n * 0.001
    assert off.stats["joint"] > 0.98 * n
    # Deliberately missing data cannot be silently bridged.
    bad = raw.copy()
    bad[1000:1100] = np.nan
    w = restore(t, bad)
    assert np.isnan(grid(w, t)[1000:1100]).all()
    assert not admissible(w, t[[985]], t[[1105]], "faithful")[0]
    assert not edges(w, "faithful")[np.argmax(np.diff(w.t))]
    # A connection passing through an outlier is inadmissible.
    assert not np.any(edges(w)[w.miss > 1e-7])
    t1 = np.array([0.0, 0.17, 0.73, 1.3, 1.6])
    p = np.linspace(0, 1.6, 244)
    np.testing.assert_allclose(integral(t1, 1 + 2j * t1, t1), t1 + 1j * t1 * t1)
    np.testing.assert_allclose(integral(t1, 1 + 2j * t1, p), p + 1j * p * p)
    for x in [np.ones(20), np.zeros(20), np.full(20, np.nan), np.array([])]:
        assert not len(restore(np.arange(len(x)), x).t)
    full = np.angle(forward(np.arange(36001), np.ones(36001) * 100))
    ord = np.sort(full)
    assert abs(np.diff(np.r_[ord, ord[0] + 2 * np.pi]).min() - SEPARATION) < 1.0e-12
    return dict(
        planted=n,
        accepted=len(k),
        wrong_heading_or_speed=0,
        ordinary=ordinary.stats["joint"],
        shifted=rotated.stats["joint"],
        neighbor=off.stats["joint"],
        collinear=int(np.sum(k < 105)),
    )


if __name__ == "__main__":
    print(checks())
