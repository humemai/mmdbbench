#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study (this folder) is finished. Adapted from ../jvm-readpath-glue-ab-laptop-20261103/to_jsonl.py (unit in the file name).
to_jsonl.py DIR: DIR holds bv.<arm>.<unit>.<k>.txt (stdout of one run: `RESULT <figure> <value> <unit> cfg=<main|new>` lines and `CHECK ok <unit>`) and bv.<arm>.<unit>.<k>.meta (t0, t1, pkg_c, throttle_ms).
A run without `CHECK ok <unit>`, without a .meta, or with a RESULT row whose cfg= is not its arm's (CFG below) is left out (its round has no pair there). Writes one ab.py input per comparison, unit and figure: fig-<pair>-<unit>__<figure>.jsonl.
ab.py's ratio is second/first and every figure is a time per vertex, lower is better:  BvA = B/A (B = the PR; < 1 = the PR is faster);  ZvA = Z/A (A/A control, expect 1)."""
import glob, json, os, re, sys
d = sys.argv[1]; runs = {}
CFG = {"A": "main", "Z": "main", "B": "new"}
for f in glob.glob(d + "/bv.*.txt"):
    p = os.path.basename(f)[:-4].split(".")
    if len(p) != 4 or p[1] not in CFG or not p[3].isdigit(): continue
    _, arm, unit, k = p[0], p[1], p[2], int(p[3]); t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + re.escape(unit) + r"\s*$", t, re.M) or not os.path.exists(f[:-4] + ".meta"): continue
    rows = re.findall(r"^RESULT (\w+) (\S+) (\S+) cfg=(\S+)", t, re.M)
    if not rows or any(c != CFG[arm] for *_, c in rows): continue
    runs[(arm, unit, k)] = (rows, json.load(open(f[:-4] + ".meta")))
PAIRS = {"BvA": ("A", "B"), "ZvA": ("A", "Z")}
for pair, (first, second) in PAIRS.items():
    figs = {}
    for (arm, unit, k), (rows, meta) in runs.items():
        if arm not in (first, second): continue
        for name, v, u, _ in rows: figs.setdefault((unit, name), []).append({"round": k, "arm": "A" if arm == first else "B", "value": float(v), "unit": u, **meta})
    for (unit, name), rs in figs.items():
        with open(f"{d}/fig-{pair}-{unit}__{name}.jsonl", "w") as o:
            for r in sorted(rs, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
