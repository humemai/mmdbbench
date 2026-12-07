#!/usr/bin/env python3
# REMOVE WHEN: see run_all.sh. cytable.py -> markdown table of the issue559.jsonl cases: Neo4j, base, head, fixed. Rows are sorted, cells as values.
import json, sys, os
H = os.path.dirname(os.path.abspath(__file__)); L = H + "/logs"; B, T = sys.argv[1], sys.argv[2]
def jl(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        if l.startswith("{"): r = json.loads(l); d[r["id"]] = r
    return d
def cell(c):
    t, v = c
    if t == "list": return "[" + ",".join(cell(x) for x in v) + "]"
    if t == "null": return "null"
    return v
def show(r):
    if r is None: return "MISSING"
    if not r["ok"]: return "ERR " + r["err"].split("\n")[0][:70].replace("|", "/")
    rows = sorted("(" + ",".join(cell(c) for _, c in sorted(row.items())) + ")" for row in r["rows"])
    return str(len(rows)) + " rows " + " ".join(rows)
def key(r):
    if r is None: return None
    if not r["ok"]: return ("err",)
    return tuple(sorted(tuple(sorted((k, json.dumps(c)) for k, c in row.items())) for row in r["rows"]))
Q = [json.loads(l) for l in open(H + "/issue559.jsonl")]
N, A, P = jl(L + "/neo-issue559.jsonl"), jl(L + "/arc-issue559-%s.jsonl" % B), jl(L + "/arc-issue559-%s.jsonl" % T)
print("| case | statement | Neo4j (expected) | base %s | PR %s | base ok | PR ok |" % (B, T)); print("|---|---|---|---|---|---|---|")
for q in Q:
    if q["id"] == "setup": continue
    n, a, p = N.get(q["id"]), A.get(q["id"]), P.get(q["id"])
    ok = lambda x: "yes" if key(x) == key(n) else "NO"
    print("| %s | `%s` | %s | %s | %s | %s | %s |" % (q["id"], q["q"].replace("|", "/"), show(n), show(a), show(p), ok(a), ok(p)))
