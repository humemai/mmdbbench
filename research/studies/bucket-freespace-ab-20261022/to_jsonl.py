#!/usr/bin/env python3
"""REMOVE WHEN: the bucket-freespace-ab study (this folder) is finished. to_jsonl.py DIR: DIR holds A.<k>.txt / B.<k>.txt (stdout of one run: `RESULT <figure> <value> <unit>` lines and `CHECK ok` lines) and
A.<k>.meta / B.<k>.meta (sidecar: t0, t1, pkg_c, throttle_ms, ...). Writes one ab.py input per figure, fig-<figure>.jsonl: {round, arm, value, unit, t0, t1, pkg_c, throttle_ms}.
A run with fewer than NCHECK `CHECK ok` lines (default 3: figures + integrity + arm; env NCHECK) is left out, so its round has no pair and ab.py drops it. A = merge base 564fcc964f, B = PR head 733686c048."""
import glob, json, os, re, sys
d = sys.argv[1]; need = int(os.environ.get("NCHECK", "3")); figs = {}
for f in glob.glob(d + "/[AB].*.txt"):
    arm, k = os.path.basename(f).split(".")[:2]; t = open(f, errors="replace").read()
    if len(re.findall(r"^CHECK ok", t, re.M)) < need or not os.path.exists(f[:-4] + ".meta"): continue
    meta = json.load(open(f[:-4] + ".meta"))
    for m in re.finditer(r"^RESULT (\w+) (\S+) (\S+)", t, re.M):
        figs.setdefault(m.group(1), []).append({"round": int(k), "arm": arm, "value": float(m.group(2)), "unit": m.group(3), **meta})
for name, rows in figs.items():
    with open(f"{d}/fig-{name}.jsonl", "w") as o:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
