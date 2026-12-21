"""Exercise file identity, missing markers, NetCDF, and exclusive creation."""

from pathlib import Path
from tempfile import TemporaryDirectory

import h5py
import numpy as np

import data as D
import recover


def test(path):
    item, clock, t, sigs = recover.convert(path)
    a = recover.arrays(clock, t, sigs)
    with TemporaryDirectory() as out:
        target = Path(out) / "candidate.nc"
        recover.write(target, item, a)
        before = D.sha(target)
        assert before != D.sha(path)
        try:
            recover.write(target, item, a)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Overwrite")
        assert before == D.sha(target)
        other = Path(out) / "wrong.nc"
        b = bytearray(path.read_bytes())
        b[-10] ^= 1
        other.write_bytes(b)
        try:
            recover.identify(other)
        except ValueError as er:
            assert "SHA-256" in str(er)
        else:
            raise AssertionError("Changed source")
    east = a["east_estimate"][0]
    north = a["north_estimate"][0]
    assert np.array_equal(np.isnan(east), np.isnan(north))
    with h5py.File(path) as src:
        z = src["velocity_ew"][:] + 1j * src["velocity_ns"][:]
        assert np.isnan(east[~np.isfinite(z) | (abs(z) >= 100)]).all()
    rows = a["trace_index"][0]
    end = np.r_[rows[1:] != rows[:-1], True]
    ok = a["use_to_next"][0].astype(bool)
    assert not ok[end].any() and not np.any(a["dense_to_next"][0] & ~ok)
    assert np.max(a["max_error"][0][ok]) <= 1.0e-7
    assert np.max(np.diff(a["seconds"][0])[ok[:-1]]) <= 0.60
    assert D.sha(path) == item["sha256"]
    print("Round-trip, missing intervals and both file guards passed", item["name"])


if __name__ == "__main__":
    for m in [1, 5, 10, 16]:
        test(D.get(m))
