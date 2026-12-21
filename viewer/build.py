"""Build the portable viewer using only aggregate results and the approved file index."""

from pathlib import Path
import json, argparse, hashlib

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
DEST = PROJECT / "BuoyScope.html"


def data():
    report = json.loads((PROJECT / "vectors/confirmation.json").read_bytes())
    summary = report["summary"]
    assert summary["status"] == "GO" and all(summary["gates"].values())
    missions = []
    for item in report["missions"]:
        tests = {}
        for name, d in item["tests"].items():
            val = d["model"]["recovered"]
            tests[name] = dict(
                n=d["n"],
                eligible=d["eligible"],
                skill=val["skill"],
                median=val["median"],
                p90=val["p90"],
                mse={k: score["mse"] for k, score in d["model"].items()},
            )
        missions.append(
            dict(
                mission=item["mission"],
                day=int(item["day"][-2:]),
                rows=item["traces"],
                joint=item["counts"]["joint"],
                tests=tests,
            )
        )
    return dict(
        missions=missions,
        summary=summary["summaries"],
        full=summary["mse_all_eligible"],
        files=json.loads((HERE / "files.json").read_bytes()),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    opt = parser.parse_args()
    src = lambda name: (HERE / name).read_text(encoding="utf-8")
    page = src("template.html")
    for marker, text in [
        (
            "JSON",
            json.dumps(
                data(), ensure_ascii=True, separators=(",", ":"), allow_nan=False
            ).replace("<", "\\u003c"),
        ),
        ("STYLE", src("styles.css")),
        ("ENGINE", src("engine.js")),
        ("APP", src("app.js")),
    ]:
        tag = "@@" + marker + "@@"
        assert page.count(tag) == 1 and "</script" not in text.lower()
        page = page.replace(tag, text)
    assert "@@" not in page
    payload = page.encode("utf-8")
    if opt.check:
        assert DEST.read_bytes() == payload
    else:
        DEST.write_bytes(payload)
    print(DEST.name, len(payload), hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
