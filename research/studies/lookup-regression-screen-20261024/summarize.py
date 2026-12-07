#!/usr/bin/env python3
"""UNTIMED SCREEN, not a finding. Per sha (topological order of shas.txt): the median over runs 1..N of the SQL p50 (us), SQL total (ms),
Cypher p50 (us) and Cypher total (ms), with the ratio to the first sha (e5040d0339). Run 0 is the smoke run and is left out.
usage: summarize.py [outdir]"""
import re, statistics, sys
from pathlib import Path

H = Path(__file__).resolve().parent
out = Path(sys.argv[1]) if len(sys.argv) > 1 else H / "out"
FIG = [("SQL p50 us", r"^RESULT SQL point lookup by indexed id p50 ([\d.]+) us"),
       ("SQL tot ms", r"^RESULT SQL point lookup by indexed id, total of 3000 ([\d.]+) ms"),
       ("Cyp p50 us", r"^RESULT Cypher point lookup by indexed id p50 ([\d.]+) us"),
       ("Cyp tot ms", r"^RESULT Cypher point lookup by indexed id, total of 3000 ([\d.]+) ms")]
rows = [l.split() for l in (H / "shas.txt").read_text().splitlines() if l and not l.startswith("#")]
data = {}
for _, sha, *_ in rows:
    vals = [[] for _ in FIG]
    for f in sorted(out.glob(f"{sha}.[1-9]*.txt")):
        t = f.read_text()
        for i, (_, rx) in enumerate(FIG):
            m = re.search(rx, t, re.M)
            if m:
                vals[i].append(float(m.group(1)))
    data[sha] = vals
base = rows[0][1]
bm = [statistics.median(v) if v else None for v in data[base]]
print("UNTIMED SCREEN, not a finding. Median over runs 1..N per sha; ratio = to", base)
print(f"{'pos':>4} {'sha':<11}{'n':>2} " + " ".join(f"{n:>12} {'ratio':>6}" for n, _ in FIG) + "  spread(SQL p50 min-max)")
for pos, sha, *_ in rows:
    cells, vs = [], data[sha]
    for i in range(len(FIG)):
        if vs[i]:
            m = statistics.median(vs[i]); cells.append(f"{m:12.3f} {m / bm[i]:6.3f}" if bm[i] else f"{m:12.3f} {'-':>6}")
        else:
            cells.append(f"{'-':>12} {'-':>6}")
    sp = f"{min(vs[0]):.0f}-{max(vs[0]):.0f}" if vs[0] else "-"
    print(f"{pos:>4} {sha:<11}{len(vs[0]):>2} " + " ".join(cells) + f"  {sp}")
