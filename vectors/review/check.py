"""Independent DUNEX check using NumPy and h5py. No trajectory exports."""

import os

for key in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]:
    os.environ[key] = "1"
from pathlib import Path
import argparse
import time
import json
from collections import Counter
import h5py
import numpy as np

MISSIONS = [1, 2, 3, 4, 5, 8, 9, 10, 11, 12, 13, 14, 15, 16]


def recover(t, v, count):
    # A crossing edge's slope is a convex combination of its neighbors.
    # The imaginary part of the complex quotient is a dimensionless lack of fit.
    dt = np.diff(t)
    slope = np.diff(v) / dt
    before, during, after = slope[:-2], slope[1:-1], slope[2:]
    jump = before - after
    with np.errstate(invalid="ignore", divide="ignore"):
        q = (during - after) / jump
    cross = (
        (abs(jump) > 0.001)
        & (abs(q.imag) < 1e-9)
        & (q.real > 1e-7)
        & (q.real < 1 - 1e-7)
    )
    j = np.flatnonzero(cross)
    frac = q.real[j] * dt[j + 1]
    z = v[j + 1] + before[j] * frac
    knots = t[j + 1] + frac
    mag = np.abs(z)
    speed = np.rint(mag * 100) / 100
    speed_hit = abs(speed - mag) < 1e-8
    zero = mag < 1e-10
    # Round independently within each possible 2pi wrap. Includes 360.00.
    angle = np.mod(np.angle(z), 2 * np.pi)
    # k=-1 handles a tiny negative roundoff around course zero.
    candidates = angle[:, None] + (2 * np.pi * np.arange(-1, 58))[None, :]
    courses = np.rint(100 * candidates) / 100
    good = (courses >= 0) & (courses <= 360) & (abs(candidates - courses) < 1e-8)
    hits = good.sum(axis=1)
    unique = (hits == 1) & ~zero
    use = zero | (unique & speed_hit)
    bearing = courses[np.arange(len(hits)), np.argmax(good, axis=1)]
    count.update(
        rows=1,
        samples=len(t),
        finite_velocity=int(np.isfinite(v).sum()),
        crossings=len(j),
        speed_hits=int(speed_hit.sum()),
        zero=int(zero.sum()),
        speed_misses_gt_5=int(((~speed_hit) & (mag > 5)).sum()),
        speed_36_hits=int((abs(3.6 * mag - np.rint(360 * mag) / 100) < 1e-8).sum()),
        unique_nonzero=int(unique.sum()),
        ambiguous_nonzero=int(((hits > 1) & ~zero).sum()),
        joint_nonzero=int((unique & speed_hit).sum()),
        usable=int(use.sum()),
    )
    knots = knots[use]
    gaps = np.diff(knots)
    assert np.all(gaps > 0)
    count.update(
        gaps=len(gaps),
        quarter=int((abs(gaps - 0.25) < 0.01).sum()),
        one_sixth=int((abs(gaps - 1 / 6) < 0.01).sum()),
        one_third=int((abs(gaps - 1 / 3) < 0.01).sum()),
        close_pairs=int((gaps < 0.1).sum()),
        narrow_gaps=int((gaps <= 0.32).sum()),
        wide_gaps=int((gaps <= 0.60).sum()),
    )
    count["short_seconds"] += float(np.sum(gaps[gaps <= 0.60]))
    unit = np.exp(1j * np.deg2rad(bearing[use]))
    return knots, speed[use] * 1j * np.conj(unit) / 3.6, speed[use] * unit / 3.6


def primitive(q, t, w):
    # Exact antiderivative of piecewise-linear w, queried only in support.
    i = np.clip(np.searchsorted(t, q, side="right") - 1, 0, len(t) - 2)
    dt = np.diff(t)
    base = np.r_[0, np.cumsum((w[1:] + w[:-1]) * dt / 2)]
    width = q - t[i]
    return base[i] + width * (w[i] + 0.5 * width * (w[i + 1] - w[i]) / dt[i])


def position(lat, lon, i, j):
    # East and north meters, WGS84 radii at the segment's mean latitude.
    mid = np.deg2rad((lat[i] + lat[j]) * 0.5)
    e2 = 6.6943799901413165e-3
    k = 1 - e2 * np.sin(mid) ** 2
    east = 6378137 * np.cos(mid) * np.deg2rad(lon[j] - lon[i]) / np.sqrt(k)
    north = 6378137 * (1 - e2) * np.deg2rad(lat[j] - lat[i]) / k**1.5
    return east + 1j * north


