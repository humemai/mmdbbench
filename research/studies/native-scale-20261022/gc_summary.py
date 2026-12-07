#!/usr/bin/env python3
"""GC pause parser shared by the laptop probe and the mini study. Both runtimes print unified-logging style pause lines:
  native (-XX:+PrintGC, stdout):  [3.423s] GC(16) Pause Incremental GC (Collect on allocation) 196.26M->134.76M 15.206ms
  JVM (-Xlog:gc*:file=..):        [2026-..][6.917s] GC(40) Pause Young (Prepare Mixed) (G1 Evacuation Pause) 457M->168M(524M) 22.554ms
Only stop-the-world pauses ("Pause ..." lines that end in ms) count; G1's concurrent phases are not pauses. Timestamps are seconds since the runtime started,
which is within about a second of the process start the driver's phase clock uses (negligible against phases that run minutes)."""
import re

PAUSE = re.compile(r"\[(\d+\.\d+)s\]\s+GC\(\d+\)\s+Pause (.+?)\s+(?:\d+(?:\.\d+)?[KMGB]->\d+(?:\.\d+)?[KMGB](?:\(\d+(?:\.\d+)?[KMGB]\))?\s+)?(\d+(?:\.\d+)?)ms\s*$")

def pauses(path):
    out = []
    for line in open(path, errors="replace"):
        m = PAUSE.search(line.rstrip("\n"))
        if m: out.append((float(m.group(1)), m.group(2), float(m.group(3))))
    return out

def pct(xs, q):
    if not xs: return 0.0
    xs = sorted(xs); i = min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))
    return xs[i]

def stats(ps):
    ms = [p[2] for p in ps]
    full = [p[2] for p in ps if "Full" in p[1]]
    return {"n": len(ms), "total_s": round(sum(ms) / 1000, 3), "max_ms": round(max(ms), 1) if ms else 0, "p50_ms": round(pct(ms, .5), 1),
            "p99_ms": round(pct(ms, .99), 1), "full_n": len(full), "full_max_ms": round(max(full), 1) if full else 0}

def summarize(path, phases=None, shift=0.0):
    """phases: {name: {"start_s":..,"end_s":..}} from the driver; shift added to pause timestamps (default 0)."""
    ps = pauses(path); res = {"all": stats(ps)}
    for name, ph in (phases or {}).items():
        sel = [p for p in ps if ph["start_s"] <= p[0] + shift <= ph["end_s"] + 0.5]
        res[name] = stats(sel)
    return res

if __name__ == "__main__":
    import json, sys
    print(json.dumps(summarize(sys.argv[1]), indent=1))
