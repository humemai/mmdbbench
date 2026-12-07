#!/usr/bin/env python3
"""standin_runner.py ARGS: stands in for lane_runner.py in the laptop rehearsal. It starts no engine: it sleeps about a second, writes the row the real runner
would write for the target named by the arguments, and prints the runner's cell line with a made-up wall time (the target's median solo wall times a small
noise; STANDIN_SHIFT="<level>:<target prefix>:<factor>" multiplies one arm). Not a result of anything."""
import hashlib
import json
import os
import random
import sys
import time

a = sys.argv[1:]
get = lambda k: a[a.index(k) + 1]
study = os.environ["STANDIN_STUDY"]
rf = get("--results-file")
strict = "--durability" in a
t = next(x for x in json.load(open(os.path.join(study, "targets.json")))["targets"]
         if x["backend"] == get("--backends") and x["workload"] == get("--workloads") and (x["durability"] == "strict") == strict)
level = next(lv for lv in ("solo", "idle", "compute") if rf.endswith(f".{lv}.jsonl"))
wall = t["wall_s"] * (1 + random.Random(hashlib.sha256(rf.encode()).hexdigest()).gauss(0, 0.004))
shift = os.environ.get("STANDIN_SHIFT", "")
if shift:
    lv, prefix, factor = shift.split(":")
    if lv == level and t["id"].startswith(prefix):
        wall *= float(factor)
time.sleep(float(os.environ.get("STANDIN_SLEEP_S", "1.0")))
cpus = os.environ["BENCH_CPUSET"]
os.makedirs("results", exist_ok=True)
row = {"backend": t["backend"], "scale": t["scale"], "workload": t["workload"], "rep": 1, "rc": 0, "error": None, "durability_class": t["durability"],
       "cpuset": cpus, "engine_version": t["engine_version"], "server_image_ref": t["server_image_ref"], "run_id": "standin", "build_s": wall / 3, "oltp_total_s": wall / 2}
with open(os.path.join("results", rf), "w") as fh:
    fh.write(json.dumps(row) + "\n")
print(f"  [1/1] standin_{t['backend']} {wall:.1f}s ({cpus}) -> ok", flush=True)
