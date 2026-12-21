"""Confirm the two-component reconstruction on the prespecified 18 missions."""

import argparse
import json
import shutil
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from assess import TESTS, analyze, summarize
from test_clocked import checks

import data as D

LOCK = HERE / "confirmation.lock.json"
RECORD = HERE / "confirmation.json"
FORECAST = HERE / "forecasts.json"
LOCAL = D.CACHE / "vectors.json"
ACQUISITION = D.CACHE / "vector_bytes.log"
FILES = [
    "data.py",
    "ALLOCATION.md",
    "inputs.json",
    "requirements.txt",
    "vectors/decode.py",
    "vectors/clocked.py",
    "vectors/test_clocked.py",
    "vectors/assess.py",
    "vectors/confirm.py",
    "vectors/design.md",
]
DAYS = {
    28: 12,
    **dict.fromkeys(range(29, 33), 13),
    **dict.fromkeys(range(33, 39), 14),
    39: 15,
    40: 15,
    41: 17,
    42: 17,
    43: 17,
    44: 18,
    45: 18,
}
IDS = tuple(m for m in D.MISSIONS if 28 <= m <= 45)
assert tuple(DAYS) == IDS and len(IDS) == 18
assert sum(D.MISSIONS[m]["bytes"] for m in IDS) == 472985572


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def read(p):
    return json.loads(p.read_bytes())


def write(p, d):
    with p.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2, allow_nan=False, sort_keys=True)
        f.write("\n")


def filename(m):
    if m not in IDS:
        raise ValueError("outside challenge")
    spec = D.MISSIONS[m]
    assert spec["name"] == f"mission_{m}.nc"
    return D.CACHE / spec["name"]


def manifest():
    return dict(missions=list(IDS), files={k: D.sha(ROOT / k) for k in FILES})


def verify():
    assert read(LOCK)["manifest"] == manifest()
    if not __debug__:
        raise SystemExit("use ordinary Python")


def fetch():
    verify()
    D.CACHE.mkdir(exist_ok=True)
    debit = (
        sum(int(s.split()[1]) for s in ACQUISITION.read_text().splitlines())
        if ACQUISITION.is_file()
        else 0
    )
    with requests.Session() as session:
        for m in IDS:
            p = filename(m)
            if not p.exists():
                spec = D.MISSIONS[m]
                b = spec["bytes"]
                if (ROOT / "PAUSE").exists() or shutil.disk_usage(
                    ROOT
                ).free < 5_800_000_000:
                    raise RuntimeError("pause")
                if debit + b > 800_000_000:
                    raise RuntimeError("study transfer limit")
                with ACQUISITION.open("a", encoding="ascii") as f:
                    f.write(f"{m} {b} {now()}\n")
                debit += b
                tmp = p.with_suffix(".partial")
                with session.get(
                    D.BASE + p.name + "?download=1", stream=True, timeout=(15, 100)
                ) as r:
                    if r.status_code != 200:
                        raise OSError(f"HTTP {r.status_code}")
                    with tmp.open("wb") as w:
                        for c in r.iter_content(262144):
                            if w.tell() + len(c) > b:
                                raise ValueError("length differs")
                            w.write(c)
                D.validate(m, tmp)
                tmp.replace(p)
                time.sleep(1.0)
            D.validate(m, p)
            print(p.name, p.stat().st_size, D.sha(p), flush=True)


def predictions():
    verify()
    notes = []
    for m in IDS:
        src = D.validate(m, filename(m))
        item = analyze(src, m)
        assert item["day"] == f"2021-10-{DAYS[m]:02d}"
        notes.append(dict(mission=m, source=D.sha(src), forecast=item["forecast"]))
    if LOCAL.exists():
        assert read(LOCAL)["items"] == notes and read(LOCAL)["lock"] == D.sha(LOCK)
    else:
        write(LOCAL, dict(utc=now(), items=notes, lock=D.sha(LOCK)))
    print("All forecasts committed", D.sha(LOCAL))
    return notes


