"""Direct tests of the heading and speed convention on disjoint intervals."""

import datetime
import hashlib
from collections import Counter

import h5py
import numpy as np
from clocked import admissible, clean, edges, integral, restore
from decode import decode


def geo(lon, lat):
    # Local east, north tangent coordinates with WGS84 radii at the fixed origin.
    mid = np.deg2rad(36.178039)
    e2 = 6.6943799901413165e-3
    k = 1 - e2 * np.sin(mid) ** 2
    east = 6378137.0 * np.cos(mid) / np.sqrt(k)
    north = 6378137.0 * (1 - e2) / k**1.5
    x = east * np.deg2rad(lon + 75.749672)
    y = north * np.deg2rad(lat - 36.178039)
    return np.where((abs(x) < 10000.0) & (abs(y) < 10000.0), x + 1j * y, np.nan)


def disjoint(t, positions, z, seconds):
    gap = 12 * seconds
    l = np.arange(0, len(t) - gap, gap)
    r = l + gap
    valid = np.isfinite(z) & np.isfinite(positions)
    count = np.r_[0, np.cumsum(~valid)]
    keep = count[l] == count[r + 1]
    return l[keep], r[keep]


def intervals(t, z, d, p, seconds, quality, trace):
    l, r = disjoint(t, p, z, seconds)
    ok = admissible(d, t[l], t[r], quality)
    i, j = l[ok], r[ok]
    a, b = t[i], t[j]
    original = integral(t, np.nan_to_num(z), b) - integral(t, np.nan_to_num(z), a)
    value = integral(d.t, d.value, b) - integral(d.t, d.value, a)
    ref = p[j] - p[i]
    # Shuffle chronology within each instrument, never across missions.
    null = np.roll(value, len(value) // 2)
    all_ref = p[r] - p[l]
    all_pub = integral(t, np.nan_to_num(z), t[r]) - integral(t, np.nan_to_num(z), t[l])
    all_v = np.zeros_like(all_ref)
    all_v[ok] = value
    full = dict(
        energy=float(np.sum(abs(all_ref) ** 2)),
        published=float(np.sum(abs(all_pub - all_ref) ** 2)),
        fallback=float(np.sum(abs(all_v - all_ref) ** 2)),
        unscored_energy=float(np.sum(abs(all_ref[~ok]) ** 2)),
    )
    return (
        len(l),
        full,
        np.column_stack([ref, original, value, null, np.full(len(a), trace)]),
    )


def design(z):
    return np.column_stack([z.real, z.imag, np.ones(len(z))])


def oracle(z, ref):
    H = design(z)
    return H @ np.linalg.lstsq(H, ref, rcond=None)[0]


def score(u):
    ref, z, v, null, tr = u.T
    energy = np.sum(abs(ref) ** 2)
    if not len(ref) or energy == 0:
        return dict(n=0)

    # Subtract each instrument's mean on these windows, then compare transient errors.
    def center(w):
        s = w.copy()
        for item in np.unique(tr):
            i = tr == item
            s[i] -= np.mean(s[i])
        return s

    def status(p):
        error = abs(p - ref)
        denom = np.vdot(p, p).real
        cross = np.vdot(p, ref)
        return dict(
            mse=float(np.mean(error**2)),
            skill=float(1 - np.sum(error**2) / energy),
            median=float(np.median(error)),
            p90=float(np.quantile(error, 0.90)),
            east_rmse=float(np.sqrt(np.mean((p.real - ref.real) ** 2))),
            north_rmse=float(np.sqrt(np.mean((p.imag - ref.imag) ** 2))),
            dot_cosine=float(cross.real / np.sqrt(energy * denom)) if denom else None,
        )

    all_methods = dict(
        published=z,
        units=z / 3.6,
        swapped=1j * np.conj(z) / 3.6,
        affine=oracle(z, ref),
        still=v * 0,
        course=v * 3.6,
        knots_unit=v * 1.852,
        miles_unit=v * 1.609344,
        math_angle=1j * np.conj(v),
        reflected=np.conj(v),
        rotate=1j * v,
        displaced=null,
        recovered=v,
    )
    denom = np.vdot(v, v).real
    factor = np.vdot(v, ref) / denom if denom else 0j
    transient = center(ref)
    scale = np.vdot(transient, transient).real
    return dict(
        n=len(ref),
        model={k: status(p) for k, p in all_methods.items()},
        fitted_gain=float(factor.real),
        fitted_rotation_deg=float(np.angle(factor, deg=True)),
        fitted_scale=float(abs(factor)),
        transient_energy=float(scale / len(ref)),
        transient_skill=float(1 - np.sum(abs(center(v) - transient) ** 2) / scale)
        if scale > 0.0
        else None,
        beat_original=int(np.sum(abs(v - ref) < abs(z - ref))),
        beat_zero=int(np.sum(abs(v - ref) < abs(ref))),
    )


TESTS = {
    "eight": (8, "faithful"),
    "dense": (8, "dense"),
    "loose": (8, "loose"),
    "two": (2, "faithful"),
    "long": (32, "faithful"),
}


def fingerprint(signals):
    # No geographic measurements participate in this commitment.
    h = hashlib.sha256()
    for s in signals:
        h.update(np.asarray([len(s.t)], "<u8").tobytes())
        for arr, dt in [
            (np.round(s.t * 1.0e6), "<i8"),
            (s.angle, "<i4"),
            (s.speed, "<i4"),
            (edges(s), "<u1"),
        ]:
            h.update(np.asarray(arr, dtype=dt).tobytes())
    return h.hexdigest()


def from_velocity(src):
    t = src["time"][:]
    day = datetime.datetime.fromtimestamp(float(t[0]), datetime.UTC).date().isoformat()
    t = t - t[0]
    assert np.max(abs(np.diff(t) - 1.0 / 12)) < 2.0e-6
    assert src["gps_freq"][0] == 4
    raw = [
        clean(u + 1j * v)
        for u, v in zip(src["velocity_ew"], src["velocity_ns"], strict=True)
    ]
    decoded = [restore(t, z) for z in raw]
    return day, t, raw, decoded


def analyze(path, m, want_positions=False, expected=None):
    counts = Counter()
    windows = {k: [] for k in TESTS}
    base = Counter()
    full = {k: Counter() for k in TESTS}
    maxres = 0.0
    with h5py.File(path) as src:
        day, t, Z, signals = from_velocity(src)
        for z, d in zip(Z, signals):
            counts.update(d.stats)
            maxres = max(maxres, float(np.max(d.residual, initial=0.0)))
            counts["faithful_edges"] += int(edges(d).sum())
            counts["bridges"] += int(edges(d, "loose").sum())
            counts["dense_edges"] += int(edges(d, "dense").sum())
            pilot = decode(z)
            counts["pilot"] += len(pilot.t)
            if len(d.t) and len(pilot.t):
                j = np.interp(pilot.t, np.arange(len(t)), t)
                i = np.clip(np.searchsorted(d.t, j), 0, len(d.t) - 1)
                i -= abs(d.t[i - 1] - j) < abs(d.t[i] - j)
                same = abs(d.t[i] - j) < 5.0e-5
                counts["common"] += int(same.sum())
                counts["disagree"] += int(
                    np.sum(same & ((pilot.a != d.angle[i]) | (pilot.s != d.speed[i])))
                )
        doc = dict(
            mission=m,
            day=day,
            traces=len(Z),
            counts=dict(counts),
            fraction=float(3 * counts["joint"] / max(1, counts["available"])),
            max_residual=maxres,
            forecast=fingerprint(signals),
        )
        if want_positions:
            if expected is not None and doc["forecast"] != expected:
                raise RuntimeError("does not reproduce forecast")
            for j, (z, d) in enumerate(zip(Z, signals)):
                p = geo(src["longitude"][j], src["latitude"][j])
                for name, (secs, mode) in TESTS.items():
                    n, info, u = intervals(t, z, d, p, secs, mode, j)
                    full[name].update(info)
                    base[name] += n
                    windows[name].append(u)
    if want_positions:
        doc["tests"] = {
            k: dict(
                fallback=dict(full[k]), eligible=base[k], **score(np.concatenate(w))
            )
            for k, w in windows.items()
        }
    return doc


def summarize(rows, variant):
    ok = [r for r in rows if r["tests"][variant]["n"] >= 10]
    a = [r["tests"][variant] for r in ok]
    eligible = sum(r["tests"][variant]["eligible"] for r in rows)
    n = sum(r["tests"][variant]["n"] for r in rows)
    basic = dict(
        missions=len(a), eligible=eligible, scored=n, coverage=n / max(1, eligible)
    )
    if not a:
        return basic
    methods = list(a[0]["model"])
    means = {k: float(np.mean([r["model"][k]["mse"] for r in a])) for k in methods}
    gain = {
        k: 1.0 - means["recovered"] / means[k] if means[k] else None for k in methods
    }
    wins = {
        k: sum(r["model"]["recovered"]["mse"] < r["model"][k]["mse"] for r in a)
        for k in methods
    }
    score_mean = {
        k: float(np.mean([r["model"][k]["skill"] for r in a])) for k in methods
    }
    days = {}
    for day in sorted({r["day"] for r in ok}):
        matched = [r["tests"][variant] for r in ok if r["day"] == day]
        mse = {
            k: float(np.mean([r["model"][k]["mse"] for r in matched])) for k in methods
        }
        days[day] = dict(
            n=len(matched),
            mse=mse,
            positive=mse["recovered"] < min(mse["affine"], mse["published"]),
        )
    pos = sum(d["positive"] for d in days.values())
    transient = [r["transient_skill"] for r in a if r["transient_skill"] is not None]
    return dict(
        **basic,
        mse=means,
        skill=score_mean,
        relative_gain=gain,
        wins=wins,
        by_day=days,
        day_wins=pos,
        median_gain=float(np.median([r["fitted_gain"] for r in a])),
        median_rotation_deg=float(np.median([r["fitted_rotation_deg"] for r in a])),
        median_transient_skill=float(np.median(transient)) if transient else None,
    )
