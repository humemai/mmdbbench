#!/usr/bin/env python3
"""ab1536_summary.py OUT: summarises ab1536.sh's OUT/rounds.tsv (round, arm, p50_us, mean_us, p95_us, p99_us, t0, t1).
Per arm: median over rounds of p50 and mean. Per pair of arms (B/A, C/A, C/B): the per-round ratio of p50 and of mean, median, min, max,
and in how many rounds the ratio is above 1. Untimed (measurement lane, no ab.py noise screen): an indication, not a timed claim."""
import os, statistics, sys

out = sys.argv[1]
rows = [l.rstrip("\n").split("\t") for l in open(os.path.join(out, "rounds.tsv")) if l.strip()]
by = {}
for r in rows:
    by.setdefault(r[1], {})[int(r[0])] = {"p50": float(r[2]), "mean": float(r[3]), "p95": float(r[4]), "p99": float(r[5])}
names = {"A": "parent", "B": "merge", "C": "merge, searchCacheSize=131072"}
print(open(os.path.join(out, "info.txt")).read().strip())
print("rounds per arm: " + ", ".join(f"{a} {len(by.get(a, {}))}" for a in "ABC"))
print("\narm  median p50 us  median mean us  median p99 us  (over rounds)")
for a in "ABC":
    v = by.get(a, {}).values()
    if v:
        print(f"{a}    {statistics.median(x['p50'] for x in v):12.1f}  {statistics.median(x['mean'] for x in v):14.1f}  {statistics.median(x['p99'] for x in v):13.1f}  {names[a]}")
print("\npair  metric  per-round ratio: median, min, max, rounds above 1")
for x, y in (("B", "A"), ("C", "A"), ("C", "B")):
    common = sorted(set(by.get(x, {})) & set(by.get(y, {})))
    for m in ("p50", "mean"):
        rs = [by[x][k][m] / by[y][k][m] for k in common]
        if rs:
            print(f"{x}/{y}   {m:5}   {statistics.median(rs):.3f}, {min(rs):.3f}, {max(rs):.3f}, {sum(r > 1 for r in rs)} of {len(rs)}")
