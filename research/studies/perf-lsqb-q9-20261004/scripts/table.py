#!/usr/bin/env python3
"""Pool the record passes per (arm, phase, variant): median of all timed runs across the passes, the passes' own
medians as the spread, and the key ratios. Inputs are LsqbQ9 outputs; the arm is the build in each file's header.

    table.py out/recA1-*-j25.txt out/recA2-*-j25.txt
"""
import re
import statistics
import sys
from collections import defaultdict

runs = defaultdict(list)       # (arm, phase, variant) -> all timed runs
passes = defaultdict(list)     # (arm, phase, variant) -> per-pass medians
colds = defaultdict(list)
for path in sys.argv[1:]:
    txt = open(path).read()
    arm = re.search(r"build (\w{10})", txt).group(1)
    per = defaultdict(list)
    for m in re.finditer(r"^RESULT (\w+) (\S+)\s+(cold|run\d+)\s+([\d.]+) s answer", txt, re.M):
        k = (arm, m.group(1), m.group(2))
        if m.group(3) == "cold":
            colds[k].append(float(m.group(4)))
        else:
            per[k].append(float(m.group(4)))
    for k, v in per.items():
        runs[k] += v
        passes[k].append(statistics.median(v))


def med(arm, phase, v):
    r = runs.get((arm, phase, v))
    return statistics.median(r) if r else None


arms = sorted({k[0] for k in runs})
phases = ["nogav", "lanegav", "allgav"]
variants = sorted({k[2] for k in runs}, key=lambda x: (x[:2], x))
for arm in arms:
    print(f"\n#### build {arm}: median of all timed runs (n), the passes' medians in brackets, seconds")
    print("| variant | " + " | ".join(phases) + " |")
    print("|---|" + "---|" * len(phases))
    for v in variants:
        cells = []
        for ph in phases:
            k = (arm, ph, v)
            if k in runs:
                cells.append(f"{med(*k):.4f} ({len(runs[k])}) [{', '.join(f'{x:.4f}' for x in passes[k])}]")
            elif k in colds:
                cells.append(f"cold {min(colds[k]):.3f}")
            else:
                cells.append("-")
        print(f"| {v} | " + " | ".join(cells) + " |")
    print("\nratios (median / median):")
    for ph in phases:
        a, b, f, r = med(arm, ph, "cy_lane"), med(arm, ph, "cy_lsqb"), med(arm, ph, "java_floor"), med(arm, ph, "java_rows")
        if a and b and f:
            print(f"- {ph}: lane/LSQB text {a / b:.0f}x, lane/floor {a / f:.0f}x, LSQB text/floor {b / f:.2f}, "
                  f"lane/row-wise loop {a / r:.1f}x" + (f", q6 lane/LSQB {med(arm, ph, 'q6_lane') / med(arm, ph, 'q6_lsqb'):.0f}x" if med(arm, ph, 'q6_lsqb') else ""))
if len(arms) == 2:
    print("\npin vs main (first arm / second arm), lane text:")
    for ph in phases:
        x, y = med(arms[0], ph, "cy_lane"), med(arms[1], ph, "cy_lane")
        if x and y:
            print(f"- {ph}: {arms[0]} {x:.2f} s, {arms[1]} {y:.2f} s, ratio {x / y:.2f}")
