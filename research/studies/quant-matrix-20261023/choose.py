#!/usr/bin/env python3
"""choose.py build CALIBDIR OUT.json | choose.py get OUT.json TARGET ARM  (stdlib).
build: reads CALIBDIR/ARM.txt (GRID lines of run_search.py calib) and applies the matched-recall rule, fixed before any timed run: per arm and target (0.95, 0.99) the smallest efSearch whose
mean recall@10 over the timed queries is >= the target, at the arm's own rerank (PQ30: rerank 30; every other arm: the index default). FUSED (untimed probe only) takes PQ10's setting.
No point reaches the target -> the arm has no setting at that target and its pairs are not scored there. get: prints `EF RERANK` (RERANK = default or an integer), or `none none`."""
import json, os, re, sys
TARGETS = (0.95, 0.99)
RR = {"NONE": None, "ENC8": None, "INT8": None, "BINARY": None, "PQ10": None, "PQ30": 30}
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
        for arm, rr in RR.items():
            ok = sorted((p for p in grid(os.path.join(cal, arm + ".txt")) if p["rerank"] == rr and p["recall"] >= t), key=lambda p: p["ef"])
            r[arm] = ok[0] if ok else None
        r["FUSED"] = r["PQ10"]
        res.setdefault("best", {})
        res[str(t)] = r
    for arm, rr in RR.items():   # memory probes of an arm that reaches no target (BINARY?): its highest-recall point (smallest ef on a tie), so size/RSS/recall are still measured
        pts = [p for p in grid(os.path.join(cal, arm + ".txt")) if p["rerank"] == rr]
        res["best"][arm] = max(pts, key=lambda p: (round(p["recall"], 5), -p["ef"])) if pts else None
    res["best"]["FUSED"] = res["best"]["PQ10"]
    json.dump(res, open(out, "w"), indent=1); print(json.dumps(res))
else:
    s = json.load(open(sys.argv[2])); p = s.get(sys.argv[3], {}).get(sys.argv[4])
    if not p and len(sys.argv) > 5 and sys.argv[5] == "best": p = s.get("best", {}).get(sys.argv[4])
    print("none none" if not p else f"{p['ef']} {'default' if p['rerank'] is None else p['rerank']}")
