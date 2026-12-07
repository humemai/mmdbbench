#!/usr/bin/env python3
"""REMOVE WHEN: see GavWriteLoad.java. to_jsonl.py DIR: per figure of the load phase (2-hop from a vertex mean ms per query from the count, p50/p99, whole graph p50/p99, commit p99),
one ab.py jsonl (fig-<name>.jsonl): round, arm, value, and the run's sidecar."""
import glob, json, re, sys, os
d = sys.argv[1]; figs = {}
for f in glob.glob(d + "/[AB].*.txt"):
    arm, k = os.path.basename(f).split(".")[:2]; t = open(f).read(); m = re.search(r"RESULT phase load \| 2-hop from a vertex (.*?) \| whole graph (.*?) \| commits (.*?) \|", t)
    if not m or "AGREE" not in t: continue
    meta = json.load(open(f[:-4] + ".meta"))
    def g(s, p): x = re.search(rf"{p}=([\d.]+)", s); return float(x.group(1)) if x else None
    secs = re.search(r"RESULT engine \S+ mode \S+ useWhenStale \S+ secs (\d+)", t); n = g(m.group(1), "n")
    # vertex-perq (2026-10-21): mean wall ms per point query over the load phase (phase seconds / queries answered), an unquantized
    # throughput figure; the p50/p99 cells are rounded to 0.01 ms, which is the size of the effect at this load
    perq = (int(secs.group(1)) * 1000.0 / n) if secs and n else None
    for name, val in (("vertex-perq", perq), ("vertex-p50", g(m.group(1), "p50")), ("vertex-p99", g(m.group(1), "p99")), ("graph-p50", g(m.group(2), "p50")), ("graph-p99", g(m.group(2), "p99")), ("commit-p99", g(m.group(3), "p99"))):
        if val is not None: figs.setdefault(name, []).append({"round": int(k), "arm": arm, "value": val, **meta})
for name, rows in figs.items():
    with open(f"{d}/fig-{name}.jsonl", "w") as o:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
