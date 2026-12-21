"""Fetch only the published development missions. Verify before decoding."""

from pathlib import Path
import argparse, json, shutil, hashlib, time
import requests

HOME = Path(__file__).resolve().parent
SRC = HOME / "inputs.json"
BASE = "https://zenodo.org/records/7757991/files/"
LIST = json.loads(SRC.read_bytes())
MISSIONS = {r["number"]: r for r in LIST["files"]}
EARLY = tuple(m for m in MISSIONS if m <= 26)
TRAIN = tuple(m for m in EARLY if m <= 16)
TEST = tuple(m for m in EARLY if m > 16)
CACHE = HOME / "cache"
assert len(MISSIONS) == 67 and len(TRAIN) == 14 and len(TEST) == 10


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def validate(m, path):
    spec = MISSIONS[m]
    assert path.is_file() and path.stat().st_size == spec["bytes"]
    with path.open("rb") as f:
        assert hashlib.file_digest(f, "md5").hexdigest() == spec["md5"], m
    return path


def filename(m):
    if m not in EARLY:
        raise ValueError("outside development")
    spec = MISSIONS[m]
    assert spec["name"] == f"mission_{m}.nc" and 1000 < spec["bytes"] < 100_000_000
    return CACHE / spec["name"]


def get(m):
    return validate(m, filename(m))


def download(m, s):
    p = filename(m)
    if p.exists():
        return get(m)
    if shutil.disk_usage(HOME).free < 5_800_000_000 or (HOME / "PAUSE").exists():
        raise RuntimeError("pause")
    spec = MISSIONS[m]
    tmp = p.with_suffix(".partial")
    with s.get(BASE + p.name + "?download=1", timeout=(15, 100), stream=True) as resp:
        if resp.status_code != 200:
            raise OSError("HTTP " + str(resp.status_code))
        with tmp.open("wb") as f:
            for chunk in resp.iter_content(262144):
                if f.tell() + len(chunk) > spec["bytes"]:
                    raise ValueError("length differs")
                f.write(chunk)
    validate(m, tmp)
    tmp.replace(p)
    time.sleep(1.0)
    return p


def main():
    if not __debug__:
        raise SystemExit("enable assertions")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=["inspect", "train", "test", "all", "check"])
    op = cli.parse_args().stage
    create = op != "check"
    selected = {"inspect": EARLY[:5], "train": TRAIN, "test": TEST}.get(op, EARLY)
    if create:
        CACHE.mkdir(exist_ok=True)
    total = 0
    with requests.Session() as s:
        for i in selected:
            p = download(i, s) if create else get(i)
            total += p.stat().st_size
            print(p.name, p.stat().st_size, sha(p), flush=True)
    print("Verified", len(selected), "files", total, "bytes")


if __name__ == "__main__":
    main()
