#!/usr/bin/env python3
"""Diff two `GC.class_histogram -all` files: bytes per class that appeared between them. With MaxTenuringThreshold=0 everything alive at a young GC is in tenured, so
(histogram at phase end) - (histogram at phase begin) = bytes of the objects that survived at least one young GC in that phase (dead ones included, no full GC ran).
usage: hist_diff.py DIR BEGIN END [TOP]"""
import re, sys
d, a, b = sys.argv[1:4]; top = int(sys.argv[4]) if len(sys.argv) > 4 else 12
def rd(n):
    r = {}
    for l in open(f"{d}/hist-{n}.txt"):
        m = re.match(r"\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)", l)
        if m: r[m.group(3)] = (int(m.group(1)), int(m.group(2)))
    return r
A, B = rd(a), rd(b)
diff = {k: (v[0] - A.get(k, (0, 0))[0], v[1] - A.get(k, (0, 0))[1]) for k, v in B.items()}
tot = sum(v[1] for v in diff.values())
print(f"{a} -> {b}: {tot/2**20:.0f} MB net new in heap")
print("| class | count | MB | % | avg B |\n|---|---|---|---|---|")
for k, v in sorted(diff.items(), key=lambda kv: -kv[1][1])[:top]:
    print(f"| {k.split(' ')[0]} | {v[0]} | {v[1]/2**20:.1f} | {100*v[1]/tot:.1f} | {v[1]//max(1,v[0])} |")
