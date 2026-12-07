#!/usr/bin/env python3
"""show.py PREFIX TMPLPREFIX [N] [CLASS]: first N differing queries with first differing rows (arct vs duck)."""
import json, sys
sys.argv.append("")
P, T, N = sys.argv[1], sys.argv[2], int(sys.argv[3] or 2) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 2
CL = "CANDIDATE"
for a in sys.argv[3:]:
    if a in ("NOTE", "ERR", "UNSUP", "INDEX-SELF", "CANDIDATE"): CL = a
def jl(p): return {json.loads(l)["id"]: json.loads(l) for l in open(p, encoding="utf-8") if l.strip()}
A, D = jl(P + ".arct.jsonl"), jl(P + ".duck.jsonl"); n = 0
for l in open(P + ".class.jsonl", encoding="utf-8"):
    c = json.loads(l)
    if c["class"] != CL or not c["tmpl"].startswith(T): continue
    a, d = A[c["id"]], D[c["id"]]; n += 1
    print("==", c["id"], c["tmpl"], c["sub"]); print("  Q:", c["q"][:300]); print("  S:", c["s"][:300])
    if not a["ok"]: print("  ARC ERR:", a["err"][:300])
    if not d["ok"]: print("  DUCK ERR:", d["err"][:300])
    if a["ok"] and d["ok"]:
        ra, rd = a["rows"], d["rows"]; print("  rows arc/duck:", len(ra), len(rd)); k = 0
        for x, y in zip(ra, rd):
            if x != y and k < 4: print("   ARC ", x, "\n   DUCK", y); k += 1
    if n >= N: break
