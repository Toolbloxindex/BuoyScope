"""Cross-shore and along-shore positions only. Keep evaluation heights separate."""

from dataclasses import dataclass
from datetime import UTC, datetime

import h5py
import numpy as np
from scipy import signal
from scipy.fft import irfft, rfft, rfftfreq

import data as D

N = 384
MIDDLE = slice(N // 4, 3 * N // 4)
STEP = N // 2
FREQ = rfftfreq(N, 0.25)
BAND = (FREQ >= 0.045) & (FREQ <= 0.55)
F = FREQ[BAND]
TUK = signal.windows.tukey(N, 0.45)
CLOCK = {
    1: 4,
    **dict.fromkeys([2, 3, 4, 5], 5),
    **dict.fromkeys(range(8, 15), 7),
    **dict.fromkeys(range(15, 20), 8),
    **dict.fromkeys(range(20, 24), 10),
    **dict.fromkeys(range(24, 27), 11),
}
PRIMARY = tuple(m for m in D.TEST if CLOCK[m] > 8)
assert len(PRIMARY) == 7


@dataclass
class Tracks:
    xy: np.ndarray
    row: np.ndarray
    start: np.ndarray


def read_xy(path, m):
    """Read x, y and check timing. No signal-dependent alignment or height mask."""
    with h5py.File(path) as src:
        t = src["time"][:]
        assert np.allclose(np.diff(t), 1 / 12, rtol=0, atol=2.0e-6)
        assert (
            datetime.fromtimestamp(float(t[0]), UTC).date().isoformat()
            == f"2021-10-{CLOCK[m]:02d}"
        )
        a = np.stack([src[key][:, ::3] for key in ["xFRF", "yFRF"]], axis=1)
    rows, starts = np.meshgrid(
        np.arange(len(a)), np.arange(0, a.shape[2] - N + 1, STEP)
    )
    rows, starts = rows.ravel(), starts.ravel()
    index = starts[:, None] + np.arange(N)
    xy = a[rows[:, None], :, index].transpose(0, 2, 1)
    good = (np.isfinite(xy) & (abs(xy) < 10000)).all(axis=(1, 2))
    return Tracks(xy[good].copy(), rows[good], starts[good])


def read_heights(path, tracks):
    with h5py.File(path) as src:
        z = src["sea_surface_elevation"][:, ::3]
    height = z[tracks.row[:, None], tracks.start[:, None] + np.arange(N)]
    use = (np.isfinite(height) & (abs(height) < 10000)).all(axis=-1)
    return height, use


def development(group=D.TRAIN):
    stacks = []
    for m in group:
        if m not in D.TRAIN:
            raise ValueError("outside training")
        path = D.get(m)
        tr = read_xy(path, m)
        y, ok = read_heights(path, tr)
        stacks.append((tr.xy[ok], y[ok], np.full(int(ok.sum()), m)))
    return tuple(np.concatenate(a) for a in zip(*stacks))


def spectrum(xy):
    return rfft(signal.detrend(xy, axis=-1) * TUK)[..., BAND]


def rebuild(spec):
    full = np.zeros((*spec.shape[:-1], len(FREQ)), complex)
    full[..., BAND] = spec
    return irfft(full, n=N)


def depth(xy):
    return np.clip(0.018 * (xy[:, 0] - 100.0).mean(axis=-1), 0.6, 6.0)


def multiplier(h):
    """Solve (kh) tanh(kh) = h omega^2 / g, then transform shoreward displacement."""
    rhs = np.atleast_1d(h)[:, None] * (2 * np.pi * F) ** 2 / 9.81
    arg = np.maximum(rhs, np.sqrt(rhs))
    for _ in range(10):
        tanh = np.tanh(arg)
        arg -= (arg * tanh - rhs) / (tanh + arg * (1.0 - tanh * tanh))
    assert np.max(abs(arg * np.tanh(arg) - rhs)) < 1.0e-10
    return -1j * np.tanh(arg)


def airy(xy, params=None, C=None):
    if C is None:
        C = spectrum(xy)
    (h, tau, gain) = (0, 0.0, 1.0) if params is None else params
    M = multiplier(h if h > 0 else depth(xy))
    return gain * rebuild(M * C[:, 0] * np.exp(2j * np.pi * F * tau))


def learn_airy(xy, y):
    # Analytic common least-squares scale and a short fixed grid of lag and depth.
    Z = spectrum(xy)[:, 0]
    best = None
    for h in [0, 0.75, 1.5, 3.0, 5.0]:
        u = multiplier(h if h > 0 else depth(xy)) * Z
        v = y[:, MIDDLE]
        for tau in np.arange(0, 3.001, 0.25):
            p = rebuild(u * np.exp(2j * np.pi * F * tau))[:, MIDDLE]
            g = max(0.0, np.vdot(p, v) / np.vdot(p, p))
            val = float(np.mean((v - p * g) ** 2))
            if best is None or val < best[0]:
                best = (val, h, tau, g)
    return np.array(best[1:])


def condition(xy, C):
    # Cross-shore location can change the relationship between motion and height.
    q = np.clip((xy[:, 0].mean(axis=-1) - 230.0) / 100.0, -1.0, 2.0)[:, None, None]
    return np.concatenate([C, C * q], axis=1)


def learn_filter(xy, y):
    C = condition(xy, spectrum(xy))
    Z = rfft(y * TUK)[:, BAND]
    gram = np.einsum("nkf,nlf->fkl", C.conj(), C)
    rhs = np.einsum("nkf,nf->fk", C.conj(), Z)
    K = np.exp(-0.5 * ((F[:, None] - F[None, :]) / 0.012) ** 2)
    S = np.einsum("fu,ukl->fkl", K, gram)
    S += np.eye(4)[None] * (
        0.012 * np.trace(S, axis1=-1, axis2=-2).real[:, None, None] + 0.001
    )
    return np.linalg.solve(S, (K @ rhs)[:, :, None])[:, :, 0]


def filtered(xy, beta, C=None):
    if C is None:
        C = spectrum(xy)
    return rebuild(np.einsum("nkf,fk->nf", condition(xy, C), beta))


def fit(xy, y):
    return dict(physics=learn_airy(xy, y), linear=learn_filter(xy, y))


def compare(xy, params):
    C = spectrum(xy)
    return dict(
        zero=np.zeros((len(xy), N)),
        airy=airy(xy, None, C),
        grid=airy(xy, params["physics"], C),
        linear=filtered(xy, params["linear"], C),
    )


def skill(pred, y):
    val = (pred[:, MIDDLE] - y[:, MIDDLE]) ** 2
    return float(1.0 - np.sum(val) / np.sum(y[:, MIDDLE] ** 2))


def pretest():
    x, y, m = development()
    train = m <= 14
    params = fit(x[train], y[train])
    print(
        "Training and diagnostics",
        x.shape,
        "Airy [fixed depth or 0 for slope, advance, scale]",
        params["physics"],
    )
    p = compare(x, params)
    p["time_displaced"] = np.roll(p["linear"], 44, axis=-1)
    print("mission, windows", *p)
    for k in D.TRAIN:
        print(
            k,
            int((m == k).sum()),
            *(round(skill(u[m == k], y[m == k]), 4) for u in p.values()),
        )


if __name__ == "__main__":
    pretest()
