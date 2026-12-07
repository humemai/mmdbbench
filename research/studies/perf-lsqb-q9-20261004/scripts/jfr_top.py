#!/usr/bin/env python3
"""Aggregate `jfr print --events jdk.ExecutionSample --stack-depth 64` text output.

    jfr_top.py PRINT.txt [N]  -> self-time and inclusive-time tables by frame (method, no line), share of samples,
                                 counting only samples taken on the query thread ("main").
"""
import collections
import re
import sys

path = sys.argv[1]
N = int(sys.argv[2]) if len(sys.argv) > 2 else 30
samples = []
cur = None
thread = None
for line in open(path):
    s = line.strip()
    if s.startswith("jdk.ExecutionSample"):
        cur, thread = [], None
    elif s.startswith("sampledThread"):
        thread = s
    elif cur is not None and s.startswith("stackTrace = ["):
        pass
    elif cur is not None and s == "]":
        pass
    elif cur is not None and s == "}":
        samples.append((thread, cur))
        cur = None
    elif cur is not None and ("line:" in s or s.endswith(")")) and not s.startswith(("startTime", "state", "sampledThread")):
        m = re.match(r"(.*?)\(", s)
        if m:
            cur.append(m.group(1))
main = [st for th, st in samples if th and '"main"' in th]
tot = len(main)
print(f"samples {len(samples)}, on main {tot}")
selfc = collections.Counter(st[0] for st in main if st)
incl = collections.Counter()
for st in main:
    for fr in set(st):
        incl[fr] += 1
print("\nSELF (top frame)")
for fr, c in selfc.most_common(N):
    print(f"{100 * c / tot:6.1f}%  {fr}")
print("\nINCLUSIVE (frame anywhere in the 64-frame stack)")
for fr, c in incl.most_common(N + 20):
    print(f"{100 * c / tot:6.1f}%  {fr}")
