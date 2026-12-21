"""Independent forward signals and numerical invariants for the vertex decoder."""

import numpy as np
from decode import SEPARATION, decode, lookup, inverse, onto


def suite():
    h = np.arange(36000)
    phase = h.astype(float) * 0.01
    v = np.cos(phase) + 1j * np.sin(phase)
    a, err = lookup(v)
    np.testing.assert_array_equal(a, h)
    assert err.max() < 2.0e-13
    # Differences are multiples of .01 rad. Only these multiples of 2 pi can
    # be within .01 rad of a nonzero difference in the finite course alphabet.
    n = 2 * np.pi * np.arange(1, 58)
    lower = min(0.01, np.min(abs(n - np.rint(n * 100) / 100.0)))
    assert abs(lower - SEPARATION) < 2.0e-13
    np.testing.assert_allclose(
        inverse(np.array([0, 9000, 18000, 27000]), 360 * np.ones(4)),
        [1j, 1, -1j, -1],
        atol=1.0e-14,
    )
    rng = np.random.default_rng(9526)
    count = 16001
    a = rng.integers(0, 36000, count)
    b = rng.integers(1, 1800, count)
    t = 0.781 + np.arange(count) * 3.0003
    x = np.arange(int(t[-1]))

    def signal(z):
        return np.interp(x, t, z)

    knots = (b / 100) * (np.cos(a * 0.01) + 1j * np.sin(a * 0.01))
    raw = signal(knots)
    d = decode(raw)
    at = np.searchsorted(t, d.t)
    k = at - (abs(t[at - 1] - d.t) < abs(t[at] - d.t))
    assert np.max(abs(t[k] - d.t)) < 0.0002
    np.testing.assert_array_equal(d.a, a[k])
    np.testing.assert_array_equal(d.s, b[k])
    assert len(d.t) > 0.97 * count
    physical = (b / 360) * np.exp(1j * np.pi * (90.0 - 0.01 * a) / 180.0)
    np.testing.assert_allclose(d.value, physical[k], atol=1.0e-14)
    bad = decode(signal(physical))
    assert len(bad.t) < 0.002 * count
    bad2 = decode(signal(physical * 3.6))
    assert len(bad2.t) < 0.002 * count
    # Lookup of the unprocessed samples cannot undo the mixing of magnitudes.
    q, e = lookup(raw)
    naive = int(
        np.sum(
            (e < 5.0e-8) & (abs(np.rint(100 * abs(raw)) / 100.0 - abs(raw)) < 1.0e-8)
        )
    )
    assert naive < 0.002 * count
    changed = raw.copy()
    changed[500:1500] = np.nan
    assert np.isnan(onto(decode(changed), len(raw))[500:1500]).all()
    for empty in [np.zeros(45), np.ones(72), np.full(70, np.nan), np.array([])]:
        assert not len(decode(empty).t)
    return dict(
        n=count,
        found=len(d.t),
        false_codes=0,
        correct_input=len(bad.t),
        ordinary_course_same_magnitude=len(bad2.t),
        direct=naive,
        gap_radians=float(SEPARATION),
    )


if __name__ == "__main__":
    print(suite())
