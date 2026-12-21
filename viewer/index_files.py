"""Build the byte index for the offline viewer from verified, uncompressed files."""

import argparse
import json
import sys
from pathlib import Path

import h5py
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "vectors"))
from confirm import IDS, filename

import data as D

MANIFEST = Path(__file__).with_name("files.json")


def describe(m, path):
    D.validate(m, path)
    item = dict(
        mission=m, name=path.name, bytes=path.stat().st_size, sha256=D.sha(path)
    )
    with h5py.File(path) as f:
        rows, n = f["velocity_ew"].shape
        item.update(rows=rows, n=n, offsets={})
        for name in ["time", "velocity_ew", "velocity_ns", "longitude", "latitude"]:
            d = f[name]
            assert d.shape == ((n,) if name == "time" else (rows, n))
            assert d.chunks is None and d.compression is None and d.dtype.str == "<f8"
            offset = d.id.get_offset()
            assert 0 < offset <= path.stat().st_size - d.size * 8
            item["offsets"][name] = offset
            arr = np.fromfile(path, dtype="<f8", count=d.size, offset=offset).reshape(
                d.shape
            )
            assert np.array_equal(arr, d[:], equal_nan=True)
    return item


def source(m):
    if m in D.TRAIN:
        return D.filename(m)
    if m in IDS:
        return filename(m)
    raise ValueError("outside the recovery study")


def main():
    if not __debug__:
        raise SystemExit("use ordinary Python")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record", action="store_true")
    args = p.parse_args()
    items = [describe(m, source(m)) for m in D.TRAIN + IDS]
    if args.record:
        with MANIFEST.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(items, f, indent=2)
            f.write("\n")
    else:
        assert json.loads(MANIFEST.read_bytes()) == items
    print(
        "Verified byte offsets in",
        len(items),
        "missions",
        sum(i["rows"] for i in items),
        "traces",
    )


if __name__ == "__main__":
    main()
