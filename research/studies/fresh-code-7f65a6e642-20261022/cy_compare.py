#!/usr/bin/env python3
# REMOVE WHEN: see run.sh. cy_compare.py QUERIES NEO.jsonl ARC.jsonl -> prints DIFF / ERRDIFF per query. Cells [type,text]: ints/floats by value, lists recursive, other:* ignored beyond row count; rows sorted unless "ordered".
import json, sys, math
def jl(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        if l.startswith("{"): r = json.loads(l); d[r["id"]] = r
    return d
def norm(c):
    t, v = c
    if t in ("int", "float", "dec"):
        try: x = float(v); return ("n", "nan" if math.isnan(x) else round(x, 9))
        except Exception: return (t, v)
    if t == "list": return ("l", tuple(norm(x) for x in v))
    if t.startswith("other:"): return ("o", "")
    return (t, v)
def rows(r): return [tuple(sorted((k, norm(c)) for k, c in row.items())) for row in r["rows"]]
Q = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
N, A = jl(sys.argv[2]), jl(sys.argv[3])
agree = diff = errdiff = bothe = 0
for q in Q:
    i = q["id"]; n, a = N.get(i), A.get(i)
    if n is None or a is None: print("MISSING", i, n is None, a is None); continue
    if not n["ok"] and not a["ok"]: bothe += 1; continue
    if n["ok"] != a["ok"]:
        errdiff += 1; print("ERRDIFF", i, "|", q["q"][:160], "| neo:", ("ok %d rows %s" % (len(n["rows"]), json.dumps(n["rows"][:3])[:150]) if n["ok"] else n["err"][:140]), "| arc:", ("ok %d rows %s" % (len(a["rows"]), json.dumps(a["rows"][:3])[:150]) if a["ok"] else a["err"][:140])); continue
    rn, ra = rows(n), rows(a)
    if not q.get("ordered"): rn, ra = sorted(rn, key=repr), sorted(ra, key=repr)
    if rn == ra: agree += 1
    else:
        diff += 1; print("DIFF", i, "|", q["q"][:160], "\n   neo:", json.dumps(n["rows"])[:300], "\n   arc:", json.dumps(a["rows"])[:300])
print("AGREE", agree, "DIFF", diff, "ERRDIFF", errdiff, "BOTHERR", bothe, "of", len(Q))
