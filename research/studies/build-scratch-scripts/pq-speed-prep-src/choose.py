#!/usr/bin/env python3
"""choose.py build CALIBDIR OUT.json | choose.py get OUT.json TARGET ARM  (stdlib).
build: reads CALIBDIR/{NONE,PRODUCT,FUSED}.txt (GRID lines of run_search.py calib) and applies the matched-recall rule, fixed before any timed run:
  NONE, PRODUCT, FUSED: the smallest efSearch whose mean recall@10 over the timed queries is >= the target (PRODUCT and FUSED at the index's default rerankOversample, 10).
  PQTUNED (optional arm, PRODUCT database): over every (efSearch, rerank) point of the PRODUCT sweep with recall >= target, the lowest median latency measured in the calibration.
  No point reaches the target -> the arm has no setting at that target and its pairs are not scored there.
get: prints `EF RERANK` (RERANK = default or an integer), or `none none`."""
import json, os, re, sys
TARGETS = (0.95, 0.99)
def grid(path):
    pts = []
    if not os.path.exists(path): return pts
    for l in open(path):
        m = dict(re.findall(r"(\w+)=(\S+)", l)) if l.startswith("GRID") else None
        if m: pts.append({"ef": int(m["ef"]), "rerank": None if m["rerank"] == "default" else int(m["rerank"]), "recall": float(m["recall"]), "p50_ms": float(m["p50_ms"])})
    return pts
if sys.argv[1] == "build":
    cal, out = sys.argv[2:4]; res = {}
    for t in TARGETS:
        r = {}
        for arm in ("NONE", "PRODUCT", "FUSED"):
            ok = sorted((p for p in grid(os.path.join(cal, arm + ".txt")) if p["rerank"] is None and p["recall"] >= t), key=lambda p: p["ef"])
            r[arm] = ok[0] if ok else None
        ok = sorted((p for p in grid(os.path.join(cal, "PRODUCT.txt")) if p["recall"] >= t), key=lambda p: (p["p50_ms"], p["ef"], p["rerank"] or 99))
        r["PQTUNED"] = ok[0] if ok else None
        res[str(t)] = r
    json.dump(res, open(out, "w"), indent=1); print(json.dumps(res))
else:
    s = json.load(open(sys.argv[2])); p = s.get(sys.argv[3], {}).get(sys.argv[4])
    print("none none" if not p else f"{p['ef']} {'default' if p['rerank'] is None else p['rerank']}")
