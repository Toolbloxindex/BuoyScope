"""Inference on a rolling window with only NumPy and SciPy."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.special import expit

from positions import N

DILATIONS = (1, 2, 4, 8, 16, 4, 1)
WIDTH = 32
IN = 9


def features(xy):
    def smooth(w):
        return gaussian_filter1d(xy, w, axis=-1, mode="nearest")

    slow = smooth(16.0)
    near = smooth(0.82)
    west = np.clip((slow[:, 0:1] - 235.0) / 95.0, -2.0, 2.0)
    return (
        np.concatenate(
            [
                near - slow,
                np.gradient(near, axis=-1) * 4,
                (xy - near) * 18.0,
                (near - smooth(2.8)) * 3.0,
                west,
            ],
            axis=1,
        )
        .clip(-3.0, 3.0)
        .astype(np.float32)
    )


def conv(var, x, name, d=1):
    w = var[name + ".weight"]
    b = var[name + ".bias"]
    r = d * (w.shape[-1] // 2)
    a = np.pad(x, ((0, 0), (0, 0), (r, r)))
    # Batch over times into a 2D matrix, matching cross-correlation with zero padding.
    u = np.stack([a[:, :, k * d : k * d + N] for k in range(w.shape[-1])], axis=2)
    v = u.transpose(0, 3, 1, 2).reshape(len(x) * N, -1)
    return (v @ w.reshape(len(b), -1).T + b).reshape(len(x), N, -1).swapaxes(1, 2)


def forward(var, x):
    h = conv(var, x, "start")
    for j, d in enumerate(DILATIONS):
        u = conv(var, h, f"layers.{j}", d)
        h += 0.5 * (u * expit(u))
    return conv(var, h, "finish")[:, 0] * 0.35


def inference(var, xy):
    if not len(xy):
        return np.empty((0, N))
    x = features(xy)
    return np.concatenate(
        [forward(var, x[i : i + 48]) for i in range(0, len(x), 48)]
    ).astype(float)


def load_models(src):
    items = {}
    with np.load(src, allow_pickle=False) as archive:
        for k in archive.files:
            label, name = k.split("/", 1)
            items.setdefault(label, {})[name] = np.asarray(archive[k])
    return items


def network(items, xy):
    return np.mean(
        [inference(v, xy) for k, v in items.items() if k.startswith("seed")], axis=0
    )
