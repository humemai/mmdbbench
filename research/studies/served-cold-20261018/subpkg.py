#!/usr/bin/env python3
"""Classes loaded in the first-request window of a q-mode start, by sub-package (depth 4) and by 25ms timeline. Usage: subpkg.py <runs>/<cell>-0 <runs>/<cell>.jsonl"""
import sys, json, collections
rd, jl = sys.argv[1], sys.argv[2]
r = json.loads(open(jl).readlines()[-1]); f = r["reqs"][0][1]
w0, w1 = int(f["wall0"]*1000)-1, int(f["wall1"]*1000)+1
L = [(int(a), b) for a, b in (l.split() for l in open(rd + "/window.txt")) if w0 <= int(a) <= w1]
c = collections.Counter();
for t, n in L:
    p = n.split("$")[0].split("."); c[".".join(p[:5] if p[:2]==["com","arcadedb"] else p[:3])] += 1
tot = len(L); print("total", tot, "window ms", w1-w0)
for k, v in c.most_common(25): print(f"{v:5d} {100*v/tot:4.0f}% {k}")
