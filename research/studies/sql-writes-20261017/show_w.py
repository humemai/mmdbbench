#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""show_w.py CASES PREFIX [ID ... | -t TMPL -n N]: print the statement, the start rows and each engine's result (changed tables only)."""
import json, sys
cs = {}
for l in open(sys.argv[1]): c = json.loads(l); cs[c["id"]] = c
P = sys.argv[2]
def jl(p):
    try: return {json.loads(l)["id"]: json.loads(l) for l in open(p)}
    except FileNotFoundError: return {}
R = {e: jl(f"{P}.{e}.jsonl") for e in ("arc", "arci", "arcc", "arcci", "duck", "lite")}
cl = jl(f"{P}.class.jsonl"); a = sys.argv[3:]
if a and a[0] == "-t":
    t = a[1]; n = int(a[3]) if len(a) > 3 else 5
    ids = [i for i, c in cl.items() if c["tmpl"] == t and c["class"] in ("CANDIDATE", "INDEX-SELF")][:n]
else: ids = a
for i in ids:
    c = cs[i]; print("=" * 5, i, c["tmpl"], cl.get(i, {}).get("class"), cl.get(i, {}).get("sub")); print("ARC:", c["arc"]); print("STD:", c["std"])
    pre = R["duck"][i]["pre"]
    for e in ("arc", "arci", "arcc", "duck", "lite"):
        r = R[e].get(i)
        if not r: continue
        ch = {t: sorted(r["post"][t], key=repr) for t in "TUVW" if sorted(r["post"][t], key=repr) != sorted(pre[t], key=repr)}
        print(f"  {e:5s} ok={r['ok']} cnt={r.get('cnt')} nres={r.get('nres')} err={str(r.get('err'))[:100]} changed={ch if len(json.dumps(ch)) < 700 else '...'}")
    print("  PRE T:", pre["T"], "U:", pre["U"][:3] if "U" in pre else "")
