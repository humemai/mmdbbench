#!/usr/bin/env python3
"""cost.py: number of runs and hours of the pilot of mmdbbench#164, from the picked cells and the design. READ-ONLY.

Run:  uv run --no-project python -I cost.py --picks picks.json [--json-out cost.json]
Input: picks.json written by select_cells.py (per picked cell: median wall, min and max wall over its 26.11.1 runs, the median pre-cell gate wait),
       and humem-ops src/controlplane/worker/lanes/probes.py (DEFAULT_SECONDS of the probes that load the neighbour lanes).
Nothing is typed except the DESIGN constants below, which are the numbers of #164 and of PREREG.md section 3.

DESIGN (per picked target cell t, wall time w):
  solo, full width        SOLO_N before + SOLO_N after = 2 * SOLO_N runs of w, one at a time, nothing beside
  solo, two cpus          the same count, alone on two cpus, run time w * f   (f = lane-width factor, an ASSUMPTION: 1.0, 1.25, 1.5)
  anchors                 ANCHORS runs of w at full width (start, middle, end of the pilot)
  permuted                LEVELS neighbour levels (idle, compute, memory bandwidth, disk I/O) * REPS runs, on a compare lane, w * f each;
                          a block is three lanes: the target plus two neighbour streams of one level that are looped to cover the whole target run
  neighbour executions    per non-idle block, 2 * ceil(block time / probe box) executions of the probe of that level (cpu, membw, io)
Reading of "n=5 per target" in #164 (open point 1 of PREREG.md): A = 5 runs per target in all, B = 5 per target and neighbour level (the design above),
C = 6 per level (equal count on each of the 3 lane positions). Only B and C identify the model; A is priced for comparison.
Hours = sum of run times + per-run overhead (the median pre-cell gate wait of the 26.11.1 rows, plus START_S for a Worker start, an assumption).
Interval: low = every wall at its minimum and f = 1.0; high = every wall at its maximum and f = 1.5; central = medians and f = 1.25.
"""
import argparse
import json
import math
import os
import re

ap = argparse.ArgumentParser()
ap.add_argument("--picks", default="picks.json")
ap.add_argument("--probes-py", default=os.path.expanduser("~/repos/tae898/humem-ops/src/controlplane/worker/lanes/probes.py"))
ap.add_argument("--json-out")
a = ap.parse_args()

SOLO_N, ANCHORS, LEVELS = 3, 3, ("idle", "compute", "memory bandwidth", "disk I/O")
LEVEL_PROBE = {"compute": "cpu", "memory bandwidth": "membw", "disk I/O": "io"}
START_S = 30.0  # ASSUMED: Worker admission, container start and result write that the stage's cell time does not carry
FACTORS = {"low": 1.0, "central": 1.25, "high": 1.5}  # ASSUMED lane-width factors

picks = json.load(open(a.picks))
targets = [c for k in picks["classes"] for c in picks["picks"][k]]
if not targets:
    raise SystemExit("REFUSED: no picked cell")
m = re.search(r"DEFAULT_SECONDS\s*=\s*(\{[^}]*\})", open(a.probes_py).read())
box = {k: int(v) for k, v in re.findall(r'"(\w+)":\s*(\d+)', m.group(1))}


def runs_and_seconds(c, per_level, scen):
    w = {"low": c["wall_min_s"], "central": c["wall_s"], "high": c["wall_max_s"]}[scen]
    f = FACTORS[scen]
    g = (c["gate_s"] or 0.0) + START_S
    n_solo, n_anchor = 2 * SOLO_N, ANCHORS
    n_perm = per_level * len(LEVELS) if per_level else 5
    n_nbr = 0
    if per_level:
        for lv in LEVELS[1:]:
            n_nbr += per_level * 2 * math.ceil(w * f / box[LEVEL_PROBE[lv]])
    secs = (n_solo * w + n_solo * w * f + n_anchor * w + n_perm * w * f) + (2 * n_solo + n_anchor + n_perm) * g
    return 2 * n_solo + n_anchor + n_perm, n_nbr, secs


rows, out = [], {"targets": [c["cell"] for c in targets], "readings": {}}
print(f"picked cells: {len(targets)}   probe boxes read from {a.probes_py}: {box}")
print(f"design: solo {SOLO_N} before + {SOLO_N} after at two widths, {ANCHORS} anchors, neighbour levels {', '.join(LEVELS)}; "
      f"lane-width factor f low/central/high {FACTORS['low']}/{FACTORS['central']}/{FACTORS['high']} (ASSUMED), start overhead {START_S:.0f} s (ASSUMED)\n")
print(f"{'reading':<34} {'target runs':>11} {'neighbour runs':>14} {'hours low':>10} {'central':>8} {'high':>6}")
for name, per_level in (("A: 5 per target in all", 0), ("B: 5 per target and level", 5), ("C: 6 per target and level", 6)):
    res = {}
    for scen in FACTORS:
        tr = nr = 0
        secs = 0.0
        for c in targets:
            r, n, s = runs_and_seconds(c, per_level, scen)
            tr, nr, secs = tr + r, nr + n, secs + s
        res[scen] = (tr, nr, secs / 3600.0)
    out["readings"][name] = {s: {"target_runs": v[0], "neighbour_runs": v[1], "hours": round(v[2], 1)} for s, v in res.items()}
    print(f"{name:<34} {res['central'][0]:>11} {res['central'][1]:>14} {res['low'][2]:>10.1f} {res['central'][2]:>8.1f} {res['high'][2]:>6.1f}")

print("\nPer picked cell, reading B, central: runs and hours")
for c in targets:
    r, n, s = runs_and_seconds(c, 5, "central")
    print(f"  {c['cell']:<58} {c['arm']:<16} runs {r:>3}  neighbour runs {n:>4}  hours {s / 3600:>5.1f}   (median wall {c['wall_s']:.0f} s)")
blocks = 5 * len(LEVELS) * len(targets)
print(f"\nBlocks (reading B): {blocks} permuted blocks of three lanes; solo and anchor runs: {(2 * 2 * SOLO_N + ANCHORS) * len(targets)} sequential runs on the host")
out["blocks_B"] = blocks
if a.json_out:
    json.dump(out, open(a.json_out + ".new", "w"), indent=1)
    os.replace(a.json_out + ".new", a.json_out)
