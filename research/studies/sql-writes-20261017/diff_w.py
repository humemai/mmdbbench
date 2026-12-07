#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""diff_w.py CASES PREFIX ID... : statement, then per table the rows only ArcadeDB has / only the oracle (DuckDB) has, plus the pre rows of that table and ok/count/err."""
import json, sys, collections
cs = {}
for l in open(sys.argv[1]): c = json.loads(l); cs[c["id"]] = c
P = sys.argv[2]
def jl(p):
    try: return {json.loads(l)["id"]: json.loads(l) for l in open(p)}
    except FileNotFoundError: return {}
R = {e: jl(f"{P}.{e}.jsonl") for e in ("arc", "arci", "arcc", "arcci", "duck", "lite")}
def key(r): return json.dumps(r, sort_keys=True)
def norm(rows): return [[int(x) if isinstance(x, float) and x.is_integer() else x for x in r] for r in rows]
for i in sys.argv[3:]:
    c = cs[i]; print("==", i, c["tmpl"], "|", c["arc"]);
    if c["std"] != c["arc"]: print("   std:", c["std"])
    e = {k: R[k].get(i) for k in R}; pre = e["duck"]["pre"]
    for k in ("arc", "arci", "arcc", "duck", "lite"):
        r = e[k]
        if r: print(f"   {k:5s} ok={r['ok']} cnt={r.get('cnt')} nres={r.get('nres')} {str(r.get('err') or '')[:110]}")
    for t in "TUVW":
        a = collections.Counter(map(key, norm(e["arc"]["post"][t]))); d = collections.Counter(map(key, norm(e["duck"]["post"][t])))
        if a != d:
            print(f"   {t} pre   : {pre[t]}"); print(f"   {t} only-arc    : {[json.loads(x) for x in (a - d)]}"); print(f"   {t} only-oracle : {[json.loads(x) for x in (d - a)]}")
