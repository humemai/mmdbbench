#!/usr/bin/env python3
"""compare_recheck.py (2026-11-04): verdict per figure in ab/ab.txt (2026-10-23, backs datastax/jvector#771) against
ab-recheck-20261026/ab.txt (strict OTHER-BENCH rule era rerun); prints each figure's two medians, CIs and verdicts and flags a direction change."""
import re
import sys


def read(p):
    out = {}
    for blk in re.split(r"^== ", open(p).read(), flags=re.M)[1:]:
        name = blk.split("\n", 1)[0].strip()
        m = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", blk)
        v = re.search(r"VERDICT: (.*)", blk)
        n = re.search(r"clean pairs (\d+)", blk)
        if m and v:
            out[name] = (float(m.group(1)), float(m.group(2)), float(m.group(3)), v.group(1).strip(), int(n.group(1)) if n else 0)
    return out


def side(lo, hi):
    return "worse" if lo > 1 else "better" if hi < 1 else "none"


a, b = read("ab/ab.txt"), read("ab-recheck-20261026/ab.txt")
flips = 0
for k in sorted(set(a) | set(b)):
    if k not in a or k not in b:
        print(f"{k}: only in {'ab' if k in a else 'recheck'}")
        continue
    sa, sb = side(a[k][1], a[k][2]), side(b[k][1], b[k][2])
    flag = "SAME" if sa == sb else "CHANGED"
    flips += sa != sb
    print(f"{flag} {k}: ab {a[k][0]:.3f} [{a[k][1]:.3f}, {a[k][2]:.3f}] n={a[k][4]} ({sa}) | recheck {b[k][0]:.3f} [{b[k][1]:.3f}, {b[k][2]:.3f}] n={b[k][4]} ({sb})")
print(f"figures compared {len(set(a) & set(b))}, direction changed {flips}")
sys.exit(0)
