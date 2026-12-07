#!/usr/bin/env python3
# REMOVE WHEN: see run.sh. readdiff.py OUTDIR: (1) same case read through http vs http_proj / http_cy and bolt vs bolt_node (ref db); (2) a wire-written record that stores the same v as the reference reads back differently.
import json, sys, collections
d = sys.argv[1]
L = lambda f: [json.loads(l) for l in open(f"{d}/{f}")]
ref = {(r["type"], r["k"]): r["props"] for r in L("dump-ref.jsonl")}
wire = {(r["type"], r["k"], r["path"]): r["props"] for r in L("dump-wire.jsonl")}
R = collections.defaultdict(dict)
for e in L("wire.jsonl"):
    if e["op"] == "read" and "k" in e and e.get("k") is not None: R[(e["db"], e["type"], e["k"], e["path"])][e["proto"]] = e
J = lambda x: json.dumps(x, ensure_ascii=False)
print("== (1) protocol views of the same ref record, v only")
for (db, t, k, p), m in R.items():
    if db != "ref": continue
    for a, b in (("http", "http_proj"), ("http", "http_cy"), ("bolt", "bolt_node")):
        if a in m and b in m and m[a]["v"] != m[b]["v"]: print(f"{t} {k} {a}={J(m[a]['v'])[:150]} | {b}={J(m[b]['v'])[:150]}")
    for a in ("http", "http_proj", "http_cy", "bolt", "bolt_node"):
        if a not in m: print(f"{t} {k} MISSING {a}")
print("== (2) wire-written record, stored v equal to ref, read differently from ref (per protocol)")
for (db, t, k, p), m in R.items():
    if db != "wire": continue
    if wire.get((t, k, p), {}).get("v") != ref.get((t, k), {}).get("v"): continue
    rm = R.get(("ref", t, k, "ref"), {})
    for a, e in m.items():
        if a in rm and e["v"] != rm[a]["v"]: print(f"{t} {k} {p} {a}: wire={J(e['v'])[:150]} | ref={J(rm[a]['v'])[:150]}")
