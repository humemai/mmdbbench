#!/usr/bin/env python3
"""REMOVE WHEN: the native-ab study (this folder) is finished. Copied from ../heap-pin-ab-20261022/to_jsonl.py; a run needs 4 `CHECK ok` lines (cold, oltp, sql, graph).
to_jsonl.py DIR: DIR holds A.<k>.txt / B.<k>.txt (stdout of one run: `RESULT <figure> <value> <unit>` lines and `CHECK ok`) and A.<k>.meta / B.<k>.meta
(the sidecar: t0, t1, pkg_c, throttle_ms). Writes one ab.py input per figure, fig-<figure>.jsonl: {round, arm, value, t0, t1, pkg_c, throttle_ms}.
A run without `CHECK ok` (a failed assertion, a crash) is left out, so its round has no pair and ab.py drops it."""
import glob, json, os, re, sys
d = sys.argv[1]; figs = {}
for f in glob.glob(d + "/[AB].*.txt"):
    arm, k = os.path.basename(f).split(".")[:2]; t = open(f, errors="replace").read()
    if t.count("CHECK ok") < 4 or not os.path.exists(f[:-4] + ".meta"): continue
    meta = json.load(open(f[:-4] + ".meta"))
    for m in re.finditer(r"RESULT (\w+) (\S+) (\S+)", t):
        figs.setdefault(m.group(1), []).append({"round": int(k), "arm": arm, "value": float(m.group(2)), "unit": m.group(3), **meta})
for name, rows in figs.items():
    with open(f"{d}/fig-{name}.jsonl", "w") as o:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
