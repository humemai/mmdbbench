#!/usr/bin/env python3
"""show.py PREFIX ID...   print query and the three engines' (truncated) answers; show.py PREFIX --sub  count class/sub/template"""
import json, sys, collections
P = sys.argv[1]
cl = {}
for l in open(f"{P}.class.jsonl"):
    r = json.loads(l); cl[r["id"]] = r
if sys.argv[2] == "--sub":
    c = collections.Counter((r["class"], r["sub"], r["tmpl"]) for r in cl.values() if r["class"] in ("NOTE", "CANDIDATE", "CAND_NEO_ONLY"))
    for k, v in sorted(c.items()): print(k, v)
    sys.exit()
R = {e: {} for e in ("arc", "neo", "lad")}
for e in R:
    for l in open(f"{P}.{e}.jsonl"):
        r = json.loads(l); R[e][r["id"]] = r
n = None
ids = [a for a in sys.argv[2:] if a != "--ids"]
for i in ids:
    print("==", i, cl[i]["class"], cl[i]["sub"], cl[i]["q"])
    for e in R:
        r = R[e][i]; s = json.dumps(r.get("rows") if r["ok"] else r["err"], ensure_ascii=False)
        print("  ", e, len(r["rows"]) if r["ok"] else "ERR", s[:300])
