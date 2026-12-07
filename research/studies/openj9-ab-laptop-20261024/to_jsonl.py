#!/usr/bin/env python3
"""REMOVE WHEN: the openj9-ab-laptop study (this folder) is finished. Adapted from ../native-ab-laptop-20261022/to_jsonl.py. to_jsonl.py DIR: DIR holds A.<k>.txt / B.<k>.txt (the full output of one run = five processes) and
A.<k>.meta / B.<k>.meta (t0, t1, pkg_c, throttle_ms). Writes one ab.py input per figure, fig-<figure>.jsonl: {round, arm, value, unit, vm, t0, t1, pkg_c, throttle_ms}.
A run without 5 `CHECK ok` lines, or with a RESULT row whose vm= is not the arm's VM, is left out (its round has no pair and ab.py drops it)."""
import glob, json, os, re, sys
d = sys.argv[1]; figs = {}; WANT = {"A": "OpenJDK_64-Bit_Server_VM", "B": "Eclipse_OpenJ9_VM"}
for f in glob.glob(d + "/[AB].*.txt"):
    arm, k = os.path.basename(f).split(".")[:2]; t = open(f, errors="replace").read()
    if len(re.findall(r"^CHECK ok ", t, re.M)) < 5 or not os.path.exists(f[:-4] + ".meta"): continue
    rows = re.findall(r"^RESULT (\w+) (\S+) (\S+) vm=(\S+)", t, re.M)
    if any(not vm.startswith(WANT[arm]) for _, _, _, vm in rows): continue
    meta = json.load(open(f[:-4] + ".meta"))
    for name, v, unit, vm in rows: figs.setdefault(name, []).append({"round": int(k), "arm": arm, "value": float(v), "unit": unit, "vm": vm, **meta})
for name, rows in figs.items():
    with open(f"{d}/fig-{name}.jsonl", "w") as o:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
