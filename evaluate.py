"""Make signed wave estimates before opening vertical reference fields."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

import data as D
from heave import load_models, network
from positions import CLOCK, MIDDLE, PRIMARY, N, compare, read_heights, read_xy, skill

ROOT = Path(__file__).resolve().parent
DIR = ROOT / "height"
CACHE = D.CACHE / "height"
LOCK = DIR / "lock.json"
OUT = DIR / "metrics.json"
MODEL = DIR / "models.npz"
INPUTS = [
    "positions.py",
    "heave.py",
    "training.py",
    "data.py",
    "evaluate.py",
    "ALLOCATION.md",
    "plan.lock.json",
    "inputs.json",
    "height/models.npz",
    "height/fit.json",
    "height/design.md",
    "requirements.txt",
]
BASE = ("zero", "airy", "grid", "linear")
ALL = (*BASE, "network")


def dictionary(path):
    return json.loads(path.read_bytes())


def create(path, doc):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def stamp():
    return datetime.now(UTC).isoformat(timespec="seconds")


def check_lock():
    manifest = dictionary(LOCK)
    assert manifest["files"] == {n: D.sha(ROOT / n) for n in INPUTS}
    assert manifest["primary"] == list(PRIMARY)
    assert manifest["development"] == list(D.TRAIN)
    assert manifest["test"] == list(D.TEST)


def freeze():
    assert not any(D.filename(m).exists() for m in D.TEST)
    create(
        LOCK,
        dict(
            files={n: D.sha(ROOT / n) for n in INPUTS},
            development=list(D.TRAIN),
            test=list(D.TEST),
            primary=list(PRIMARY),
            utc=stamp(),
        ),
    )
    check_lock()
    print("Freeze", D.sha(LOCK))


def estimates(models, xy):
    def predict(a):
        if not len(a):
            return {n: np.empty((0, N)) for n in ALL}
        return dict(**compare(a, models["base"]), network=network(models, a))

    pred = predict(xy)
    out = {}
    for k, p in pred.items():
        out[k] = p
        out[k + "_late"] = np.roll(p, 44, axis=1)
        out[k + "_other"] = np.roll(p, len(p) // 2, axis=0)
    for k, p in predict(xy[:, :, ::-1]).items():
        out[k + "_backward"] = p[:, ::-1]
    smooth = gaussian_filter1d(xy, 32.0, axis=-1, mode="nearest")
    for k, p in predict(smooth).items():
        out[k + "_slow"] = p
    return out


def paths(m):
    return CACHE / f"forecast{m}.npz", CACHE / f"forecast{m}.json"


def forecast():
    check_lock()
    models = load_models(MODEL)
    CACHE.mkdir(parents=True, exist_ok=True)
    for m in D.TEST:
        target, note = paths(m)
        if not note.exists():
            source = D.get(m)
            tr = read_xy(source, m)
            p = estimates(models, tr.xy)
            assert all(
                a.shape == (len(tr.xy), N) and np.isfinite(a).all() for a in p.values()
            )
            tmp = target.with_suffix(".partial")
            with tmp.open("wb") as f:
                np.savez(f, row=tr.row, start=tr.start, **p)
            tmp.replace(target)
            create(
                note,
                dict(
                    mission=m,
                    source=D.sha(source),
                    sha256=D.sha(target),
                    windows=len(tr.row),
                    utc=stamp(),
                    lock=D.sha(LOCK),
                ),
            )
        print(m, dictionary(note)["windows"], D.sha(target), flush=True)
    log = inspect()
    print("Prediction set", digest(log))
    logpath = CACHE / "predictions.json"
    if logpath.exists():
        assert dictionary(logpath) == log
    else:
        create(logpath, log)


def digest(log):
    return hashlib.sha256(json.dumps(log, sort_keys=True).encode()).hexdigest()


def inspect():
    check_lock()
    notes = []
    for m in D.TEST:
        target, note = paths(m)
        item = dictionary(note)
        assert item["mission"] == m and item["source"] == D.sha(D.get(m))
        assert item["sha256"] == D.sha(target) and item["lock"] == D.sha(LOCK)
        notes.append(item)
    return notes


def evaluate_one(m, item):
    path = D.get(m)
    tr = read_xy(path, m)
    with np.load(paths(m)[0], allow_pickle=False) as f:
        assert np.array_equal(f["row"], tr.row) and np.array_equal(f["start"], tr.start)
        assert len(tr.row) == item["windows"]
        p = {k: f[k] for k in f.files if k not in ("row", "start")}
    y, use = read_heights(path, tr)
    ans = dict(
        mission=m,
        day=CLOCK[m],
        available=len(use),
        valid=int(use.sum()),
        traces=int(len(np.unique(tr.row[use]))),
    )
    if use.sum() == 0:
        return ans
    y = y[use]
    if np.sum(y[:, MIDDLE] ** 2) == 0:
        return ans
    ans["skill"] = {k: round(skill(a[use], y), 6) for k, a in p.items()}
    ans["rms"] = {
        k: round(float(np.sqrt(np.mean((a[use, MIDDLE] - y[:, MIDDLE]) ** 2))), 6)
        for k, a in p.items()
        if k in ALL
    }
    return ans


def summarize(rows, group):
    r = [a["skill"] for a in rows if a["mission"] in group and "skill" in a]
    if not r:
        return dict(eligible=0, usable=False, ml=False)
    mean = {k: round(float(np.mean([s[k] for s in r])), 6) for k in r[0]}
    best = max(BASE, key=mean.get)
    top = max(ALL[1:], key=mean.get)
    wins = sum(s["network"] > s[best] for s in r)
    gain = round(mean["network"] - mean[best], 6)
    count = sum(s[top] > 0 for s in r)
    delay = round(float(np.median([s[top] - s[top + "_late"] for s in r])), 6)
    passed = (
        len(r) >= 7 and mean[top] >= 0.35 and count >= 0.70 * len(r) and delay >= 0.2
    )
    return dict(
        mean=mean,
        benchmark=best,
        top=top,
        wins=wins,
        network_gain=gain,
        positive=count,
        matched_advantage=delay,
        eligible=len(r),
        usable=passed,
        ml=bool(passed and gain >= 0.05 and wins >= 0.70 * len(r)),
    )


def same(a, b):
    if isinstance(a, dict):
        assert a.keys() == b.keys()
        for k in a:
            same(a[k], b[k])
    elif isinstance(a, list):
        assert len(a) == len(b)
        for k, l in zip(a, b):
            same(k, l)
    elif isinstance(a, float):
        np.testing.assert_allclose(a, b, rtol=0, atol=3.0e-5)
    else:
        assert a == b


def evaluate(record):
    receipt = inspect()
    assert dictionary(CACHE / "predictions.json") == receipt
    rows = [evaluate_one(m, r) for m, r in zip(D.TEST, receipt)]
    metrics = dict(
        primary=summarize(rows, PRIMARY),
        all_dates=summarize(rows, D.TEST),
        missions=rows,
    )
    for a in rows:
        print(a["mission"], a["valid"], *(a.get("skill", {}).get(k) for k in ALL))
    print(json.dumps(metrics["primary"], allow_nan=False))
    if record:
        create(OUT, metrics)
        create(
            DIR / "receipt.json",
            dict(
                utc=stamp(),
                before_outcomes=digest(receipt),
                items=receipt,
                scores=D.sha(OUT),
            ),
        )
    else:
        original = dictionary(DIR / "receipt.json")
        assert (
            digest(original["items"]) == original["before_outcomes"]
            and D.sha(OUT) == original["scores"]
        )
        same(metrics, dictionary(OUT))
        print("Verified development-split wave reconstruction.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("use ordinary Python")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("op", choices=["freeze", "forecast", "record", "check"])
    op = p.parse_args().op
    if op == "freeze":
        freeze()
    if op in ("forecast", "check"):
        forecast()
    if op in ("record", "check"):
        evaluate(op == "record")
