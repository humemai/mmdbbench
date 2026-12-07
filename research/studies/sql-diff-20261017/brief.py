#!/usr/bin/env python3
"""brief.py PREFIX CLASS [TMPL,TMPL..|-x TMPL,..] [MAXPER]  : one compact block per candidate (query, answers, first differing rows)"""
import json, sys, collections
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from compare import jl, ARCV
P, cls = sys.argv[1], sys.argv[2]; incl = excl = None
if len(sys.argv) > 3:
    if sys.argv[3] == "-x": excl = set(sys.argv[4].split(","))
    else: incl = set(sys.argv[3].split(","))
mx = int(sys.argv[5] if excl else (sys.argv[4] if len(sys.argv) > 4 else 3))
C = [json.loads(l) for l in open(P + ".class.jsonl", encoding="utf-8")]
R = {e: jl(f"{P}.{e}.jsonl") for e in ARCV + ["duck", "lite"]}
seen = collections.Counter()
def rows(r): return collections.Counter(tuple(json.dumps(x[k], ensure_ascii=False) for k in sorted(x)) for x in r["rows"])
for c in C:
    if c["class"] != cls or (incl and c["tmpl"] not in incl) or (excl and c["tmpl"] in excl): continue
    if seen[c["tmpl"]] >= mx: continue
    seen[c["tmpl"]] += 1
    a, d = R["arct"][c["id"]], R["duck"][c["id"]]
    print(f"== {c['id']} {c['tmpl']} {c['sub']}\n   {c['q'][:260]}")
    if a["ok"] and d["ok"]:
        ca, cd = rows(a), rows(d)
        print(f"   arc {len(a['rows'])} rows, duck {len(d['rows'])} rows; arc-only {list((ca-cd).items())[:3]} duck-only {list((cd-ca).items())[:3]}"[:420])
    else: print("   arc", a.get("err", "ok")[:100], "| duck", d.get("err", "ok")[:100])
