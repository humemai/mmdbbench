#!/usr/bin/env python3
# REMOVE WHEN: the layer-2 timed stage is decided in ../../../DECISIONS.md. Built 2026-10-26.
"""estimate_timed.py RESULTS.jsonl CALIB.tsv: the run time of the timed stage per cell, from the untimed sweep (a MODEL, not a measurement). Per arm-run (one fresh l2_time.py process): process start (JVM 4 s, native 1.5 s: measured
in the smoke) + the first query (load of the graph, mem row `first_query_info_s`) + (1 warm-up + PASSES) passes of NQ queries at the calibrated setting (sweep time `info_total_s`; qpsN divides the passes by the 2 threads) + the gate (GATE_S = 12 s:
the layer-1 night log shows a median 20 s between consecutive arm-runs, JMH runs of about 8 s included). A round = every timed arm x {lat, qpsN}. Rounds: NROUNDS + 1 = 13 typical, MAXR + 1 = 21 worst case. Arms that never reach 0.95 are not timed. A/A (2026-11-06, DECISIONS #240 point 1): each wheel's NONE arm is timed a second time as arm Z (id <wheel>Z-NONE, the same database and setting), so it costs one more arm-run of NONE per wheel and metric; NO_Z=1 prints the figure without them."""
import json, os, sys, collections
PASSES, GATE_S, START = 3, 12.0, {"native": 1.5, "jvm": 4.0}
rows = [json.loads(l) for l in open(sys.argv[1]) if l.startswith("{")]; calib = [l.rstrip("\n").split("\t") for l in open(sys.argv[2])]
q = {(r["kind"], f'{r["dataset"]}-{r["n"]}', r["arm"], r["ef"], r.get("rerank", -1)): r for r in rows if r["phase"] == "query"}
mem = {(r["kind"], f'{r["dataset"]}-{r["n"]}', r["arm"]): r for r in rows if r["phase"] == "mem"}
cells = collections.defaultdict(list)
for k, cell, arm, ef, rr, rec, ok in calib:
    if ok != "True": continue
    s = q[(k, cell, arm, int(ef), int(rr))]["info_total_s"]; fq = mem[(k, cell, arm)]["first_query_info_s"]
    cells[cell].append((k, arm, START[k] + fq + (1 + PASSES) * s + GATE_S, START[k] + fq + (1 + PASSES / 2) * s + GATE_S))
if not os.environ.get("NO_Z"):
    for cell, a in cells.items(): a.extend((k, "Z-NONE", x, y) for (k, arm, x, y) in list(a) if arm == "NONE")
tot = 0.0
for cell, a in sorted(cells.items()):
    rnd = sum(x[2] + x[3] for x in a)   # lat + qpsN
    print(f"{cell}: {len(a)} timed arms, one round {rnd / 60:.1f} min, typical 13 rounds {13 * rnd / 3600:.1f} h, worst case 21 rounds {21 * rnd / 3600:.1f} h"); tot += 13 * rnd
print(f"total typical {tot / 3600:.1f} h over {len(cells)} cells")
