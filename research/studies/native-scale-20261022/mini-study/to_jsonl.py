#!/usr/bin/env python3
"""to_jsonl.py DIR: DIR holds A.<k>.txt / B.<k>.txt (the driver's RESULT lines and `CHECK ok`), A.<k>.full (the whole stdout: native GC lines are in it), A.<k>.gc (the JVM -Xlog:gc file)
and A.<k>.meta (t0, t1, pkg_c, throttle_ms). Writes one ab.py input per figure, fig-<figure>.jsonl: {round, arm, value, unit, t0, t1, pkg_c, throttle_ms}.
The GC figures (gc_total_s, gc_max_ms, gc_p99_ms, gc_pauses) come from gc_summary.py over the whole run; a figure with value 0 (a run with no pause at all) is written as 0.001 so the ratio exists.
A run without `CHECK ok` is left out, so its round has no pair and ab.py drops it."""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gc_summary
d = sys.argv[1]; figs = {}
for f in glob.glob(d + "/[AB].*.txt"):
    base = f[:-4]; arm, k = os.path.basename(f).split(".")[:2]; t = open(f, errors="replace").read()
    if "CHECK ok" not in t or not os.path.exists(base + ".meta"): continue
    meta = json.load(open(base + ".meta")); rows = [(m.group(1), float(m.group(2)), m.group(3)) for m in re.finditer(r"RESULT (\w+) (\S+) (\S+)", t)]
    src = base + ".gc" if os.path.exists(base + ".gc") and os.path.getsize(base + ".gc") else base + ".full"
    if os.path.exists(src):
        s = gc_summary.summarize(src)["all"]
        rows += [("gc_total_s", s["total_s"], "s"), ("gc_max_ms", s["max_ms"], "ms"), ("gc_p99_ms", s["p99_ms"], "ms"), ("gc_pauses", float(s["n"]), "n")]
    for name, v, u in rows: figs.setdefault(name, []).append({"round": int(k), "arm": arm, "value": v if v > 0 else 0.001, "unit": u, **meta})
for name, rows in figs.items():
    with open(f"{d}/fig-{name}.jsonl", "w") as o:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): o.write(json.dumps(r) + "\n")
