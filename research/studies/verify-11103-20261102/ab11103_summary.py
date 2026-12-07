#!/usr/bin/env python3
"""ab11103_summary.py OUT: summarises ab11103.sh's OUT/rounds.tsv (dim, round, arm, p50_us, mean_us, p95_us, p99_us, t0, t1).
Arms: A = pre-#11006 (c92aafe785), B = PR base (bc35db341d), C = PR head. Per dimension: median over rounds of p50 and mean per arm; per pair (B/A, C/A, C/B) the per-round
ratio of p50 and mean: median, min, max, rounds above 1. Untimed (no ab.py noise screen): an indication, not a timed claim. Exit 1 when a dimension lacks an arm or the arms
have different round counts."""
import os
import statistics
import sys

out = sys.argv[1]
rows = [ln.rstrip("\n").split("\t") for ln in open(os.path.join(out, "rounds.tsv")) if ln.strip()]
by = {}
for r in rows:
    by.setdefault(int(r[0]), {}).setdefault(r[2], {})[int(r[1])] = {"p50": float(r[3]), "mean": float(r[4]), "p99": float(r[6])}
names = {"A": "pre-#11006", "B": "PR base", "C": "PR head"}
print(open(os.path.join(out, "info.txt")).read().strip())
rc = 0
for d, arms in sorted(by.items(), reverse=True):
    counts = {a: len(arms.get(a, {})) for a in "ABC"}
    print(f"\n== dim {d}: rounds per arm: " + ", ".join(f"{a} {n}" for a, n in counts.items()))
    if len(set(counts.values())) != 1 or 0 in counts.values():
        print("ERROR: arms have different round counts or an arm is missing")
        rc = 1
        continue
    print("arm  median p50 us  median mean us  median p99 us")
    for a in "ABC":
        v = arms[a].values()
        print(f"{a}    {statistics.median(x['p50'] for x in v):12.1f}  {statistics.median(x['mean'] for x in v):14.1f}  {statistics.median(x['p99'] for x in v):13.1f}  {names[a]}")
    print("pair  metric  per-round ratio: median, min, max, rounds above 1")
    for x, y in (("B", "A"), ("C", "A"), ("C", "B")):
        common = sorted(set(arms[x]) & set(arms[y]))
        for m in ("p50", "mean"):
            rs = [arms[x][k][m] / arms[y][k][m] for k in common]
            print(f"{x}/{y}   {m:5}   {statistics.median(rs):.3f}, {min(rs):.3f}, {max(rs):.3f}, {sum(q > 1 for q in rs)} of {len(rs)}")
sys.exit(rc)
