#!/usr/bin/env python3
"""REMOVE WHEN: the server-jvm-native-ab study (this folder) is finished. Adapted from ../native-ab-20261022/to_jsonl.py.
to_jsonl.py DIR: DIR holds <LABEL>.<k>.txt (stdout of one run: `RESULT <figure> <value> <unit>`, `CHECK ok <phase>`, `CENSORED <figure> <cap_ms>` lines) and the .meta sidecars (t0, t1, pkg_c, throttle_ms, cpus, gate).
Main runs: A = JVM server image at its defaults, B = native-image server image, C = JVM image with -Xmx matched to B's footprint (optional); a run needs all N_CHECKS (default 9) `CHECK ok` lines.
Insub runs (the IN / NOT IN statements, separate rounds): X = JVM defaults, Y = native; a run needs 1 `CHECK ok`.
ab.py reads ratio B/A, so (native is always arm B):
  fig-<figure>.jsonl   A as arm A, B as arm B     -> native / JVM defaults
  figC-<figure>.jsonl  C as arm A, B as arm B     -> native / JVM matched heap
  figI-<figure>.jsonl  X as arm A, Y as arm B     -> native / JVM defaults, insub statements (rows carry "censored": true when the statement ran into the cap; its value is then the cap)
A run without its CHECK lines (a failed assertion, a crash) is left out, so its round has no pair and ab.py drops it."""
import glob, json, os, re, sys
d = sys.argv[1]; need = int(os.environ.get("N_CHECKS", "9")); runs = {}
for f in glob.glob(d + "/[ABCXY].*.txt"):
    lab, k = os.path.basename(f).split(".")[:2]; t = open(f, errors="replace").read()
    if t.count("CHECK ok") < (1 if lab in "XY" else need) or not os.path.exists(f[:-4] + ".meta"): continue
    meta = json.load(open(f[:-4] + ".meta")); cens = set(re.findall(r"^CENSORED (\w+)", t, re.M))
    runs[(lab, int(k))] = [({"value": float(m.group(2)), "unit": m.group(3), "fig": m.group(1)} | meta | ({"censored": True} if m.group(1) in cens else {})) for m in re.finditer(r"RESULT (\w+) (\S+) (\S+)", t)]
out = {}
for (lab, k), rows in runs.items():
    for r in rows:
        row = lambda arm: {"round": k, "arm": arm} | {x: y for x, y in r.items() if x != "fig"}
        if lab in "AB": out.setdefault(("fig", r["fig"]), []).append(row(lab))
        if lab in "CB": out.setdefault(("figC", r["fig"]), []).append(row("A" if lab == "C" else "B"))
        if lab in "XY": out.setdefault(("figI", r["fig"]), []).append(row("A" if lab == "X" else "B"))
for g in glob.glob(d + "/fig*-*.jsonl"): os.remove(g)
for (pre, name), rows in out.items():
    if pre == "figC" and not any(r["arm"] == "A" for r in rows): continue
    with open(f"{d}/{pre}-{name}.jsonl", "w") as o:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
