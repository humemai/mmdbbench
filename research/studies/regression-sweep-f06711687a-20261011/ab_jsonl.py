#!/usr/bin/env python3
"""ab_jsonl.py DIR [KEY_SUBSTRING]: turn an ab_run.sh directory into tools/ab.py input (A = old = fd407f1bc0, B = new = 89100cb279).
Figures are extracted by ab_stats.figures (number + time unit, keyed by line text without numbers + position). One JSONL file per figure key
(containing KEY_SUBSTRING if given) is written to DIR/jsonl/<n>.jsonl with a key list in DIR/jsonl/keys.txt; t0/t1/pkg_c/throttle come from the .meta sidecars."""
import json, os, sys, glob, re
sys.argv_saved = sys.argv; S = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, S)
argv = sys.argv; sys.argv = [argv[0]] + (['--cols'] if os.environ.get('AB_COLS') else [])
import importlib.util
spec = importlib.util.spec_from_file_location("abs", os.path.join(S, "ab_stats.py"))
src = open(os.path.join(S, "ab_stats.py")).read().rsplit("\nmain()", 1)[0]
abs_ = {}; exec(compile(src, "ab_stats.py", "exec"), abs_)
D = argv[1]; want = argv[2] if len(argv) > 2 else ""
runs = {}
for f in glob.glob(os.path.join(D, "*.txt")):
    arm, k = os.path.basename(f)[:-4].split(".")
    meta = json.load(open(f[:-4] + ".meta")) if os.path.exists(f[:-4] + ".meta") else {}
    fig = {}
    for key, v in abs_["figures"](f).items():  # collapse runs of spaces: column padding changes with digit counts between arms
        fig[(re.sub(r"\s+", " ", key[0]),) + tuple(key[1:])] = v
    runs[(arm, int(k))] = (fig, meta)
keys = sorted({key for (fig, _) in runs.values() for key in fig if want in str(key)})
od = os.path.join(D, "jsonl"); os.makedirs(od, exist_ok=True)
with open(os.path.join(od, "keys.txt"), "w") as kf:
    for i, key in enumerate(keys):
        kf.write(f"{i}\t{key}\n")
        with open(os.path.join(od, f"{i}.jsonl"), "w") as o:
            for (arm, k), (fig, meta) in sorted(runs.items(), key=lambda x: (x[0][1], x[0][0])):
                if key in fig:
                    v = fig[key]; v = v[0] if isinstance(v, (list, tuple)) else v
                    o.write(json.dumps({"round": k, "arm": "A" if arm == "old" else "B", "value": v, **meta}) + "\n")
print(len(keys), "keys")
