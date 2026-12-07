#!/usr/bin/env python3
"""diffrows.py PREFIX TMPL [N] [ENGINE_A ENGINE_B]: for NOTE/CANDIDATE queries of a template print query and first differing rows (canonical-set difference)"""
import json, sys, collections
sys.argv += []
P, T = sys.argv[1], sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 3
a, b = (sys.argv[4], sys.argv[5]) if len(sys.argv) > 5 else ("neo", "lad")
cl = [json.loads(l) for l in open(f"{P}.class.jsonl")]
R = {e: {json.loads(l)["id"]: json.loads(l) for l in open(f"{P}.{e}.jsonl")} for e in ("arc", "neo", "lad")}
k = 0
for r in cl:
    if r["tmpl"] != T or r["class"] in ("AGREE", "ERROR", "ALLERR", "SKIP"): continue
    ra, rb = R[a][r["id"]], R[b][r["id"]]
    if not (ra["ok"] and rb["ok"]): continue
    f = lambda rows: collections.Counter(json.dumps(x, sort_keys=True, ensure_ascii=False) for x in rows)
    ca, cb = f(ra["rows"]), f(rb["rows"])
    print("==", r["id"], r["class"], r["q"][:230]); print("   rows", len(ra["rows"]), len(rb["rows"]))
    print("   only", a, list((ca - cb).items())[:2]); print("   only", b, list((cb - ca).items())[:2])
    k += 1
    if k >= N: break
