#!/usr/bin/env python3
"""show_w.py PREFIX ID...   print setup, query and each engine's outcome for cases; summary mode: show_w.py PREFIX --sum"""
import json, sys, collections
P = sys.argv[1]
cls = {}
for l in open(f"{P}.class.jsonl"):
    r = json.loads(l); cls[r["id"]] = r
R = {}
for e in ("arc", "arcauto", "neo", "lad"):
    R[e] = {}
    for l in open(f"{P}.{e}.jsonl"):
        r = json.loads(l); R[e][r["id"]] = r
def g(r):
    ns = sorted(json.dumps([sorted(n["l"] or []), n["p"]], sort_keys=True) for n in r.get("nodes", []))
    rs = sorted(json.dumps([x["t"], sorted(x["al"] or []), x["ap"], sorted(x["bl"] or []), x["bp"], x["rp"]], sort_keys=True) for x in r.get("rels", []))
    return ns, rs
if sys.argv[2] == "--sum":
    grp = collections.defaultdict(list)
    for i, c in cls.items():
        if c["class"] in ("CANDIDATE", "NEO_ONLY", "NOTE") : grp[(c["class"], c["sub"].split(" ")[0] if c["class"] != "NOTE" else c["sub"], c["tmpl"].split("+")[0], (c["arc_err"] or "")[:30], (c["neo_err"] or "")[:30])].append(i)
    for k, v in sorted(grp.items()): print(len(v), k, v[:2])
    sys.exit()
for i in sys.argv[2:]:
    c = cls[i]; print("=" * 100); print(i, c["class"], c["sub"], c["flags"]); print("SETUP", c["setup"]); print("Q    ", c["q"])
    for e in ("arc", "arcauto", "neo", "lad"):
        r = R[e][i]; print(f"-- {e}: ok={r.get('ok')} err={(r.get('err') or r.get('setup_err') or '')[:140]}")
        if r.get("ok"): print("   rows:", json.dumps(r["rows"])[:300])
        if "nodes" in r:
            ns, rs = g(r); print("   nodes:", *ns, sep="\n      "); print("   rels:", *rs, sep="\n      ")
