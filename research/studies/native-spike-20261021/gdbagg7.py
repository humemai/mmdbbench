#!/usr/bin/env python3
"""Aggregate gdbprof7.sh output: per sample, every thread whose stack mentions GraphIndexBuilder.addGraphNode counts once; prints the top frame (self)
and the share of samples in which a method appears among the top 10 frames (inclusive, bounded by the bt depth)."""
import re, sys, collections
text = open(sys.argv[1], errors="replace").read()
threads = re.split(r"\n(?=Thread \d+ )", text)
self_c, incl_c = collections.Counter(), collections.Counter()
n = 0
def name(line):
    m = re.match(r"#\d+\s+(?:0x[0-9a-f]+ in )?(.+?)(?: \(| at |$)", line)
    return m.group(1).strip() if m else line.strip()
for t in threads:
    lines = [l for l in t.splitlines() if l.startswith("#")]
    if not lines or not any("addGraphNode" in l or "searchOneLayer" in l for l in lines):
        continue
    n += 1
    self_c[name(lines[0])] += 1
    for f in {name(l) for l in lines}:
        incl_c[f] += 1
print("build-thread stacks:", n)
print("--- self (top frame)"); [print(f"{c:5d} {100*c/max(n,1):5.1f}%  {f}") for f, c in self_c.most_common(25)]
print("--- inclusive (top 10 frames)"); [print(f"{c:5d} {100*c/max(n,1):5.1f}%  {f}") for f, c in incl_c.most_common(30)]
