#!/usr/bin/env python3
"""REMOVE WHEN: the native-xms-ab-laptop study (this folder) is finished. to_jsonl.py DIR: DIR holds <workload>.<arm>.<k>.txt (stdout of one run: `RESULT <figure> <value> <unit>` lines and `CHECK ok <workload>`) and the same name .meta
(t0, t1, pkg_c, throttle_ms). A run without `CHECK ok <workload>` is left out (its round has no pair there). Writes one ab.py input per figure and PAIR: fig-BvA-<figure>.jsonl (arm B = -Xms equal to -Xmx, labelled B, against A = default, labelled A),
fig-CvA-<figure>.jsonl (arm C = middle -Xms, labelled B, against A), fig-CvB-<figure>.jsonl (C labelled B against B labelled A). ab.py's ratio is always second/first: BvA = B/A, CvA = C/A, CvB = C/B (< 1 = the second arm is lower = better)."""
import glob, json, os, re, sys
d = sys.argv[1]; runs = {}
for f in glob.glob(d + "/*.txt"):
    p = os.path.basename(f)[:-4].split(".")
    if len(p) != 3 or p[1] not in ("A", "B", "C") or not p[2].isdigit(): continue
    wl, arm, k = p[0], p[1], int(p[2]); t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + re.escape(wl) + r"\s*$", t, re.M) or not os.path.exists(f[:-4] + ".meta"): continue
    meta = json.load(open(f[:-4] + ".meta")); runs[(wl, arm, k)] = (t, meta)
PAIRS = {"BvA": ("A", "B"), "CvA": ("A", "C"), "CvB": ("B", "C")}
for pair, (first, second) in PAIRS.items():
    figs = {}
    for (wl, arm, k), (t, meta) in runs.items():
        if arm not in (first, second): continue
        label = "A" if arm == first else "B"
        for m in re.finditer(r"^RESULT (\w+) (\S+) (\S+)", t, re.M):
            figs.setdefault(m.group(1), []).append({"round": k, "arm": label, "value": float(m.group(2)), "unit": m.group(3), **meta})
    for name, rows in figs.items():
        with open(f"{d}/fig-{pair}-{name}.jsonl", "w") as o:
            for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
