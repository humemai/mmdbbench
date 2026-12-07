#!/usr/bin/env python3
"""to_jsonl.py DIR: one ab.py round per run: arm A = the 'compacted' median, arm B = the 'overlay' median of the same run (same JVM),
with the run's t0/t1/pkg_c/throttle_ms on both arms. Round numbers are the run numbers (ab.py drops round 0 as warm-up)."""
import glob, json, re, sys, os
d = sys.argv[1]
for f in sorted(glob.glob(d + "/run.*.txt"), key=lambda p: int(p.split(".")[-2])):
    i = int(f.split(".")[-2]); t = open(f).read()
    c = re.search(r"phase compacted median ([\d.]+) ms", t); o = re.search(r"phase overlay median ([\d.]+) ms", t)
    if not (c and o and "RESULT DONE" in t): continue
    m = json.load(open(f[:-4] + ".meta"))
    for arm, v in (("A", c.group(1)), ("B", o.group(1))):
        print(json.dumps({"round": i, "arm": arm, "value": float(v), **m}))
