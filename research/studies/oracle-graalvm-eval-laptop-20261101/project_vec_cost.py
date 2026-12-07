#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. project_vec_cost.py [DRYDIR] [ARMS] [UNITS] [ROUNDS]: projects the timed cost of the
vec line from MEASURED rows (2026-11-02, after the release-x dry run showed R and O about 27x slower than A on vec128 at toy size; the
README model had assumed every arm as fast as A).

Basis: the full-size per-unit time of the Highway native arm H of ../vector-wheels-ab-laptop-20261026/ab/ab (median of its 15 runs per
unit; the figure the README model used). Scale: each arm's toy time over A's toy time per unit, from DRYDIR/ab/*.meta (default
dry-x-vec). Assumption (stated in the output): the toy ratio holds at full size. Per round = sum over arms and units + 30 s of gate and
cool-down per run (README convention). Prints rounds 0..12, with the +2 top-up, and at the cap (round 20)."""
import glob
import json
import os
import statistics
import sys

H = os.path.dirname(os.path.abspath(__file__))
dry = os.path.join(H, sys.argv[1] if len(sys.argv) > 1 else "dry-x-vec", "ab")
units = (sys.argv[3] if len(sys.argv) > 3 else "vec128,vec768,vec1536").split(",")
rounds = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "13,15,21").split(",")]   # 13 = rounds 0..12, 15 = +2 top-up, 21 = cap


def times(d, unit, arm):
    out = []
    for f in glob.glob(os.path.join(d, f"{unit}.{arm}.*.meta")):
        m = json.load(open(f))
        out.append(m["t1"] - m["t0"])
    return out


basis_dir = os.path.join(H, "..", "vector-wheels-ab-laptop-20261026", "ab", "ab")
basis = {}
for u in units:
    t = times(basis_dir, u, "H")
    if not t:
        sys.exit(f"no basis rows for {u} in {basis_dir}")
    basis[u] = statistics.median(t)
toy_arms = sorted({os.path.basename(f).split(".")[1] for f in glob.glob(os.path.join(dry, "*.meta"))})
arms = sys.argv[2] if len(sys.argv) > 2 else "".join(toy_arms)
print("basis (full size, arm H of vector-wheels, median of 15): " +", ".join(f"{u} {basis[u]:.0f} s" for u in units))
print(f"toy rows from {os.path.relpath(dry, H)}; arms projected: {arms}")
print(f"{'unit':8} " + " ".join(f"{a:>12}" for a in arms))
per_round, missing = 0.0, []
for u in units:
    ta = times(dry, u, "A")
    cells = []
    for a in arms:
        t = times(dry, u, a)
        if not ta or not t:
            cells.append("no toy row"); missing.append(f"{u}.{a}"); continue
        r = statistics.mean(t) / statistics.mean(ta)
        full = basis[u] * r
        per_round += full + 30
        cells.append(f"{r:5.1f}x {full / 60:4.0f}m")
    print(f"{u:8} " + " ".join(f"{c:>12}" for c in cells))
print(f"units {','.join(units)}; per round {per_round / 3600:.2f} h (ratio x basis, + 30 s per run); "
      + "; ".join(f"{n} rounds: {n * per_round / 3600:.1f} h" for n in rounds))
print("assumption: the toy-size ratio arm/A holds at full size (projection, not a measurement)")
if missing:
    print("INCOMPLETE: no toy rows for " + ", ".join(missing) + " (those cells are left out of the sums)")
    sys.exit(2)
