#!/usr/bin/env python3
"""to_jsonl.py OUTDIR: A.k.txt / B.k.txt (+ .meta) -> fig-<op>.jsonl rows for tools/ab.py (value = p50_us per run)."""
import glob, json, os, re, sys
o = sys.argv[1]; figs = {}
for f in sorted(glob.glob(o + "/[AB].*.txt")):
    if f.endswith("ab.txt"): continue
    arm, k = re.match(r".*/([AB])\.(\d+)\.txt$", f).groups()
    m = f[:-4] + ".meta"
    if not os.path.exists(m): continue
    meta = json.load(open(m)); res = [l for l in open(f) if l.startswith("RESULT ")]
    if not res: continue
    r = json.loads(res[0][7:])
    for op, v in r["ops"].items():
        figs.setdefault(op, []).append({"round": int(k), "arm": arm, "value": v["p50_us"], "pkg_c": meta["pkg_c"], "throttle_ms": meta["throttle_ms"], "t0": meta["t0"], "t1": meta["t1"], "digest": r.get("digests", {}).get(op), **({"own_pids": meta["own_pids"]} if meta.get("own_pids") else {})})
for op, rows in figs.items():
    with open("%s/fig-%s.jsonl" % (o, op), "w") as w:
        for x in rows: w.write(json.dumps(x) + "\n")
