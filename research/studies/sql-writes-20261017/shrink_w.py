#!/usr/bin/env python3
# REMOVE WHEN: the sql-writes candidates are filed or dropped.
"""shrink_w.py sigs CASES PREFIX            -> signature table of non-AGREE cases (coarse statement shape, WHERE cut)
   shrink_w.py reps CASES PREFIX OUT.jsonl ID...   -> reps file (the named cases, with want class/sub)
   shrink_w.py variants REPS OUT.jsonl     -> every one-row-removed variant of each rep
   shrink_w.py select REPS VARIANTS VPREFIX OUT.jsonl -> per rep the smallest variant still in the wanted class (else the rep itself)"""
import json, re, sys, collections
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from known_w import known
def jl(p): return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
def shape(s, cut=True):
    s = re.sub(r"'[^']*'", "S", s); s = re.sub(r"-?\d+(\.\d+)?", "N", s); s = re.sub(r"\b[abc]\b", "X", s)
    if cut: s = re.sub(r"\bWHERE\b.*", "WHERE ..", s); s = re.sub(r"VALUES .*", "VALUES ..", s)
    return s
def nrows(c): return sum(len(v) for v in c["rows"].values())
def main():
    m = sys.argv[1]
    if m == "sigs":
        cs = {c["id"]: c for c in jl(sys.argv[2])}; cl = jl(sys.argv[3] + ".class.jsonl"); g = collections.defaultdict(list)
        sk = collections.Counter()
        for r in cl:
            if r["class"] != "AGREE" and known(cs[r["id"]]): sk[(r["tmpl"], known(cs[r["id"]]))] += 1; continue
            if r["class"] != "AGREE": g[(r["tmpl"], r["class"], r["sub"].split(";")[0][:30], shape(cs[r["id"]]["arc"]))].append(r["id"])
        for k, v in sorted(g.items(), key=lambda kv: (kv[0][0], -len(kv[1]))): print(len(v), k[0], k[1], k[2], "|", k[3][:110], "|", v[0], v[1] if len(v) > 1 else "")
        print("KNOWN-SKIPPED", dict(sk))
    elif m == "reps":
        cs = {c["id"]: c for c in jl(sys.argv[2])}; cl = {r["id"]: r for r in jl(sys.argv[3] + ".class.jsonl")}
        with open(sys.argv[4], "w") as o:
            for i in sys.argv[5:]:
                c = cs[i]; c["want"] = [cl[i]["class"], cl[i]["sub"]]; o.write(json.dumps(c) + "\n")
    elif m == "variants":
        with open(sys.argv[3], "w") as o:
            for c in jl(sys.argv[2]):
                for t, rows in c["rows"].items():
                    if len(rows) > 1:   # coarse steps first: clear the table, keep one half
                        for nm, keep in (("clr", []), ("lo", rows[:len(rows) // 2]), ("hi", rows[len(rows) // 2:])):
                            v = json.loads(json.dumps(c)); v["rows"][t] = keep; v["id"] = f"{c['id']}~{t}{nm}"; v["base"] = c["id"]; o.write(json.dumps(v) + "\n")
                    elif len(rows) == 1:
                        v = json.loads(json.dumps(c)); v["rows"][t] = []; v["id"] = f"{c['id']}~{t}clr"; v["base"] = c["id"]; o.write(json.dumps(v) + "\n")
                    for j in range(len(rows)):
                        v = json.loads(json.dumps(c)); del v["rows"][t][j]; v["id"] = f"{c['id']}~{t}{j}"; v["base"] = c["id"]; o.write(json.dumps(v) + "\n")
    elif m == "select":
        reps = jl(sys.argv[2]); var = {c["id"]: c for c in jl(sys.argv[3])}; cl = {r["id"]: r for r in jl(sys.argv[4] + ".class.jsonl")}; best = {}
        for i, v in var.items():
            r = cl.get(i)
            if r and [r["class"], r["sub"]] == v_want(reps, v["base"]):
                if v["base"] not in best or nrows(v) < nrows(best[v["base"]]): best[v["base"]] = v
        with open(sys.argv[5], "w") as o:
            for c in reps:
                n = best.get(c["id"]);
                if n: n = dict(n); n["id"] = c["id"]; n["want"] = c["want"]; n.pop("base", None); c = n
                o.write(json.dumps(c) + "\n")
def v_want(reps, base):
    for c in reps:
        if c["id"] == base: return c["want"]
main()
