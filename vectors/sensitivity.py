"""Descriptive stress tests. These do not change the locked decision."""

from pathlib import Path
import sys, json, argparse
import numpy as np
from scipy import signal
import h5py

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pilot import D, decode, onto, valid, locations


def cross():
    rows = []
    for m in D.TRAIN:
        vals = []
        with h5py.File(D.get(m)) as f:
            t = f["time"][:]
            for j in range(len(f["trajectory"])):
                z = valid(f["velocity_ew"][j] + 1j * f["velocity_ns"][j])
                d = decode(z)
                v = onto(d, len(t))
                a = valid(f["acceleration_ew"][j] + 1j * f["acceleration_ns"][j])
                x = locations(f["longitude"][j], f["latitude"][j])
                r = np.isfinite(a + v + x)
                spans = np.where(np.diff(np.r_[False, r, False]))[0].reshape(-1, 2)
                for lo, hi in spans:
                    if hi - lo < 24 * 12:
                        continue
                    k = slice(lo + 3, hi - 3)
                    ss = signal.butter(
                        2, [0.065, 0.24], fs=12, btype="bandpass", output="sos"
                    )

                    def conv(y):
                        return signal.sosfiltfilt(ss, y[k])[48:-48]

                    vals.append(
                        np.column_stack(
                            [
                                conv(a),
                                conv(np.gradient(v) * 12),
                                conv(np.gradient(np.gradient(x)) * 144),
                                conv(np.gradient(z) * 12),
                            ]
                        )
                    )
        if not vals:
            rows.append(dict(mission=m, n=0))
            continue
        mat = np.vstack(vals)
        A, V, X, Z = [k / np.linalg.norm(k) for k in mat.T]

        def cos(u, v):
            return round(float(abs(np.vdot(u, v))), 6)

        rows.append(
            dict(
                mission=m,
                n=len(mat),
                imu_decoded=cos(A, V),
                imu_position=cos(A, X),
                imu_original=cos(A, Z),
                position_decoded=cos(X, V),
            )
        )
    return {
        k: round(float(np.median([r[k] for r in rows if r["n"]])), 6)
        for k in rows[0]
        if k.startswith(("imu_", "position_"))
    }, rows


def days():
    rows = json.loads((HERE / "confirmation.json").read_bytes())["missions"]

    def stats(r, weighted=False):
        vals = [q["tests"]["eight"] for q in r]
        weights = [s["n"] if weighted else 1 for s in vals]
        means = {
            k: float(np.average([v["model"][k]["mse"] for v in vals], weights=weights))
            for k in ("published", "affine", "recovered")
        }
        return {
            k: round(1.0 - means["recovered"] / means[k], 6)
            for k in ("published", "affine")
        }

    return dict(
        pooled=stats(rows, True),
        without={
            day: stats([r for r in rows if r["day"] != day])
            for day in sorted({r["day"] for r in rows})
        },
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("use ordinary Python")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    med, rows = cross()
    doc = dict(horizontal=med, development=rows, confirmation=days())
    print(med, doc["confirmation"])
    out = HERE / "sensitivity.json"
    if args.record:
        with out.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, indent=2, allow_nan=False)
            f.write("\n")
    else:
        assert doc == json.loads(out.read_bytes())
