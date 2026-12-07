#!/usr/bin/env python3
"""score.py RESULTS_DIR: per (arm, path) cycles, kills landed mid-load, failures by rule (README.md); exit 1 when a candidate arm fails a cycle."""
import collections
import glob
import json
import os
import sys

TOTAL, COMMIT = 400_000, 5_000
SEQ = ("many", "cols", "arrow", "df", "vertices")
d = sys.argv[1]
fails = collections.defaultdict(list)
cnt = collections.defaultdict(lambda: [0, 0, 0])  # cycles, killed mid-load, failed
for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
    arm = os.path.basename(f)[:-6]
    for line in open(f):
        r = json.loads(line)
        k = (arm, r.get("path"))
        why = []
        if not r.get("reopen"):
            why.append("no reopen: %s" % r.get("error"))
        else:
            if r.get("values") is not True:
                why.append("values differ")
            if r.get("dups"):
                why.append("%s duplicate keys" % r["dups"])
            if r.get("path") in SEQ and (r.get("prefix") is not True or r.get("multiple") is not True):
                why.append("not a prefix / not a multiple of %d (stored %s)" % (COMMIT, r.get("stored")))
            if r.get("completed") and r.get("stored") != TOTAL:
                why.append("finished but stored %s of %d" % (r.get("stored"), TOTAL))
        c = cnt[k]
        c[0] += 1
        c[1] += 1 if (r.get("killed") and not r.get("completed")) else 0
        if why:
            c[2] += 1
            fails[k].append("seed %s: %s" % (r.get("seed"), "; ".join(why)))
print("%-12s %-10s %7s %8s %7s" % ("arm", "path", "cycles", "mid-kill", "failed"))
bad = False
for k in sorted(cnt):
    c = cnt[k]
    print("%-12s %-10s %7d %8d %7d" % (k[0], k[1], *c))
    if c[2] and k[0].startswith("cand"):
        bad = True
for k, v in sorted(fails.items()):
    for x in v[:5]:
        print("FAIL", k[0], k[1], x)
for arm in sorted({k[0] for k in cnt}):
    m = sum(c[1] for k, c in cnt.items() if k[0] == arm)
    f = sum(c[2] for k, c in cnt.items() if k[0] == arm)
    print("%s: %d of %d kill cycles failed (bound below %.1f percent at 95 percent when 0)" % (arm, f, m, 300.0 / m if m else 0))
sys.exit(1 if bad else 0)
