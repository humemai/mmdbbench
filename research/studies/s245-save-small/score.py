"""score.py OUTDIR: B/A and Z/A per round from OUTDIR/rows.jsonl (round 0 is the warm-up and is dropped): median of the per-round ratios
with a 95% bootstrap interval (10,000 resamples, seed 1, the paired-ab rule), clean pairs, and the A/A verdict. Prints text.
This is the kit's own scorer; the Worker's paired-ab runner (job.toml) additionally drops pairs for throttle, temperature and foreign load."""

import json
import random
import statistics
import sys

rows = [json.loads(line) for line in open(sys.argv[1] + "/rows.jsonl") if line.strip()]
by = {}
for r in rows:
    if r["rc"] == 0 and r["round"] > 0:
        by.setdefault(r["round"], {})[r["arm"]] = r["value"]


def ratios(num):
    return [d[num] / d["A"] for d in by.values() if "A" in d and num in d and d["A"] > 0]


def interval(xs):
    rnd = random.Random(1)
    meds = sorted(statistics.median(rnd.choices(xs, k=len(xs))) for _ in range(10000))
    return meds[249], meds[9749]


print("rows %d, rounds with data %d" % (len(rows), len(by)))
for arm in ("B", "Z"):
    xs = ratios(arm)
    if len(xs) < 3:
        print("%s/A: %d clean pairs, too few for an interval" % (arm, len(xs)))
        continue
    lo, hi = interval(xs)
    print("%s/A: median %.4f [%.4f, %.4f] over %d clean pairs (below 1.00 means %s is faster or smaller)" % (arm, statistics.median(xs), lo, hi, len(xs), arm))
    if arm == "Z":
        ok = len(xs) >= 10 and ((lo <= 1.0 <= hi) or (lo >= 0.97 and hi <= 1.03))
        print("A/A control: %s (needs 10 clean pairs and an interval that holds 1.00 or lies inside [0.97, 1.03])" % ("clean" if ok else "NOT clean: no verdict from B/A"))
info = {}
for r in rows:
    if r["rc"] == 0 and r["round"] > 0:
        for k, v in r["extra"].items():
            if isinstance(v, (int, float)):
                info.setdefault((r["arm"], k), []).append(v)
for (arm, k), vs in sorted(info.items()):
    print("info %s %s median %.4g" % (arm, k, statistics.median(vs)))
