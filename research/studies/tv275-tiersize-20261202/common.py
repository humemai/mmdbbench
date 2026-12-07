"""Shared by the three kits of 2026-12-02: rounds with rotating order, throttle counters, and the bootstrap."""

import os
import random
import statistics
import subprocess
import time
from pathlib import Path

GATE_C = 75  # a unit starts when the package is at most this warm, after at most GATE_WAIT_S of waiting
GATE_WAIT_S = 120


def _read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def throttle_ms():
    """Cumulative core and package throttle milliseconds of every cpu this process may use."""
    out = {}
    for c in sorted(os.sched_getaffinity(0)):
        d = f"/sys/devices/system/cpu/cpu{c}/thermal_throttle"
        for name in ("core_throttle_total_time_ms", "package_throttle_total_time_ms"):
            v = _read(f"{d}/{name}")
            out[(c, name)] = int(v) if v.isdigit() else None
    return out


def pkg_temp_c():
    for z in Path("/sys/class/thermal").glob("thermal_zone*"):
        if _read(z / "type") == "x86_pkg_temp":
            return int(_read(z / "temp")) / 1000
    return None


def cool():
    start = time.monotonic()
    while True:
        t = pkg_temp_c()
        if t is None or t <= GATE_C or time.monotonic() - start > GATE_WAIT_S:
            return t
        time.sleep(5)


def read_runs(out):
    p = Path(out) / "runs.tsv"
    if not p.exists():
        return []
    rows = []
    for line in p.read_text().splitlines()[1:]:
        r, cell, arm, rc, wall, thr, temp = line.split("\t")
        rows.append({"round": int(r), "cell": cell, "arm": arm, "rc": int(rc), "wall_s": float(wall),
                     "throttle_ms": None if thr == "unknown" else int(thr), "temp": temp})
    return rows


def latest(rows):
    return {(r["round"], r["cell"], r["arm"]): r for r in rows}


def clean_rounds(rows, cell, arms):
    """Rounds in which every arm of the cell finished and lost at most 1 percent of its wall time to throttling."""
    last = latest(rows)
    good = []
    for n in sorted({k[0] for k in last}):
        got = [last.get((n, cell, a)) for a in arms]
        if all(g and g["rc"] == 0 and g["throttle_ms"] is not None and g["throttle_ms"] <= 10 * g["wall_s"] for g in got):
            good.append(n)
    return good


def rotate(xs, n):
    k = (n - 1) % len(xs)
    ys = xs[k:] + xs[:k]
    return ys[::-1] if n % 2 == 0 else ys


def drive(out, cells, arms, argv_of, min_clean, max_rounds, max_h):
    """Run rounds until every cell has min_clean clean rounds, at most max_rounds and max_h hours. A failed unit stops
    the job (SystemExit 4). A restarted job skips the units that finished."""
    out = Path(out)
    (out / "units").mkdir(parents=True, exist_ok=True)
    tsv = out / "runs.tsv"
    if not tsv.exists():
        tsv.write_text("round\tcell\tarm\trc\twall_s\tthrottle_ms\tstart_temp_c\n")
    begun = time.monotonic()
    for n in range(1, max_rounds + 1):
        done = latest(read_runs(out))
        for cell in rotate(list(cells), n):
            for arm in rotate(list(arms), n):
                result = out / "units" / f"r{n:02d}-{cell}-{arm}.out"
                old = done.get((n, cell, arm))
                if old and old["rc"] == 0 and result.exists():
                    continue
                if time.monotonic() - begun > max_h * 3600:
                    print(f"time cap of {max_h} h reached in round {n}; scoring what finished", flush=True)
                    return
                temp = cool()
                before = throttle_ms()
                t0 = time.monotonic()
                with open(out / "units" / f"r{n:02d}-{cell}-{arm}.log", "w") as log:
                    rc = subprocess.run(argv_of(cell, arm, n, str(result)), stdout=log, stderr=subprocess.STDOUT).returncode
                wall = time.monotonic() - t0
                after = throttle_ms()
                deltas = [after[k] - before[k] for k in before if before[k] is not None and after[k] is not None]
                thr = max(deltas) if len(deltas) == len(before) and deltas else "unknown"
                with open(tsv, "a") as f:
                    f.write(f"{n}\t{cell}\t{arm}\t{rc}\t{wall:.2f}\t{thr}\t{temp}\n")
                print(f"round {n} cell {cell} arm {arm} rc {rc} wall {wall:.1f}s throttle {thr} ms temp {temp}", flush=True)
                if rc != 0:
                    print((out / "units" / f"r{n:02d}-{cell}-{arm}.log").read_text()[-3000:], flush=True)
                    raise SystemExit(4)
        rows = read_runs(out)
        if n >= min_clean and all(len(clean_rounds(rows, c, arms)) >= min_clean for c in cells):
            return


def boot(xs, resamples=10000, seed=1):
    """Median and its 95 percent percentile bootstrap interval."""
    rng = random.Random(seed)
    meds = sorted(statistics.median(rng.choices(xs, k=len(xs))) for _ in range(resamples))
    return statistics.median(xs), meds[int(0.025 * resamples)], meds[int(0.975 * resamples) - 1]


def fmt(t):
    return f"{t[0]:.3f} [{t[1]:.3f}, {t[2]:.3f}]"
