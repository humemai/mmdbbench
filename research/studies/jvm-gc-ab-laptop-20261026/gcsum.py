#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-gc-ab-laptop study is finished. gcsum.py LOG WALL_S: read one untimed unified JVM log (-Xlog:gc=info,safepoint=info:file=...) and print one JSON line, the same way for G1, Parallel, Shenandoah and ZGC:
every GC pause = a safepoint whose VM operation is a collector operation (G1*, Parallel*, Shenandoah*, Z<Upper>*, CollectFor*, GenCollect*); its pause time is the safepoint's `Total` (reaching the safepoint + at safepoint). Fields: pauses, pause_total_s,
pause_p50_ms, pause_p99_ms (value at ceil(0.99 n) of the sorted pauses), pause_max_ms, gc_share (pause total / process wall seconds), other_sp (non-GC safepoints, count and seconds), explicit_gcs (System.gc() requests: distinct GC ids whose cause is System.gc(), plus Shenandoah's `Trigger ... (System.gc())` lines; JPype ties
Python's garbage collector to System.gc(), so every arm has them), gc_ids (distinct GC ids in the log), ops (the five most frequent GC operations: shows the classifier saw the right ones). Concurrent GC work (Shenandoah, ZGC) is NOT in the pauses: see proc_cpu_s."""
import json, math, re, sys
t = open(sys.argv[1], errors="replace").read(); wall = float(sys.argv[2])
SP = re.compile(r'\[(\d+\.\d+)s\]\[info\s*\]\[safepoint\s*\] Safepoint "([^"]+)".*?At safepoint: (\d+) ns, (?:Leaving safepoint: \d+ ns, )?Total: (\d+) ns')
GCOP = re.compile(r"^(G1|Parallel|Shenandoah|Z[A-Z]|CollectFor|GenCollect|VM_GC|GC_)")
pa, ops, oth = [], {}, []
for m in SP.finditer(t):
    name, tot = m.group(2), int(m.group(4)) / 1e6
    if GCOP.match(name): pa.append(tot); ops[name] = ops.get(name, 0) + 1
    else: oth.append(tot)
pa.sort()
def pct(v, q): return round(v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))], 3) if v else None
ids = {int(m.group(1)) for m in re.finditer(r"\bGC\((\d+)\)", t)}
exp = {int(m.group(1)) for m in re.finditer(r"\bGC\((\d+)\)[^\n]*\(System\.gc\(\)\)", t)}
n_exp = len(exp) + len(re.findall(r"\] Trigger[^\n]*\(System\.gc\(\)\)", t))   # Shenandoah logs the request as `Trigger (Global): GC request (System.gc())` without a GC id
tot = sum(pa) / 1000
print(json.dumps({"pauses": len(pa), "pause_total_s": round(tot, 3), "pause_p50_ms": pct(pa, 0.5), "pause_p99_ms": pct(pa, 0.99), "pause_max_ms": round(pa[-1], 3) if pa else None,
                  "gc_share": round(tot / wall, 4) if wall else None, "other_sp": len(oth), "other_sp_s": round(sum(oth) / 1000, 3), "explicit_gcs": n_exp, "gc_ids": len(ids), "wall_s": wall,
                  "ops": dict(sorted(ops.items(), key=lambda kv: -kv[1])[:5])}))
