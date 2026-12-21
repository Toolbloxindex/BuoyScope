"""Audit all locks and recompute the decisions without reading observations or using a network."""

from pathlib import Path
import hashlib, sys, json
import numpy as np
from datetime import datetime

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "vectors"))
import confirm
import pilot
import test_clocked
import evaluate as e


def get(f):
    return json.loads((HERE / f).read_bytes())


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check():
    if not __debug__:
        raise SystemExit("use ordinary Python")
    for name in [
        "plan.lock.json",
        "vectors/plan.lock.json",
        "vectors/bearing.lock.json",
    ]:
        p = get(name)
        buf = (
            json.dumps(p["snapshot"], ensure_ascii=False, indent=2, allow_nan=False)
            + "\n"
        ).encode()
        assert sha(buf) == p["sha256"]
    e.check_lock()
    v = get("height/receipt.json")
    assert v["scores"] == e.D.sha(e.OUT) and v["before_outcomes"] == e.digest(
        v["items"]
    )
    assert [r["mission"] for r in v["items"]] == list(e.D.TEST)
    assert all(r["lock"] == e.D.sha(e.LOCK) for r in v["items"])
    metrics = get("height/metrics.json")
    assert metrics["primary"] == e.summarize(metrics["missions"], e.PRIMARY)
    assert metrics["all_dates"] == e.summarize(metrics["missions"], e.D.TEST)
    dev = get("vectors/development.json")
    assert [z["mission"] for z in dev["missions"]] == list(e.D.TRAIN)
    # Stored pilot statistics and individual MSEs were rounded separately.
    s = pilot.stats(dev["missions"])
    assert s["passed"] and s["passed"] == dev["summary"]["passed"]
    for k in ["2", "8"]:
        for m, vv in s[k]["mse"].items():
            np.testing.assert_allclose(
                vv, dev["summary"][k]["mse"][m], rtol=0.0, atol=2.0e-8
            )
    confirm.verify()
    b = get("vectors/forecasts.json")
    assert b["lock"] == e.D.sha(confirm.LOCK)
    assert datetime.fromisoformat(b["utc"]) > datetime.fromisoformat(
        get("vectors/confirmation.lock.json")["utc"]
    )
    assert [r["mission"] for r in b["items"]] == list(confirm.IDS)
    doc = get("vectors/confirmation.json")
    assert doc["synthetic"] == test_clocked.checks()
    confirm.reproduce(doc["summary"], confirm.decision(doc["missions"]))
    files = {a["mission"]: a for a in get("viewer/files.json")}
    assert set(files) == set(e.D.TRAIN + confirm.IDS)
    for m, r, out in zip(confirm.IDS, doc["missions"], b["items"], strict=True):
        assert out["source"] == files[m]["sha256"]
        assert r["mission"] == m and r["forecast"] == out["forecast"]
        assert r["traces"] == files[m]["rows"]
        for k, t in r["tests"].items():
            assert t["n"] <= t["eligible"]
            for a, val in t["model"].items():
                np.testing.assert_allclose(
                    val["east_rmse"] ** 2 + val["north_rmse"] ** 2, val["mse"]
                )
                np.testing.assert_allclose(
                    1 - val["mse"] / t["model"]["still"]["mse"],
                    val["skill"],
                    atol=1.0e-10,
                )
    sums = HERE / "RELEASE-SHA256SUMS"
    if sums.is_file():
        for line in sums.read_text(encoding="utf-8").splitlines():
            key, n = line.split("  ", 1)
            target = (HERE / n).resolve()
            assert target.is_relative_to(HERE) and sha(target.read_bytes()) == key, n
        print("Release digests checked.")
    print(
        "All three plans, frozen methods, forecasts, summary identities and decisions verified."
    )
    print(
        "Velocity",
        doc["summary"]["status"],
        "GPS-only heave",
        metrics["primary"]["usable"],
    )


if __name__ == "__main__":
    check()
