#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-aot-ab study (this folder) is finished. to_jsonl.py DIR: DIR holds A.<k>.txt, B1.<k>.txt, B2.<k>.txt (stdout of one run) and the .meta sidecars (t0, t1, pkg_c, throttle_ms).
Writes one ab.py input per figure and comparison: fig-<figure>.broad.jsonl (A vs B1) and fig-<figure>.tiny.jsonl (A vs B2); the cache arm is written as arm "B", so ab.py's ratio B/A above 1 means the cache is worse.
A run without `CHECK ok` is left out (its round has no pair for that comparison)."""
import glob, json, os, re, sys
d = sys.argv[1]; figs = {}
for f in glob.glob(d + "/*.*.txt"):
    arm, k = os.path.basename(f).split(".")[:2]
    if arm not in ("A", "B1", "B2"): continue
    t = open(f, errors="replace").read()
    if "CHECK ok" not in t or not os.path.exists(f[:-4] + ".meta"): continue
    meta = json.load(open(f[:-4] + ".meta"))
    for m in re.finditer(r"RESULT (\w+) (\S+) (\S+)", t):
        for cmp, b in (("broad", "B1"), ("tiny", "B2")):
            if arm == "A" or arm == b:
                figs.setdefault(f"{m.group(1)}.{cmp}", []).append({"round": int(k), "arm": "A" if arm == "A" else "B", "value": float(m.group(2)), "unit": m.group(3), **meta})
for name, rows in figs.items():
    with open(f"{d}/fig-{name}.jsonl", "w") as o:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
