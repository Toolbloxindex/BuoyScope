import json
import os
import time
from pathlib import Path

for k in [
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
]:
    os.environ[k] = "1"
os.environ["CUDA_CACHE_DISABLE"] = "1"
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
os.environ["CUDA_MODULE_LOADING"] = "LAZY"
HERE = Path(__file__).resolve().parent
import numpy as np
import torch

torch.set_num_threads(1)
torch.set_num_interop_threads(1)
import subprocess

from torch import nn
from torch.nn import functional as F


def prepare(seed=624713):
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False


def health():
    args = [
        "nvidia-smi",
        "--query-gpu=temperature.gpu,power.draw,utilization.gpu,memory.free",
        "--format=csv,noheader,nounits",
    ]
    row = subprocess.check_output(args, text=True, timeout=10).splitlines()[0]
    t, p, u, m = map(float, row.split(","))
    return dict(temperature=t, watts=p, busy=u, free_mib=m)


class Meter:
    def __init__(self, deadline=480, device="cuda"):
        import psutil

        self.proc = psutil.Process()
        self.device = device
        self.start = time.monotonic()
        self.deadline = deadline
        self.points = []
        if os.name == "nt":
            self.proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        if self.device == "cuda":
            assert torch.cuda.is_available()
            torch.cuda.set_per_process_memory_fraction(0.46)
        self.step("start")

    def step(self, tag):
        if self.device == "cuda":
            torch.cuda.synchronize()
            s = health()
            s.update(
                allocated=torch.cuda.max_memory_allocated(),
                reserved=torch.cuda.max_memory_reserved(),
            )
        else:
            s = dict(allocated=0, reserved=0, temperature=0)
        s.update(wall=time.monotonic() - self.start, cpu=time.process_time(), tag=tag)
        rss = self.proc.memory_info()
        s["rss"] = max(rss.rss, getattr(rss, "peak_wset", 0))
        self.points.append(s)
        if (
            s["temperature"] >= 74
            or s["reserved"] >= 4 * 2**30
            or s["wall"] > self.deadline - 6
            or (HERE / "PAUSE").exists()
        ):
            raise RuntimeError("resource stop")
        return s


import argparse
from datetime import UTC, datetime

from heave import DILATIONS, IN, WIDTH, features, inference
from positions import MIDDLE, compare, development, fit, skill


class Predictor(nn.Module):
    def __init__(self):
        super().__init__()
        self.start = nn.Conv1d(IN, WIDTH, 1)
        self.layers = nn.ModuleList(
            nn.Conv1d(WIDTH, WIDTH, 5, dilation=d, padding=2 * d) for d in DILATIONS
        )
        self.finish = nn.Conv1d(WIDTH, 1, 1)

    def forward(self, x):
        u = self.start(x)
        for layer in self.layers:
            u = u + 0.5 * F.silu(layer(u))
        return 0.35 * self.finish(u)[:, 0]


def snapshot(model):
    return {k: v.detach().cpu().numpy().copy() for k, v in model.state_dict().items()}


def train(x, y, seed, steps, meter, diagnostic=None):
    prepare(seed)
    net = Predictor().to(meter.device)
    opt = torch.optim.AdamW(net.parameters(), lr=0.0018, weight_decay=0.004)
    tensor = lambda a: torch.tensor(a, dtype=torch.float32, device=meter.device)
    X, Y = tensor(features(x)), tensor(y[:, MIDDLE])
    curve = []
    if diagnostic is not None:
        vx, vy, vm = diagnostic
        test = tensor(features(vx))
    for k in range(steps):
        ids = torch.randint(0, len(x), (32,), device=meter.device)
        pred = net(X[ids])[:, MIDDLE]
        err = pred - Y[ids]
        # Smooth robust loss in meters, scale close to the wave height.
        loss = torch.mean(torch.sqrt(err * err + 0.25**2))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 0.5)
        opt.step()
        if (k + 1) % 64 == 0 or k + 1 == steps:
            meter.step(f"{seed}-{k + 1}")
            row = dict(steps=k + 1, loss=round(float(loss.detach().item()), 7))
            if diagnostic is not None:
                with torch.no_grad():
                    estimate = net(test).cpu().numpy()
                row["development"] = [
                    skill(estimate[vm == i], vy[vm == i]) for i in (15, 16)
                ]
                score = round(float(np.mean(row["development"])), 5)
                print("Development", k + 1, score, flush=True)
            curve.append(row)
    weights = snapshot(net)
    with torch.no_grad():
        check = net(X[:12]).cpu().numpy()
    maximum = float(np.max(abs(inference(weights, x[:12]) - check)))
    assert maximum < 1.0e-5
    info = dict(
        seed=seed,
        n=len(x),
        steps=steps,
        parameters=sum(w.size for w in weights.values()),
        curve=curve,
        max_numpy_difference=maximum,
    )
    return info, weights


def study(device, destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name in ["fit.json", "models.npz"]:
        if (destination / name).exists():
            raise FileExistsError(name)
    stamp = datetime.now(UTC).isoformat()
    monitor = Meter(300, device)
    x, y, m = development()
    trainset = m <= 14
    dev = m > 14
    base = fit(x[trainset], y[trainset])
    val = compare(x[dev], base)
    val["displaced_linear"] = np.roll(val["linear"], 44, axis=1)
    diag = {
        k: [skill(v[m[dev] == j], y[dev][m[dev] == j]) for j in (15, 16)]
        for k, v in val.items()
    }
    prep, _ = train(
        x[trainset], y[trainset], 243177, 896, monitor, (x[dev], y[dev], m[dev])
    )
    best = max(prep["curve"], key=lambda t: np.mean(t["development"]))["steps"]
    final_steps = int(round(best * len(x) / trainset.sum()))
    final = fit(x, y)
    bundle = {f"base/{k}": v for k, v in final.items()}
    logs = []
    for seed in [487011, 587011, 687011]:
        result, params = train(x, y, seed, final_steps, monitor)
        bundle.update({f"seed{seed}/{k}": v for k, v in params.items()})
        logs.append(result)
    monitor.step("trained")
    record = dict(
        utc=stamp,
        torch=str(torch.__version__),
        device=torch.cuda.get_device_name(0) if device == "cuda" else device,
        baseline=diag,
        selection=prep,
        chosen_steps=best,
        steps=final_steps,
        logs=logs,
        usage=monitor.points,
    )
    np.savez(destination / "models.npz", **bundle)
    with (destination / "fit.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(record, f, allow_nan=False, indent=2)
        f.write("\n")
    print("Selected", best, "then trained", final_steps, "steps x 3", diag)
    print("Finished", monitor.points[-1], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--device", choices=["cuda", "cpu"], default="cpu")
    p.add_argument("--to", default="refit", type=Path)
    opt = p.parse_args()
    study(opt.device, opt.to)
