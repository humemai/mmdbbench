#!/usr/bin/env python3
"""Paired view: for each operation and route, the ratio of the route's p50 to the baseline route's p50 in the SAME repetition (the runs are minutes apart
inside one repetition, so slow drift cancels), as min / median / max over repetitions and the number of repetitions in which the route was slower than
the baseline. usage: paired.py OUTDIR [BASELINE=http_lean] [ops...]. ASCII only."""
import json, statistics, sys
out = sys.argv[1]
base = sys.argv[2] if len(sys.argv) > 2 else "http_lean"
want = sys.argv[3:]
recs = [json.loads(l) for l in open(out + "/runs.jsonl")]
slots = {}
for r in recs:
    key = (r["route"], r["rep"]); cur = slots.get(key)
    if cur is None or (r["status"] == "ok" and (cur["status"] != "ok" or (cur["dirty"] and not r["dirty"]))):
        slots[key] = r
runs = {k: v["result"]["ops"] for k, v in slots.items() if v["status"] == "ok"}
routes = sorted({k[0] for k in runs}); reps = sorted({k[1] for k in runs})
ops = want or sorted({o for v in runs.values() for o in v})
print("| operation | route | paired ratio min | median | max | reps slower than %s |" % base)
print("|---|---|---|---|---|---|")
for op in ops:
    for route in routes:
        if route == base: continue
        rat = [runs[(route, r)][op]["p50_us"] / runs[(base, r)][op]["p50_us"] for r in reps if (route, r) in runs and (base, r) in runs and op in runs[(route, r)] and op in runs[(base, r)]]
        if rat:
            print("| %s | %s | %.2f | %.2f | %.2f | %d of %d |" % (op, route, min(rat), statistics.median(rat), max(rat), sum(1 for x in rat if x > 1), len(rat)))
