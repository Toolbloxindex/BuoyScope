"""Audit one archive file, optionally writing a new NetCDF companion.

No networking, no changes to the input. All file bytes must match a supported release.
"""

import argparse
import json
import sys
from pathlib import Path

import h5py
import numpy as np
from scipy.io import netcdf_file

import data as D

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "vectors"))
from assess import from_velocity
from clocked import edges, grid

INDEX = json.loads((HERE / "viewer/files.json").read_bytes())


def identify(path):
    if not path.is_file():
        raise ValueError("Expected a file")
    possible = [r for r in INDEX if r["bytes"] == path.stat().st_size]
    if not possible:
        raise ValueError("Size differs from the supported releases")
    key = D.sha(path)
    for r in possible:
        if key == r["sha256"]:
            return r
    raise ValueError("SHA-256 differs from the supported releases")


def convert(path):
    item = identify(path)
    with h5py.File(path) as src:
        clock = src["time"][:]
        day, t, z, sigs = from_velocity(src)
    if len(sigs) != item["rows"] or len(t) != item["n"]:
        raise ValueError("Unexpected shape")
    assert D.sha(path) == item["sha256"]
    return item, clock, t, sigs


def arrays(clock, t, signals):
    lens = np.array([len(d.t) for d in signals], dtype="i4")
    ng = int(lens.sum())
    if not ng:
        raise ValueError("No recoverable observations")
    corrected = np.stack([grid(s, t) for s in signals])

    def flat(name):
        return np.concatenate([getattr(d, name) for d in signals])

    def ending(fn, last):
        return np.concatenate(
            [np.r_[fn(d), last] if len(d.t) else np.empty(0) for d in signals]
        )

    vec = flat("value")
    headings = flat("angle")
    bearing = np.where(headings >= 0, headings * 0.01, np.nan)
    residual = ending(lambda d: np.where(np.isfinite(d.miss), d.miss, np.nan), np.nan)
    next_ok = ending(edges, False).astype(np.int8)
    next_dense = ending(lambda d: edges(d, "dense"), False).astype(np.int8)
    return dict(
        time=(
            clock,
            "time",
            "seconds since 1970-01-01 00:00:00",
            "Source sample time UTC",
        ),
        east_estimate=(
            corrected.real,
            "trace time",
            "m s-1",
            "Eastward velocity estimate, interpolated on admitted edges only",
        ),
        north_estimate=(
            corrected.imag,
            "trace time",
            "m s-1",
            "Northward velocity estimate, interpolated on admitted edges only",
        ),
        trace_index=(
            np.repeat(np.arange(len(signals), dtype="i4"), lens),
            "vertex",
            "1",
            "Source trajectory row, zero based",
        ),
        seconds=(
            flat("t"),
            "vertex",
            "s",
            "Estimated time since first sample of this file",
        ),
        speed_kmh=(
            flat("speed") / 100.0,
            "vertex",
            "km h-1",
            "Recovered speed, assuming VTG convention",
        ),
        course=(
            bearing,
            "vertex",
            "degree",
            "Candidate course clockwise from geographic north, missing at zero speed",
        ),
        east=(vec.real, "vertex", "m s-1", "Eastward velocity estimate at a vertex"),
        north=(vec.imag, "vertex", "m s-1", "Northward velocity estimate at a vertex"),
        use_to_next=(
            next_ok,
            "vertex",
            "1",
            "1 allows linear interpolation up to the following vertex on the same row",
        ),
        dense_to_next=(
            next_dense,
            "vertex",
            "1",
            "1 also requires a gap of at most 0.32 seconds",
        ),
        max_error=(
            residual,
            "vertex",
            "1",
            "Max error against encoded samples to next vertex in numeric archive units",
        ),
        vertex_error=(
            flat("residual"),
            "vertex",
            "1",
            "Re-encoding error at a reconstructed vertex in numeric archive units",
        ),
    )


def write(path, item, values):
    # Exclusive creation protects existing input, outputs and symlinks.
    with path.open("xb") as handle:
        with netcdf_file(handle, "w", version=2) as dest:
            dest.title = (
                "BuoyScope candidate velocities, archive consistency study only"
            )
            dest.source = "DUNEX October 2021, Rainville et al., US Coastal Research Program. doi:10.5281/zenodo.7757991"
            dest.source_sha256 = item["sha256"]
            dest.source_filename = item["name"]
            dest.restriction = "Local research estimates. Consult archive terms before sharing. Not for navigation."
            dest.connections = "No interpolation across use_to_next=0. Maximum gap 0.60 s and forward discrepancy 1e-7."
            dest.createDimension("trace", item["rows"])
            dest.createDimension("time", item["n"])
            dest.createDimension("vertex", len(values["seconds"][0]))
            for name, (arr, dims, units, label) in values.items():
                var = dest.createVariable(name, arr.dtype.char, tuple(dims.split()))
                var.units = units
                var.long_name = label
                if arr.dtype.kind == "f":
                    var._FillValue = np.float64(np.nan)
                var[:] = arr
    with netcdf_file(path, "r", mmap=False) as back:
        assert set(back.variables) == set(values)
        assert back.source_sha256.decode() == item["sha256"]
        for k, (a, *_) in values.items():
            assert np.array_equal(a, back.variables[k].data, equal_nan=True), k
    print("Verified", path.name, D.sha(path))


def main():
    if not __debug__:
        raise SystemExit("use ordinary Python")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument(
        "--out", type=Path, help="New companion .nc file. Omit for a summary only."
    )
    args = p.parse_args()
    if args.out and (args.out.suffix.lower() != ".nc" or args.out.exists()):
        p.error("Output must be a new .nc file")
    item, clock, t, sigs = convert(args.source)
    vals = arrays(clock, t, sigs)
    n = sum(d.stats["available"] for d in sigs)
    print("Verified source", item["name"], item["sha256"])
    print(
        "Recovered",
        sum(d.stats["joint"] for d in sigs),
        "nonzero courses across",
        len(sigs),
        "traces",
    )
    print(
        "On admitted intervals",
        np.isfinite(vals["east_estimate"][0]).sum(),
        "of",
        n,
        "valid input samples",
    )
    print("Research estimates only. Each trace uses a zero-based row index.")
    if args.out:
        write(args.out, item, vals)
        assert D.sha(args.source) == item["sha256"]


if __name__ == "__main__":
    main()
