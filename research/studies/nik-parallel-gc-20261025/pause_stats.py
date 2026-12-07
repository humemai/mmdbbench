#!/usr/bin/env python3
"""pause_stats.py LOG: pause-length distribution of a native-image Serial or Parallel GC log (-XX:+PrintGC -XX:+VerboseGC), same line format as gc_parse.py N
('[1.234s] GC(3) Pause Incremental GC (CollectOnAllocation) 123.4M->45.6M 7.89ms'). Prints per kind: count, median, p95, max pause in ms and total seconds, then the
worker-thread count line of the Parallel GC ('[Number of ParallelGC threads: N]', verbose GC only; n/a for Serial)."""
import re, statistics as st, sys
txt = open(sys.argv[1], errors="replace").read()
P = re.compile(r"\[\d+\.\d+s\] GC\(\d+\) Pause (Incremental|Full) GC \(.+?\) \d+\.\d+M->\d+\.\d+M (\d+\.\d+)ms")
d = {"Incremental": [], "Full": []}
for m in P.finditer(txt): d[m.group(1)].append(float(m.group(2)))
for k, v in d.items():
    if v:
        v.sort(); print(f"pause_{k.lower()}_ms n {len(v)} median {st.median(v):.1f} p95 {v[min(len(v) - 1, int(0.95 * len(v)))]:.1f} max {v[-1]:.1f} total_s {sum(v) / 1000:.1f}")
m = re.search(r"\[Number of ParallelGC threads: (\d+)\]", txt)
print("parallel_gc_threads", m.group(1) if m else "n/a")
