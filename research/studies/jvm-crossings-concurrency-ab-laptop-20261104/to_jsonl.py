#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study (this folder) is finished (copied from ../jvm-readpath-glue-ab-laptop-20261103 on 2026-11-04; only the file prefix cx. and the CHECK token crossings changed). to_jsonl.py DIR: DIR holds cx.<arm>.<k>.txt (stdout of one run: `RESULT <figure> <value> <unit> cfg=<main|new>` lines and `CHECK ok crossings`) and cx.<arm>.<k>.meta (t0, t1, pkg_c, throttle_ms).
A run without `CHECK ok crossings`, without a .meta, or with a RESULT row whose cfg= is not its arm's (CFG below) is left out (its round has no pair there). Writes one ab.py input per comparison and figure: fig-<pair>-<figure>.jsonl.
ab.py's ratio is second/first and every figure is a time per operation, lower is better:  BvA = B/A (B = the branch; < 1 = the branch is faster);  ZvA = Z/A (A/A control, expect 1)."""
import glob, json, os, re, sys
d = sys.argv[1]; runs = {}
CFG = {"A": "main", "Z": "main", "B": "new"}
for f in glob.glob(d + "/cx.*.txt"):
    p = os.path.basename(f)[:-4].split(".")
    if len(p) != 3 or p[1] not in CFG or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok crossings\s*$", t, re.M) or not os.path.exists(f[:-4] + ".meta"): continue
    rows = re.findall(r"^RESULT (\w+) (\S+) (\S+) cfg=(\S+)", t, re.M)
    if not rows or any(c != CFG[arm] for *_, c in rows): continue
    runs[(arm, k)] = (rows, json.load(open(f[:-4] + ".meta")))
PAIRS = {"BvA": ("A", "B"), "ZvA": ("A", "Z")}
for pair, (first, second) in PAIRS.items():
    figs = {}
    for (arm, k), (rows, meta) in runs.items():
        if arm not in (first, second): continue
        for name, v, unit, _ in rows: figs.setdefault(name, []).append({"round": k, "arm": "A" if arm == first else "B", "value": float(v), "unit": unit, **meta})
    for name, rs in figs.items():
        with open(f"{d}/fig-{pair}-{name}.jsonl", "w") as o:
            for r in sorted(rs, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
