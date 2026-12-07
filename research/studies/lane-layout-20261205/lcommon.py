"""Protocol shared by the four workload programs of concurrency-ladder-20261204.

A copy builds its data (untimed), writes SYNC/ready.<id>, waits for SYNC/go (one line: the epoch second T0), warms up until T0+warm, measures the fixed
length `dur` from there, and writes one JSON file. Every operation is timed with perf_counter_ns; the timing costs the same at every k, so ratios are fair.
"""
import array
import json
import os
import sys
import time

# One thread per copy: the ladder measures copies, not a copy's own threads. Set before numpy is imported.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[_v] = "1"

import numpy as np  # noqa: E402  (after the thread variables)


def parse_args(extra=()):
    """--id I --sync DIR --warm S --dur S --win S --out FILE plus workload keys given as name=value in `extra` (name, default, type)."""
    a = sys.argv[1:]
    cfg = {"id": 0, "sync": None, "warm": 5.0, "dur": 20.0, "win": 1.0, "out": None}
    for name, default, _t in extra:
        cfg[name] = default
    kinds = {"id": int, "sync": str, "warm": float, "dur": float, "win": float, "out": str}
    for name, _d, t in extra:
        kinds[name] = t
    i = 0
    while i < len(a):
        key = a[i].lstrip("-").replace("-", "_")
        if key not in kinds or i + 1 >= len(a):
            raise SystemExit(f"bad argument {a[i]!r}")
        cfg[key] = kinds[key](a[i + 1])
        i += 2
    if cfg["sync"] is None or cfg["out"] is None:
        raise SystemExit("--sync and --out are required")
    return cfg


def _percentiles(lat_ns):
    if len(lat_ns) == 0:
        return {"p50_us": None, "p99_us": None, "max_us": None}
    p50, p99 = np.percentile(lat_ns, [50, 99])
    return {"p50_us": float(p50) / 1e3, "p99_us": float(p99) / 1e3, "max_us": float(lat_ns.max()) / 1e3}


def run(cfg, workload, op, units_per_op, unit_name, extra_out=None):
    """Barrier, warm-up, measurement, result file. `op` is a no-argument callable doing one operation."""
    open(os.path.join(cfg["sync"], f"ready.{cfg['id']}"), "w").close()
    go = os.path.join(cfg["sync"], "go")
    while not os.path.exists(go):
        time.sleep(0.005)
    with open(go) as f:
        t0_epoch = float(f.read().strip())
    while time.time() < t0_epoch:
        time.sleep(0.0005)
    pc = time.perf_counter_ns
    base = pc()
    warm_end = base + int(cfg["warm"] * 1e9)
    stop = warm_end + int(cfg["dur"] * 1e9)
    start_epoch = time.time()
    t1 = base
    while t1 < warm_end:
        op()
        t1 = pc()
    lat = array.array("q")
    end = array.array("q")
    t_run0 = pc()
    t1 = t_run0
    while t1 < stop:
        t_a = pc()
        op()
        t1 = pc()
        lat.append(t1 - t_a)
        end.append(t1)
    t_run1 = pc()
    lat_a = np.frombuffer(lat, dtype=np.int64)
    end_a = np.frombuffer(end, dtype=np.int64)
    win_ns = int(cfg["win"] * 1e9)
    nwin = max(1, int(cfg["dur"] / cfg["win"]))
    widx = np.minimum((end_a - warm_end) // win_ns, nwin - 1)
    win_ops, win_p99 = [], []
    for w in range(nwin):
        m = widx == w
        win_ops.append(int(m.sum()))
        win_p99.append(float(np.percentile(lat_a[m], 99)) / 1e3 if m.any() else None)
    secs = (t_run1 - t_run0) / 1e9
    ops = int(len(lat_a))
    with open("/proc/self/status") as f:
        status = f.read()
    threads = int([ln for ln in status.splitlines() if ln.startswith("Threads:")][0].split()[1])
    res = {
        "workload": workload, "copy": cfg["id"], "cpus": sorted(os.sched_getaffinity(0)), "threads": threads,
        "start_epoch": start_epoch, "t0_epoch": t0_epoch, "warm_s": cfg["warm"], "dur_s": cfg["dur"], "win_s": cfg["win"],
        "measured_s": secs, "ops": ops, "ops_per_s": ops / secs if secs else None, "unit": unit_name,
        "units_per_s": ops * units_per_op / secs if secs else None,
        "win_ops": win_ops, "win_ops_min": min(win_ops), "win_ops_max": max(win_ops),
        "win_p99_us_median": float(np.median([x for x in win_p99 if x is not None])) if any(x is not None for x in win_p99) else None,
    }
    res.update(_percentiles(lat_a))
    if extra_out:
        res.update(extra_out)
    tmp = cfg["out"] + ".tmp"
    with open(tmp, "w") as f:
        json.dump(res, f)
    os.replace(tmp, cfg["out"])
