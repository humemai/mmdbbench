#!/usr/bin/env python3
"""rehearse_check.py setup WORK BUILD | judge WORK OUT: the planted truth of the rehearsal, and whether the analysis found it."""
import collections
import json
import os
import random
import sys

mode, work = sys.argv[1], sys.argv[2]
truth_path = os.path.join(work, "truth.json")
if mode == "setup":
    build = sys.argv[3]
    path = os.path.join(build, "cells.json")   # the rehearsal's own copy of the build
    doc = json.load(open(path, encoding="utf-8"))
    cells, made = doc["cells"], 0
    for c in cells:   # a stand-in build may have two solo rounds: the third is made up between them, so that every rule can be reached
        if sorted(c["solo_rounds"]) == ["1", "2"] or sorted(c["solo_rounds"]) == [1, 2]:
            for v in c["metrics"].values():
                v["solo"]["3"] = (v["solo"]["1"] * v["solo"]["2"]) ** 0.5
            c["solo_rounds"] = c["solo_rounds"] + [type(c["solo_rounds"][0])(3)]
            made += 1
    json.dump(doc, open(path, "w", encoding="utf-8"))
    print(f"rehearsal: a third solo round made up for {made} cells")
    rng = random.Random(1)
    ids = sorted(c["id"] for c in cells if len(c["solo_rounds"]) >= 3)
    picked = rng.sample(ids, 9)
    truth = {"cells": os.path.join(build, "cells.json"), "work": work, "noise": 0.004, "shift": {c: 0.30 for c in picked[:8]}, "fail_once": picked[8]}
    json.dump(truth, open(truth_path, "w"), indent=1)
    sys.exit(0)
truth = json.load(open(truth_path, encoding="utf-8"))
r = json.load(open(os.path.join(sys.argv[3], "verdicts.json"), encoding="utf-8"))
cells = r["cells"]
bad = []
for c in truth["shift"]:
    if cells[c]["verdict"] not in ("FAIL", "NOT-DECIDABLE"):
        bad.append(f"planted shift not found: {c}: {cells[c]['verdict']} {cells[c]['why']}")
for c, e in cells.items():
    if c not in truth["shift"] and e["verdict"] == "FAIL":
        bad.append(f"false FAIL: {c}: {e['why']}")
    if e["n_solo"] >= 3 and e["n_parallel"] != 5:
        bad.append(f"{c}: {e['n_parallel']} counted parallel runs")
f = truth["fail_once"]
if not any(x["cell"] == f for x in r["invalid_runs"]):
    bad.append("the injected failure is not listed as an invalid run")
if cells[f]["n_parallel"] != 5:
    bad.append(f"the top-up did not replace the injected failure: {cells[f]['n_parallel']}")
other = [x for x in r["invalid_runs"] if x["cell"] != f]
print("verdicts:", dict(collections.Counter(e["verdict"] for e in cells.values())))
print("planted shifts:", dict(collections.Counter(cells[c]["verdict"] for c in truth["shift"])), "| invalid runs beside the injected one:", len(other))
for x in other[:8]:
    print("  invalid", x["run"], x["why"])
for b in bad[:20]:
    print("BAD", b)
print("REHEARSAL OK" if not bad else f"REHEARSAL FAILED: {len(bad)}")
sys.exit(1 if bad else 0)
