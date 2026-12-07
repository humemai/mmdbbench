#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-flags-ab-laptop study (this folder) is finished. to_jsonl.py DIR: DIR holds mix.<arm>.<k>.txt (stdout of one run: `RESULT <figure> <value> <unit> cfg=<gc>[+coh]` lines and `CHECK ok mix`) and mix.<arm>.<k>.meta (t0, t1, pkg_c, throttle_ms).
A run without `CHECK ok mix`, without a .meta, or with a RESULT row whose cfg= is not its arm's configuration (CFG below) is left out (its round has no pair there). Writes one ab.py input per comparison and figure: fig-<pair>-<figure>.jsonl.
ab.py's ratio is second/first, lower is better for every figure:  AvB = A/B (A = wheel default, compact headers ON; B = OFF; < 1 = the default is better);  CvA = C/A (C = ParallelGC; < 1 = ParallelGC is better);  ZvA = Z/A (A/A control, expect 1).
Also writes side.txt: per arm, the median over the sidecar rounds of gc_share, gc_s, young/full counts and max pause (DIR/side/mix.<arm>.<k>.gc, gcsum.py JSON) -- secondary, no interval."""
import glob, json, os, re, statistics, sys
d = sys.argv[1]; runs = {}
CFG = {"A": "g1+coh", "Z": "g1+coh", "B": "g1", "C": "parallel+coh", "D": "zgc+coh"}
for f in glob.glob(d + "/mix.*.txt"):
    p = os.path.basename(f)[:-4].split(".")
    if len(p) != 3 or p[1] not in CFG or not p[2].isdigit(): continue
    arm, k = p[1], int(p[2]); t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok mix\s*$", t, re.M) or not os.path.exists(f[:-4] + ".meta"): continue
    rows = re.findall(r"^RESULT (\w+) (\S+) (\S+) cfg=(\S+)", t, re.M)
    if not rows or any(c != CFG[arm] for *_, c in rows): continue
    runs[(arm, k)] = (rows, json.load(open(f[:-4] + ".meta")))
PAIRS = {"AvB": ("B", "A"), "CvA": ("A", "C"), "ZvA": ("A", "Z")}
for pair, (first, second) in PAIRS.items():
    figs = {}
    for (arm, k), (rows, meta) in runs.items():
        if arm not in (first, second): continue
        for name, v, unit, _ in rows: figs.setdefault(name, []).append({"round": k, "arm": "A" if arm == first else "B", "value": float(v), "unit": unit, **meta})
    for name, rs in figs.items():
        with open(f"{d}/fig-{pair}-{name}.jsonl", "w") as o:
            for r in sorted(rs, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
side = {}
for f in glob.glob(d + "/side/mix.*.gc"):
    p = os.path.basename(f)[:-3].split(".")
    try: side.setdefault(p[1], []).append(json.load(open(f)))
    except Exception: pass
with open(d + "/side.txt", "w") as o:
    for arm in sorted(side):
        g = side[arm]; med = lambda key: statistics.median([x[key] for x in g if x.get(key) is not None] or [float("nan")])
        o.write(f"arm {arm} sidecars {len(g)}: gc_share {med('gc_share')} gc_s {med('gc_s')} young {med('young_gcs')} full {med('full_gcs')} other {med('other_pauses')} max_pause_ms {med('max_pause_ms')} wall_s {med('wall_s')}\n")
