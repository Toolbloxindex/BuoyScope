"""Two-dimensional GPVTG consistency checks on the designated development set."""

from pathlib import Path
from collections import Counter
import argparse, datetime, json, sys, time
import h5py
import numpy as np
from decode import decode, onto
from synthetic import suite

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import data as D

WINDOWS = (2, 8)
TARGET = HERE / "development.json"


def valid(z, limit=100.0):
    return np.where(np.isfinite(z) & (abs(z) < limit), z, np.nan)


def locations(lon, lat):
    x = 6378100.0 * np.cos(np.radians(36.178039)) * np.radians(lon + 75.749672)
    y = 6378100.0 * np.radians(lat - 36.178039)
    return valid(x + 1j * y, 1.0e4)


def at_starts(mask, k, step=12):
    i = np.arange(0, max(0, len(mask) - k), step, dtype=int)
    a = np.r_[0, np.cumsum(~mask)]
    return i[a[i + k + 1] == a[i]]


def integrate(z, i, k):
    total = np.r_[0j, np.cumsum(np.nan_to_num(z[1:] + z[:-1], nan=0.0) / 24.0)]
    return total[i + k] - total[i]


def pairs(x, z, y, secs):
    k = int(secs * 12)
    full = np.isfinite(x) & np.isfinite(z)
    base = at_starts(full, k)
    i = at_starts(full & np.isfinite(y), k)
    dx = x[i + k] - x[i]
    orig, estimate = [integrate(v, i, k) for v in (z, y)]
    return len(base), np.column_stack(
        [dx, orig, estimate, np.roll(estimate, len(estimate) // 2)]
    )


def measure(path):
    stat = Counter()
    allpairs = {s: [] for s in WINDOWS}
    with h5py.File(path) as f:
        t = f["time"][:]
        assert np.allclose(np.diff(t), 1 / 12, rtol=0, atol=2.0e-6)
        start = (
            datetime.datetime.fromtimestamp(float(t[0]), datetime.UTC)
            .date()
            .isoformat()
        )
        n = f["velocity_ew"].shape[0]
        for j in range(n):
            z = valid(f["velocity_ew"][j] + 1j * f["velocity_ns"][j])
            d = decode(z)
            v = onto(d, len(t))
            stat.update(d.stats)
            stat["covered"] += int(np.sum(np.isfinite(v)))
            x = locations(f["longitude"][j], f["latitude"][j])
            stat["positions"] += int(np.sum(np.isfinite(x)))
            stat["total"] += len(t)
            for s in WINDOWS:
                count, b = pairs(x, z, v, s)
                stat["eligible_" + str(s)] += count
                allpairs[s].append(b)
    return start, n, dict(stat), {k: np.concatenate(v) for k, v in allpairs.items()}


def matrix(y):
    return np.column_stack((y.real, y.imag, np.ones(len(y))))


def fit(w):
    return np.linalg.lstsq(matrix(w[:, 1]), w[:, 0], rcond=None)[0]


def assess(u, v):
    err = u - v
    den = np.mean(abs(v) ** 2)
    mse = np.mean(abs(err) ** 2)
    dot = np.vdot(v, u).real
    norm = np.linalg.norm(u) * np.linalg.norm(v)
    return dict(
        mse=float(mse),
        skill=float(1 - mse / den),
        east=float(np.sqrt(np.mean(err.real**2))),
        north=float(np.sqrt(np.mean(err.imag**2))),
        cos=float(dot / norm) if norm else None,
    )


def methods(w, co):
    target, z, d, p = w.T
    results = dict(
        published=z,
        units=z / 3.6,
        swapped=1j * np.conj(z) / 3.6,
        rotated=1j * z / 3.6,
        linear=matrix(z) @ co,
        oracle=matrix(z) @ fit(w),
        zero=z * 0,
        decoded=d,
        course=d * 3.6,
        mirror=1j * np.conj(d),
        permuted=p,
    )
    return dict(count=len(z), **{k: assess(v, target) for k, v in results.items()})


def stats(rows):
    totals = Counter()
    for r in rows:
        totals.update(r["recovery"])
    ratio = totals["knots"] * 3 / max(totals["valid"], totals["positions"])
    excess = totals["unusual"] / max(1, totals["rotated"], totals["ordinary"])
    summary = dict(recovery=dict(totals), fraction=ratio, enrichment=excess)
    for s in WINDOWS:
        measures = [r["windows"][str(s)] for r in rows]
        dims = [k for k in measures[0] if k != "count"]
        n = sum(m["count"] for m in measures)
        mean = {k: float(np.mean([m[k]["mse"] for m in measures])) for k in dims}
        summary[str(s)] = dict(
            scored=n,
            coverage=n / totals["eligible_" + str(s)],
            mse=mean,
            skill={k: float(np.mean([m[k]["skill"] for m in measures])) for k in dims},
            gain={k: 1 - mean["decoded"] / mean[k] for k in dims},
            wins={
                k: sum(m["decoded"]["mse"] < m[k]["mse"] for m in measures)
                for k in dims
            },
        )
    r = summary["8"]
    summary["passed"] = bool(
        ratio >= 0.50
        and excess >= 100
        and r["gain"]["published"] >= 0.5
        and r["gain"]["linear"] >= 0.25
        and min(r["wins"]["linear"], r["wins"]["published"]) >= 10
    )
    return summary


def run():
    sy = suite()
    raw = {}
    for m in D.TRAIN:
        raw[m] = measure(D.get(m))
    co = {
        s: fit(np.concatenate([w[s] for _, _, _, w in raw.values()])) for s in WINDOWS
    }
    rows = []
    for m, (date, n, q, w) in raw.items():
        by = {str(s): methods(w[s], co[s]) for s in WINDOWS}
        rows.append(dict(mission=m, day=date, traces=n, recovery=q, windows=by))
        print(
            m,
            date,
            q["knots"],
            round(q["knots"] * 3 / q["valid"], 3),
            *(
                round(by["8"][k]["skill"], 4)
                for k in ("published", "linear", "oracle", "decoded", "permuted")
            ),
        )
    return dict(synthetic=sy, summary=stats(rows), missions=rows)


def simple(obj):
    if isinstance(obj, dict):
        return {k: simple(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return list(map(simple, obj))
    if isinstance(obj, float):
        return round(obj, 9)
    return obj


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--record", action="store_true")
    cli = p.parse_args()
    clock = time.process_time()
    obj = simple(run())
    print(json.dumps(obj["summary"], allow_nan=False))
    result = json.dumps(obj, sort_keys=True, allow_nan=False, indent=2) + "\n"
    if cli.record:
        with TARGET.open("x", encoding="utf-8", newline="\n") as f:
            f.write(result)
    else:
        assert json.loads(TARGET.read_bytes()) == obj
        print("Verified the development measurements.")
    print("CPU seconds", round(time.process_time() - clock, 3))
