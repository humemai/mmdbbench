#!/usr/bin/env python3
"""fake_runner.py TREE CELL SLOT ROLE ROUND RUNNER-ARGS...: stands in for runner.py in the laptop rehearsal. Sleeps the cell's solo wall time divided
by PAR_FAKE_SCALE and writes made-up rows: the solo figures with noise and, for the cells PAR_FAKE_TRUTH names, a planted shift. Never a result."""
import json
import math
import os
import random
import statistics
import sys
import time

tree, cell, slot, role, rnd = sys.argv[1:6]
argv = sys.argv[6:]
get = lambda k: argv[argv.index(k) + 1]
truth = json.load(open(os.environ["PAR_FAKE_TRUTH"], encoding="utf-8"))
c = next(x for x in json.load(open(truth["cells"], encoding="utf-8"))["cells"] if x["id"] == cell)
marker = os.path.join(truth["work"], "failed-once")
if cell == truth["fail_once"] and role == "data" and rnd == "2" and not os.path.exists(marker):
    open(marker, "w").close()
    sys.exit(1)
rng = random.Random(f"{cell}|{slot}|{role}|{rnd}")
time.sleep(max(0.4, c["median_wall_s"] / float(os.environ.get("PAR_FAKE_SCALE", "4000"))) * (1 if role != "data" else rng.uniform(0.95, 1.15)))
shift = truth["shift"].get(cell, 0.0) if role in ("data", "anchor") else 0.0
common_noise = rng.gauss(0, truth["noise"])
vals = {}
for m, v in c["metrics"].items():
    sign = -1 if m.endswith("_ops_per_s") or m == "qps" else 1
    ys = [math.log(x) for x in v["solo"].values()]
    vals[m] = math.exp(statistics.mean(ys) + sign * (shift + common_noise + rng.gauss(0, truth["noise"] / 2)))
row = {"run_id": f"fake-{cell}-{rnd}", "backend": get("--backends"), "scale": get("--scale"), "rep": int(rnd), "cpuset": os.environ["BENCH_CPUSET"],
       "cpu_dma_latency_us": 10, "cpu_dma_latency_held": True}
os.makedirs("results", exist_ok=True)
if "--driver" in argv:
    d = os.path.join("results", get("--driver-out-dir"))
    os.makedirs(d, exist_ok=True)
    json.dump([{"rep": i, "p50": vals["p50"]} for i in range(1, 6)], open(os.path.join(d, f"mp_fake_b{rnd}.json"), "w"))
else:
    row.update(vals)
open(os.path.join("results", get("--results-file")), "a").write(json.dumps(row) + "\n")