def compare(t, v, knots, decoded, math_angle, lat, lon, count):
    i = np.arange(0, len(t) - 96, 96)
    count["windows_total"] += len(i)
    ix = i[:, None] + np.arange(97)
    observed = position(lat, lon, i, i + 96)
    keep = np.isfinite(observed) & np.all(np.isfinite(v[ix]), axis=1)
    count["windows_finite"] += int(keep.sum())
    if len(knots) < 2:
        return []
    keep &= (t[i] >= knots[0]) & (t[i + 96] <= knots[-1])
    i = i[keep]
    observed = observed[keep]
    ix = ix[keep]
    if not len(i):
        return []
    start, end = t[i], t[i + 96]
    # Accept only edges that actually overlap the window.
    l = np.searchsorted(knots, start, side="right") - 1
    r = np.searchsorted(knots, end, side="left")
    gaps = np.diff(knots)
    worst = np.array([np.max(gaps[u:z]) for u, z in zip(l, r)])
    raw = np.sum(0.5 * (v[ix[:, 1:]] + v[ix[:, :-1]]) * np.diff(t[ix], axis=1), axis=1)

    def integral(w):
        return primitive(end, knots, w) - primitive(start, knots, w)

    dist = integral(decoded)
    alternative = integral(math_angle)
    # Arrays are used only for aggregate reductions within this process.
    return np.column_stack([worst, end - start, observed, raw, dist, alternative])


def summarize(samples, maxgap):
    arr = samples[samples[:, 0].real <= maxgap]
    if not len(arr):
        return dict(n=0)
    dt = arr[:, 1].real
    ref, v, d, m = [z / dt for z in arr[:, 2:].T]

    def power(x):
        return float(np.mean(abs(x) ** 2))

    ans = dict(
        n=len(d),
        reference_rms=float(np.sqrt(power(ref))),
        zero_better_than_decoded=int((abs(ref) < abs(d - ref)).sum()),
        median_speed_ratio=float(
            np.median(abs(ref[abs(d) > 0.05]) / abs(d[abs(d) > 0.05]))
        ),
        decoded_better_than_raw=int((abs(d - ref) < abs(v - ref)).sum()),
        decoded_better_than_divide=int((abs(d - ref) < abs(v / 3.6 - ref)).sum()),
    )
    for label, y in [
        ("stored", v),
        ("divide_only", v / 3.6),
        ("math_angle", m),
        ("bearing_only", d * 3.6),
        ("decoded", d),
        ("zero_baseline", 0 * d),
    ]:
        err = abs(ref - y)
        s = float(np.mean((ref * np.conj(y)).real))
        ratio = s / power(y) if power(y) > 0 else None
        ans[label] = dict(
            rmse=float(np.sqrt(np.mean(err**2))),
            median=float(np.median(err)),
            p90=float(np.quantile(err, 0.90)),
            mean_distance_error_m=float(np.mean(err * dt)),
            best_multiplier=ratio,
            vector_cosine=s / np.sqrt(power(y) * power(ref))
            if ratio is not None
            else None,
        )
    return ans


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--out", type=Path, default=Path("summary.json"))
    args = parser.parse_args()
    start = time.process_time()
    totals = Counter()
    all_windows = []
    report = {}
    for m in MISSIONS:
        count = Counter()
        windows = []
        with h5py.File(args.folder / f"mission_{m}.nc", "r") as f:
            assert f["gps_freq"][0] == 4
            t = f["time"][:]
            t = t - t[0]
            assert np.max(abs(np.diff(t) - 1 / 12)) < 1e-5
            for row in range(len(f["velocity_ew"])):
                v = f["velocity_ew"][row] + 1j * f["velocity_ns"][row]
                # Director amendment after review. Remove finite NetCDF fill markers.
                v[abs(v) >= 100] = np.nan
                lat = f["latitude"][row]
                lon = f["longitude"][row]
                lat[abs(lat) > 90] = np.nan
                lon[abs(lon) > 180] = np.nan
                knots, d, a = recover(t, v, count)
                w = compare(t, v, knots, d, a, lat, lon, count)
                if len(w):
                    windows.append(w)
        mat = np.vstack(windows)
        totals.update(count)
        all_windows.append(mat)
        s = summarize(mat, 0.60)
        report[str(m)] = dict(counts=dict(count), main=s, tight=summarize(mat, 0.32))
        print(
            m,
            count["rows"],
            count["crossings"],
            count["usable"],
            s["n"],
            *[
                round(s[label]["rmse"], 4)
                for label in ["stored", "divide_only", "decoded"]
            ],
        )
    mat = np.vstack(all_windows)
    report["all"] = dict(
        counts=dict(totals), main=summarize(mat, 0.60), tight=summarize(mat, 0.32)
    )
    if args.out.exists():

        def verify(a, b):
            if type(b) is dict:
                assert a.keys() == b.keys()
                for key in b:
                    verify(a[key], b[key])
            elif type(b) is float:
                np.testing.assert_allclose(a, b, rtol=1.0e-9, atol=1.0e-10)
            else:
                assert a == b

        verify(
            json.loads(args.out.read_bytes()),
            json.loads(json.dumps(report, allow_nan=False)),
        )
        print("Matched the corrected review.")
    else:
        with args.out.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print("counts", dict(totals))
    for which in ["main", "tight"]:
        item = report["all"][which]
        print(
            which,
            item["n"],
            item["decoded_better_than_raw"],
            item["decoded_better_than_divide"],
        )
        for name, val in item.items():
            if isinstance(val, dict):
                print(
                    name, *[(k, round(v, 5)) for k, v in val.items() if v is not None]
                )
    print("analysis CPU s", round(time.process_time() - start, 3))


if __name__ == "__main__":
    main()
