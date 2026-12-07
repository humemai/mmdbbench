#!/usr/bin/env python3
"""GC totals from one run log. Native image Serial (-XX:+PrintGC -XX:+VerboseGC) or HotSpot Serial (-Xlog:gc,gc+age=trace,gc+heap=debug).
Prints JSON: young/full counts, pause ms, allocated GB (sum of heap-before minus the previous heap-after, i.e. what the program allocated between pauses),
copied GB (young only: survivor-after + bytes promoted = what lived through the collection). usage: gcparse.py LOG"""
import json, re, sys
txt = open(sys.argv[1], errors="replace").read()
ev = {}  # n -> dict
# native: [12.3s] GC(3) Pause Incremental GC (cause) 100.00M->20.00M 5.0ms   +   "   Eden: a->b", "   Survivor: a->b", "   Old: a->b"
for m in re.finditer(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \(.+?\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms", txt):
    ev[int(m.group(2))] = dict(kind="young" if m.group(3) == "Incremental" else "full", b=float(m.group(4)), a=float(m.group(5)), ms=float(m.group(6)))
for m in re.finditer(r"\[(\d+\.\d+)s\] GC\((\d+)\)   (Eden|Survivor|Old): (\d+\.\d+)M->(\d+\.\d+)M", txt):
    e = ev.get(int(m.group(2)))
    if e is not None: e[m.group(3)] = (float(m.group(4)), float(m.group(5)))
# hotspot serial
for m in re.finditer(r"GC\((\d+)\) Pause (Young|Full) \(.+?\) (\d+)([MK])->(\d+)([MK])\(\d+[MK]\) (\d+\.\d+)ms", txt):
    f = lambda v, u: float(v) / (1024 if u == "K" else 1)
    ev[int(m.group(1))] = dict(kind="young" if m.group(2) == "Young" else "full", b=f(m.group(3), m.group(4)), a=f(m.group(5), m.group(6)), ms=float(m.group(7)))
for m in re.finditer(r"GC\((\d+)\) DefNew: .*? From: (\d+)K\(\d+K\)->(\d+)K", txt):
    e = ev.get(int(m.group(1)))
    if e is not None: e["Survivor"] = (int(m.group(2)) / 1024, int(m.group(3)) / 1024)
for m in re.finditer(r"GC\((\d+)\) Tenured: (\d+)K\(\d+K\)->(\d+)K", txt):
    e = ev.get(int(m.group(1)))
    if e is not None: e["Old"] = (int(m.group(2)) / 1024, int(m.group(3)) / 1024)
alloc = 0.0; copied = 0.0; prev_after = 0.0; young = full = 0; ms = 0.0; yms = 0.0
for n in sorted(ev):
    e = ev[n]; alloc += max(0.0, e["b"] - prev_after); prev_after = e["a"]; ms += e["ms"]
    if e["kind"] == "young":
        young += 1; yms += e["ms"]
        if "Survivor" in e and "Old" in e: copied += e["Survivor"][1] + max(0.0, e["Old"][1] - e["Old"][0])
    else: full += 1
print(json.dumps(dict(gcs=len(ev), young=young, full=full, pause_ms=round(ms), young_ms=round(yms), alloc_gb=round(alloc / 1024, 2), copied_gb=round(copied / 1024, 2))))
