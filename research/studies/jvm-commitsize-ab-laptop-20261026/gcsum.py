#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-commitsize-ab-laptop study is finished (copy of ../native-commitsize-ab-laptop-20261025/gcsum.py with the G1 copied figure added). gcsum.py LOG WALL_S: read one untimed GC log and print one JSON line: young/full collections, pause seconds, max pause ms, GC share of the process wall seconds (pause total / wall),
eden proxy (MB allocated between two collections = used before GC n - used after GC n-1, mean and max over young collections), and for native runs with -XX:+VerboseGC the copied bytes (sum over young GCs of Survivor after + (Old after - Old before)).
Native (-XX:+PrintGC): `[12.3s] GC(4) Pause Incremental|Full GC (cause) 2048.51M->29.63M 12.895ms`; spaces (VerboseGC): `[t s] GC(n)   Eden|Survivor|Old|Free: a->b`.
JVM G1 (-Xlog:gc=info,gc+plab=debug:file=...; the level and tag columns are space-padded: `[12.3s][info ][gc   ] GC(4) Pause Young (Normal) (G1 Evacuation Pause) 215M->37M(512M) 8.123ms`); also Full/Remark/Cleanup pauses (counted as `other`).
G1 copied bytes = G1's own evacuation statistics, per young pause GC(n): `[debug][gc,plab ] GC(n) Young|Old PLAB allocation: allocated: aB, wasted: wB, unused: uB, used: xB, ...` and `GC(n) Young|Old other allocation: ... direct allocated: dB, ...`;
copied = sum over the young pauses of (Young used + Young direct + Old used + Old direct), i.e. the bytes the evacuation copied to survivor and old regions (the same quantity as the native Survivor-after + Old-growth, measured by another instrument: compare arm to arm only).
The logs share stdout with the Java loggers, so the lines are found by regex."""
import json, re, sys
t = open(sys.argv[1], errors="replace").read(); wall = float(sys.argv[2])
NAT = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\) Pause (Incremental|Full) GC \((.+?)\) (\d+\.\d+)M->(\d+\.\d+)M (\d+\.\d+)ms")
G1 = re.compile(r"\[(\d+\.\d+)s\]\[info\s*\]\[gc\s*\] GC\((\d+)\) Pause (Young|Full|Remark|Cleanup)\b[^\n]*? (\d+)M->(\d+)M\((\d+)M\) (\d+\.\d+)ms")
SP = re.compile(r"\[(\d+\.\d+)s\] GC\((\d+)\)   (Eden|Survivor|Old|Free): (\d+\.\d+)M->(\d+\.\d+)M")
g = {}  # n -> (kind, before, after, ms)
for m in NAT.finditer(t): g[int(m.group(2))] = ("young" if m.group(3) == "Incremental" else "full", float(m.group(5)), float(m.group(6)), float(m.group(7)))
kind = "native"
if not g:
    kind = "g1"
    for m in G1.finditer(t): g[int(m.group(2))] = ({"Young": "young", "Full": "full"}.get(m.group(3), "other"), float(m.group(4)), float(m.group(5)), float(m.group(7)))
PL = re.compile(r"\[debug\s*\]\[gc,plab\s*\] GC\((\d+)\) (Young|Old) PLAB allocation: allocated: (\d+)B, wasted: (\d+)B, unused: (\d+)B, used: (\d+)B")
DI = re.compile(r"\[debug\s*\]\[gc,plab\s*\] GC\((\d+)\) (Young|Old) other allocation: .*?direct allocated: (\d+)B")
ys = [(n, v) for n, v in sorted(g.items()) if v[0] == "young"]; fs = [v for v in g.values() if v[0] == "full"]; os_ = [v for v in g.values() if v[0] == "other"]
eden = []
for n, v in ys:
    p = g.get(n - 1)
    if p is not None: eden.append(v[1] - p[2])
copied = None
if kind == "native":
    sp = {}
    for m in SP.finditer(t): sp[(int(m.group(2)), m.group(3))] = (float(m.group(4)), float(m.group(5)))
    if any(k[1] == "Survivor" for k in sp):
        copied = 0.0
        for n, v in ys:
            s, o = sp.get((n, "Survivor")), sp.get((n, "Old"))
            if s and o: copied += s[1] + (o[1] - o[0])
if kind == "g1":
    cp = {}
    for m in PL.finditer(t): cp[int(m.group(1))] = cp.get(int(m.group(1)), 0) + int(m.group(6)); cp.setdefault(("p", int(m.group(1))), 0); cp[("p", int(m.group(1)))] += 1
    for m in DI.finditer(t): cp[int(m.group(1))] = cp.get(int(m.group(1)), 0) + int(m.group(3))
    if any(isinstance(k, tuple) for k in cp) and any(("p", n) in cp for n, _ in ys): copied = sum(cp.get(n, 0) for n, _ in ys) / 1048576.0
tot = sum(v[3] for v in g.values()) / 1000
print(json.dumps({"kind": kind, "young_gcs": len(ys), "full_gcs": len(fs), "other_pauses": len(os_), "young_s": round(sum(v[3] for _, v in ys) / 1000, 3), "full_s": round(sum(v[3] for v in fs) / 1000, 3),
                  "gc_s": round(tot, 3), "max_pause_ms": max([v[3] for v in g.values()], default=0), "wall_s": wall, "gc_share": round(tot / wall, 4) if wall else None,
                  "eden_mean_mb": round(sum(eden) / len(eden), 1) if eden else None, "eden_max_mb": round(max(eden), 1) if eden else None, "copied_mb": round(copied, 1) if copied is not None else None}))