def decision(rows):
    c = Counter()
    for r in rows:
        c.update(r["counts"])
    allscores = {k: summarize(rows, k) for k in TESTS}
    full = [r["tests"]["eight"] for r in rows if r["tests"]["eight"]["eligible"]]
    fall = (
        {
            k: float(np.mean([r["fallback"][k] / r["eligible"] for r in full]))
            for k in ("energy", "published", "fallback", "unscored_energy")
        }
        if full
        else {}
    )
    a = allscores["eight"]
    b = allscores["dense"]
    n = a["missions"]
    evidence = dict(
        totals=dict(c),
        summaries=allscores,
        mse_all_eligible=fall,
        reached=3 * c["joint"] / max(c["available"], 1),
        ratio=c["joint"] / max(1, c["ordinary"], c["rotated"]),
    )
    if n < 15 or len(a.get("by_day", {})) < 5:
        return dict(**evidence, status="INCONCLUSIVE")
    both = sum(
        r["tests"]["eight"]["model"]["recovered"]["mse"]
        < min(r["tests"]["eight"]["model"][k]["mse"] for k in ("published", "affine"))
        for r in rows
        if r["tests"]["eight"]["n"] >= 10
    )
    gates = dict(
        coverage=evidence["reached"] >= 0.70 and a["coverage"] >= 0.70,
        specificity=evidence["ratio"] >= 100,
        replication=c["common"] >= 100000 and c["disagree"] <= 0.0001 * c["common"],
        raw=a["relative_gain"]["published"] >= 0.50,
        affine=a["relative_gain"]["affine"] >= 0.20,
        other=all(
            s > a["mse"]["recovered"] for k, s in a["mse"].items() if k != "recovered"
        ),
        cases=both >= 0.75 * n and a["day_wins"] >= 5,
        signal=a["skill"]["recovered"] >= 0.40
        and (a["median_transient_skill"] or 0.0) > 0.0,
        dense=b["coverage"] >= 0.50
        and b["missions"] > 0
        and b["mse"]["recovered"] < b["mse"]["published"],
    )
    return dict(
        **evidence,
        gates=gates,
        both_wins=both,
        status="GO" if all(gates.values()) else "STOP",
    )


def reproduce(a, b):
    if type(a) == dict:
        assert a.keys() == b.keys()
        for k in a:
            reproduce(a[k], b[k])
    elif type(a) == list:
        assert len(a) == len(b)
        for u, v in zip(a, b):
            reproduce(u, v)
    elif type(a) == float:
        np.testing.assert_allclose(a, b, rtol=1.0e-7, atol=1.0e-9)
    else:
        assert a == b


def evaluate(mode):
    verify()
    items = read(LOCAL)["items"]
    assert read(LOCAL)["lock"] == D.sha(LOCK)
    assert [r["mission"] for r in items] == list(IDS)
    if mode == "check":
        assert read(FORECAST)["items"] == items and read(FORECAST)["lock"] == D.sha(
            LOCK
        )
    rows = []
    for p in items:
        m = p["mission"]
        src = D.validate(m, filename(m))
        assert D.sha(src) == p["source"]
        rows.append(analyze(src, m, True, p["forecast"]))
    obj = dict(synthetic=checks(), summary=decision(rows), missions=rows)
    if mode == "record":
        assert not RECORD.exists() and not FORECAST.exists()
        FORECAST.write_bytes(LOCAL.read_bytes())
        write(RECORD, obj)
    else:
        reproduce(read(RECORD), obj)
        print("Verified the reconstruction test.")
    print(obj["summary"]["status"], obj["summary"].get("gates"), D.sha(RECORD))


def main():
    if not __debug__:
        raise SystemExit("use ordinary Python")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "op",
        choices=["freeze", "fetch", "forecast", "record", "check", "develop", "verify"],
    )
    op = p.parse_args().op
    if op == "develop":
        print(checks())
        rows = [analyze(D.get(m), m, True) for m in D.TRAIN]
        doc = decision(rows)
        print(doc["status"], doc["totals"], doc["mse_all_eligible"])
        print(doc["summaries"]["eight"]["coverage"])
        return
    if op == "freeze":
        assert not any(filename(m).exists() for m in IDS)
        write(LOCK, dict(manifest=manifest(), utc=now()))
        print(D.sha(LOCK))
    verify()
    if op == "fetch":
        fetch()
    if op in ("forecast", "check"):
        predictions()
    if op in ("record", "check"):
        evaluate(op)


if __name__ == "__main__":
    main()
