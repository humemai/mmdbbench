#!/usr/bin/env python3
"""show.py PREFIX ID_OR_CLASS [N]  : query + each engine's answer, with the rows that differ from DuckDB (first 6).  `show.py out/main CANDIDATE 20` lists the first 20 of a class."""
import json, sys, collections
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from compare import jl, canon, ARCV
P, key = sys.argv[1], sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 1
C = [json.loads(l) for l in open(P + ".class.jsonl", encoding="utf-8")]
R = {e: jl(f"{P}.{e}.jsonl") for e in ARCV + ["duck", "lite"]}
sel = [c for c in C if c["id"] == key or c["class"] == key or c["tmpl"] == key][:n]
def fmt(r):
    if not r["ok"]: return "ERR " + r["err"].split("\n")[0][:150]
    rows = [tuple(x[k] for k in sorted(x)) for x in r["rows"]]
    return f"{len(rows)} rows " + str(rows[:4])[:200]
for c in sel:
    print("==", c["id"], c["tmpl"], c["class"], c["sub"]); print("  Q:", c["q"][:300])
    for e in ARCV + ["duck", "lite"]: print(f"  {e:5s}", fmt(R[e][c["id"]]))
    d, a = R["duck"][c["id"]], R["arct"][c["id"]]
    if d["ok"] and a["ok"]:
        cs = lambda r: collections.Counter(tuple(json.dumps(r[k], ensure_ascii=False) for k in sorted(r)) for r in a_ if True)
        ca = collections.Counter(tuple(json.dumps(x[k]) for k in sorted(x)) for x in a["rows"]); cd = collections.Counter(tuple(json.dumps(x[k]) for k in sorted(x)) for x in d["rows"])
        print("  arc-only:", list((ca - cd).items())[:5], " duck-only:", list((cd - ca).items())[:5])
