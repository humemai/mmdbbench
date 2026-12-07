#!/usr/bin/env python3
"""spread195.py ROWS_CSV STATUS_TXT: the measured solo spread of the small-size cells that fit a compare lane, and the bound and repeat count of
mmdbbench#195 that follow from it by the rule of PREREG-195-draft.md section 4. Standard library only; every number of that section is printed here.

ROWS_CSV is a landing's runs file (cell sizes and memory caps), STATUS_TXT the benchmark host's stage log (cell wall times, the lines
`[i/n] <run id> <secs>s (<cores>) -> ok`). Wall time is the figure of the pilot (#164) and of #195. A cell is (run id without its repetition,
stage letter), so the JVM chain, the native chain and a comparator chain stay apart. Only full-width solo runs (cores 0-11) count.
"""
import csv
import math
import random
import re
import statistics as st
import sys

CELL = re.compile(r"^\s+\[\d+/\d+\] (\S+) ([\d.]+)s \(0-11\) -> ok")
START = re.compile(r"^\[(\S+)\] (q[A-Za-z]\w*) START")
RANGE_D2 = {3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534, 7: 2.704, 8: 2.847, 9: 2.970}  # expected range of n normal values in units of sigma
T975 = {4: 2.776, 6: 2.447, 8: 2.306, 10: 2.228, 12: 2.179, 14: 2.145, 18: 2.101}
LANE_GIB, MIN_WALL_S = 12, 60.0
BOUNDS = (0.03, 0.04, 0.05, 0.06, 0.08, 0.10)
REPS = (3, 4, 5, 6, 7, 8, 10)
SEED, DRAWS = 20261127, 20000
MAX_PER_LEVEL = 3  # #195 is the smaller version: at most 6 runs of a cell (3 beside an idle lane, 3 beside a busy one)


def key(run_id):
    strict = run_id.endswith("_dstrict")
    base = run_id[: -len("_dstrict")] if strict else run_id
    m = re.match(r"(.*)_r\d+$", base)
    return (m.group(1), strict) if m else None


def gib(text):
    m = re.fullmatch(r"(\d+)g", (text or "").strip())
    return int(m.group(1)) if m else None


def walls_of(path):
    out, stage = {}, None
    with open(path, errors="replace", encoding="utf-8") as fh:
        for line in fh:
            m = START.match(line)
            if m:
                stage = m.group(2)
                continue
            m = CELL.match(line)
            if m and stage:
                k = key(m.group(1))
                if k:
                    out.setdefault((k, stage[1]), {})[m.group(1)] = float(m.group(2))  # a repetition run again keeps its last time
    return {k: list(v.values()) for k, v in out.items()}


def pass_rate(sigma, bound, n, shift, rng):
    """Share of simulated cells that pass: n idle-neighbour and n busy-neighbour runs, a solo reference of 3 runs, no other effect."""
    passed = 0
    t = T975[2 * n - 2] if 2 * n - 2 in T975 else 2.1
    for _ in range(DRAWS):
        solo = sorted(rng.gauss(0, sigma) for _ in range(3))[1]
        idle = [rng.gauss(shift, sigma) for _ in range(n)]
        busy = [rng.gauss(shift, sigma) for _ in range(n)]
        mi, mb = sum(idle) / n, sum(busy) / n
        ss = sum((x - mi) ** 2 for x in idle) + sum((x - mb) ** 2 for x in busy)
        half = t * math.sqrt(ss / (2 * n - 2) / n)
        if abs(math.exp(mi - solo) - 1) <= bound and half <= bound:
            passed += 1
    return passed / DRAWS


def main():
    rows_path, status_path = sys.argv[1], sys.argv[2]
    cap, small = {}, set()
    with open(rows_path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            k = key(r["run_id"])
            if k and r.get("rc") == "0" and gib(r.get("mem_cap")) is not None:
                cap[k] = max(cap.get(k, 0), gib(r["mem_cap"]))
                if r.get("scale") not in ("tpch10", "sf10", "deep10m", "e2_500k", "medium", "large"):
                    small.add(k)
    walls = walls_of(status_path)
    cells = [(k, letter, v) for (k, letter), v in walls.items() if k in small and len(v) >= 3]
    fit = [(k, letter, v) for k, letter, v in cells if cap[k] <= LANE_GIB]
    long_ = [(k, letter, v) for k, letter, v in fit if st.median(v) >= MIN_WALL_S]
    print(f"small-size solo cells with at least 3 wall times: {len(cells)}; of these with a cap of at most {LANE_GIB} GiB: {len(fit)}; "
          f"of those with a median wall of at least {MIN_WALL_S:.0f} s: {len(long_)}")
    for name, group in (("fit a lane", fit), (f"fit a lane and take {MIN_WALL_S:.0f} s or more", long_)):
        if not group:
            continue
        spreads = sorted((max(v) - min(v)) / st.median(v) for _, _, v in group)
        sig = sorted((max(v) - min(v)) / st.median(v) / RANGE_D2.get(min(len(v), 9), 2.970) for _, _, v in group)
        q = lambda a, p: a[min(len(a) - 1, int(math.ceil(p * len(a))) - 1)]
        print(f"[{name}] n={len(group)} spread (max-min)/median: p50 {q(spreads, .5):.4f} p75 {q(spreads, .75):.4f} p90 {q(spreads, .9):.4f}; "
              f"sigma estimate: p50 {q(sig, .5):.4f} p75 {q(sig, .75):.4f} p90 {q(sig, .9):.4f}")
        print(f"  solo wall hours of one repetition of these cells: {sum(st.median(v) for _, _, v in group) / 3600:.2f}")
    if not long_:
        return 1
    sig = sorted((max(v) - min(v)) / st.median(v) / RANGE_D2.get(min(len(v), 9), 2.970) for _, _, v in long_)
    sigma = sig[min(len(sig) - 1, int(math.ceil(0.75 * len(sig))) - 1)]
    rng = random.Random(SEED)
    print(f"rule: sigma = p75 of the cells of 60 s or more = {sigma:.4f}; draws {DRAWS}, seed {SEED}")
    print("bound  n  pass with no effect  pass with a true shift of twice the bound")
    table = []
    for b in BOUNDS:
        for n in REPS:
            if 2 * n - 2 not in T975:
                continue
            p0, p2 = pass_rate(sigma, b, n, 0.0, rng), pass_rate(sigma, b, n, math.log(1 + 2 * b), rng)
            table.append((b, n, p0, p2))
            print(f"{b:.2f}  {n:2d}  {p0:.3f}  {p2:.3f}")
    ok = [(b, n) for b, n, p0, p2 in table if p0 >= 0.80 and p2 <= 0.05 and n <= MAX_PER_LEVEL]
    if not ok:
        print(f"CHOSEN: no bound of the grid reaches 80 percent power with {MAX_PER_LEVEL} runs per level; #195 closes and the method is tested on the new host")
        return 0
    b = min(x[0] for x in ok)
    n = min(x[1] for x in ok if x[0] == b)
    p0, p2 = next((p0, p2) for bb, nn, p0, p2 in table if (bb, nn) == (b, n))
    print(f"CHOSEN: bound {b:.2f}, {n} runs per cell and neighbour level (idle, busy) = {2 * n} runs per cell; simulated pass {p0:.3f} with no effect, "
          f"{p2:.3f} with a true shift of {2 * b:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
