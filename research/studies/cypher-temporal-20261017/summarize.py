#!/usr/bin/env python3
"""REMOVE WHEN: the temporal candidates are filed or dropped.
summarize.py -> prints counts per combo for the full run (out/full3) and the minimal-repro table (out/min): Neo4j answer, ArcadeDB answer per build/JDK, SAME/DIFF."""
import json, collections, glob, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
COMBOS = ["main25", "main21", "rel25", "rel21"]
def jl(p):
    d = {}
    for l in open(p):
        if l.strip(): r = json.loads(l); d[r["id"]] = r
    return d
print("== full run: queries.jsonl, Neo4j 2026.08.1 vs ArcadeDB (main = a759246daa 26.11.1-SNAPSHOT, rel = 26.10.2 e5040d0339; 25/21 = JDK)")
nq = sum(1 for _ in open("queries.jsonl")); ne = len({q["id"].split(".")[0] for q in map(json.loads, open("queries.jsonl"))})
print(f"expressions/statements {ne}, queries {nq}")
for c in COMBOS:
    p = f"out/full3.{c}.class.jsonl"
    if not os.path.exists(p): print(c, "missing"); continue
    recs = [json.loads(l) for l in open(p)]
    cnt = collections.Counter(r["class"] for r in recs); sub = collections.Counter(f"{r['class']}/{r['sub']}" for r in recs if r["sub"])
    print(f"{c}: {dict(sorted(cnt.items()))}\n      {dict(sorted(sub.items()))}")
print("\n== minimal repros (m*.v): A = ArcadeDB answer, N = Neo4j answer")
Q = [json.loads(l) for l in open("min.jsonl")]
neo = jl("out/min.neo.jsonl"); arc = {c: jl(f"out/min.arc.{c}.jsonl") for c in COMBOS if os.path.exists(f"out/min.arc.{c}.jsonl")}
cls = {c: {r["id"]: r for r in map(json.loads, open(f"out/min.{c}.class.jsonl"))} for c in arc}
def txt(r):
    if r is None: return "MISSING"
    if not r["ok"]: return "ERR " + r["err"].split(":", 1)[0] + ":" + r["err"].split(":", 1)[-1][:70]
    return " | ".join(",".join(f"{v[0]}:{v[1]}" if isinstance(v[1], str) else str(v) for v in row.values()) for row in r["rows"])[:200]
last = None
for q in Q:
    if q["tmpl"] != last: print(f"\n[{q['tmpl']}]"); last = q["tmpl"]
    st = {c: cls[c][q["id"]]["class"] + ("/" + cls[c][q["id"]]["sub"] if cls[c][q["id"]]["sub"] else "") for c in arc}
    same = len(set(txt(arc[c].get(q["id"])) for c in arc)) == 1
    print(f"  {q['id']} {q['q'][:150]}\n      N: {txt(neo.get(q['id']))}\n      A: {txt(arc['main25'].get(q['id']))}   builds/JDKs identical: {same}   classes: " + ", ".join(f"{c}={st[c]}" for c in arc))
