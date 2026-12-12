#!/usr/bin/env python3
"""mem_guard.py ROWS.jsonl [--near 0.9]: list ArcadeDB rows that were OOM-killed or came within 10% of their memory cap (2026-10-08).

Why: the 26.10.1 wheel's insert_many held its whole input three times (#294) and the ts1000 embedded document cell hit the 32 GB
cap. A cross-pin comparison of small-tier peaks cannot catch that class reliably: on 26.10.1 the JVM commits its whole heap at
start (initial = max) while October grew it lazily, and at ts100 the leak sat inside the committed heap. The guard for the leak
itself is the bindings test (TestInsertManyStreams, PR #295, a per-row memory bound). This tool is the early warning on the rows:
run it on a new pin's rows and look at any arm near its cap before its larger tiers run.
"""

import json
import sys


def mib(v):
    s = str(v or "").strip().lower()
    if not s:
        return None
    mult = {"g": 1024.0, "m": 1.0}.get(s[-1])
    return float(s[:-1]) * mult if mult else float(s) / (1 << 20)


def main():
    a = sys.argv[1:]
    near = float(a[a.index("--near") + 1]) if "--near" in a else 0.9
    n_oom = n_near = 0
    for line in open(a[0]):
        if not line.strip():
            continue
        r = json.loads(line)
        if not str(r.get("backend", "")).startswith("arcadedb"):
            continue
        key = (r.get("lane"), r.get("scale"), r.get("backend"), r.get("workload"), r.get("rep"))
        # served rows: the engine's own container against its own cap; embedded rows: the one process against the cap
        cap = mib(r.get("server_mem_cap") or r.get("mem_cap"))
        peak = r.get("server_peak_anon_mib") or r.get("peak_anon_mib_sum")
        if r.get("oom_killed"):
            n_oom += 1
            print(f"OOM  {key}: peak {peak} MiB, cap {r.get('mem_cap')}")
        elif cap and peak and float(peak) >= near * cap:
            n_near += 1
            print(f"NEAR {key}: peak {float(peak):,.0f} MiB = {float(peak) / cap:.0%} of {cap:,.0f}")
    print(f"{n_oom} OOM rows, {n_near} rows at or above {near:.0%} of their cap")


if __name__ == "__main__":
    main()
