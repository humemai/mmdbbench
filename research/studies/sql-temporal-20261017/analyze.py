#!/usr/bin/env python3
"""REMOVE WHEN: the sql-temporal candidates are filed or dropped.
analyze.py PREFIX DATA TMPLPREFIX [MAXROWS]: for each CANDIDATE query of the template, list the differing rows (after canonicalisation) with the source row of E.
Cluster key printed first so rows of one root cause can be grouped by eye."""
import json, sys, importlib.util
spec = importlib.util.spec_from_file_location("cmp_norm", "norm.py");
P, DATA, T = sys.argv[1], sys.argv[2], sys.argv[3]; MAXR = int(sys.argv[4]) if len(sys.argv) > 4 else 12
sys.path.insert(0, ".")
from norm import norm
E = {r["id"]: r for r in json.load(open(DATA))["E"]}
def jl(p): return {json.loads(l)["id"]: json.loads(l) for l in open(p, encoding="utf-8") if l.strip()}
A, D = jl(P + ".arct.jsonl"), jl(P + ".duck.jsonl"); shown = 0; seen = set()
for l in open(P + ".class.jsonl", encoding="utf-8"):
    c = json.loads(l)
    if c["class"] != "CANDIDATE" or not c["tmpl"].startswith(T): continue
    a, d = A[c["id"]], D[c["id"]]
    if not (a["ok"] and d["ok"]): continue
    da = {r.get("id"): r for r in a["rows"]}; dd = {r.get("id"): r for r in d["rows"]}
    if "v" not in next(iter(a["rows"] or [{}]), {}) and "v" not in next(iter(d["rows"] or [{}]), {}):   # id-list query: show ids only in one side
        for i in sorted(set(da) ^ set(dd)):
            if shown < MAXR and (c["tmpl"], i) not in seen: seen.add((c["tmpl"], i)); shown += 1; print(c["tmpl"], "ID", i, "arc" if i in da else "duck", "ONLY |", c["q"][:110], "|", {k: v for k, v in E[i].items() if k != "id"})
        continue
    for i in sorted(da):
        if i in dd and norm(da[i].get("v")) != norm(dd[i].get("v")) and shown < MAXR:
            shown += 1; print(c["tmpl"], "ID", i, "ARC", da[i].get("v"), "DUCK", dd[i].get("v"), "|", c["q"].split("FROM")[0][:80], "|", {k: v for k, v in E[i].items() if k != "id"})
