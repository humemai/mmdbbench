#!/usr/bin/env python3
"""compare.py : each run's rows vs brute-force oracle; writes out/mismatch.json and out/stats.json"""
import json, re, sys, glob, os
from collections import Counter, defaultdict
Q = json.load(open("data/oracle.json")); QB = {q["id"]: q for q in Q}
runs = sorted(os.path.basename(p)[:-6] for p in glob.glob("out/*_*.jsonl"))
def cols(q): return re.findall(r"AS (\w+)", q["cy"].split(" RETURN ")[1].split(" ORDER BY")[0])
def norm(rows, cs):
    return [tuple(r.get(c) for c in cs) for r in rows]
def canon(t): return tuple((x if x is None else int(x)) for x in t)
stats = defaultdict(Counter); mism = defaultdict(list); errs = defaultdict(Counter)
sql_eq_cy = Counter()
for q in Q: sql_eq_cy[(q["shape"].split("+")[0], q["osql"] == q["ocy"] or q["ordered"] and q["osql"] == q["ocy"])] += 1
res = {}
for r in runs:
    for line in open(f"out/{r}.jsonl"):
        o = json.loads(line); res[(r, o["id"])] = o
for r in runs:
    for q in Q:
        cs = cols(q)
        for lang, key, orc in (("sql", "osql", q["osql"]), ("cy", "ocy", q["ocy"])):
            o = res.get((r, q["id"] + "." + lang)); sh = q["shape"].split("+")[0]
            if o is None: continue
            tag = f"{r}|{lang}"
            if not o["ok"]:
                stats[tag]["error"] += 1; errs[tag][(sh, o["err"][:110])] += 1; continue
            got = [canon(t) for t in norm(o["rows"], cs)]; exp = [canon(t) for t in orc]
            same = got == exp if q["ordered"] else Counter(got) == Counter(exp)
            stats[tag]["ok" if same else "mismatch"] += 1
            if not same:
                mism[tag].append({"id": q["id"], "shape": q["shape"], "q": q[lang if lang == "sql" else "cy"], "got_n": len(got), "exp_n": len(exp),
                    "extra": [list(k) for k in (Counter(got) - Counter(exp)).keys()][:5], "missing": [list(k) for k in (Counter(exp) - Counter(got)).keys()][:5]})
# cross-run (index vs no index) disagreement
cross = Counter()
for lang in ("sql", "cy"):
    for jar in ("main", "rel"):
        a, b = f"{jar}_noidx", f"{jar}_idx"
        if a in runs and b in runs:
            for q in Q:
                x, y = res.get((a, q["id"] + "." + lang)), res.get((b, q["id"] + "." + lang))
                if x and y and x["ok"] and y["ok"]:
                    cs = cols(q); f = lambda o: sorted(map(canon, norm(o["rows"], cs)), key=str) if not q["ordered"] else list(map(canon, norm(o["rows"], cs)))
                    if f(x) != f(y): cross[(jar, lang)] += 1
byshape = defaultdict(Counter)
for tag, ms in mism.items():
    for m in ms: byshape[tag][m["shape"].split("+")[0]] += 1
json.dump({"pairs": len(Q), "runs": runs, "stats": {k: dict(v) for k, v in stats.items()}, "mismatch_by_shape": {k: dict(v) for k, v in byshape.items()},
           "errors": {k: [[a, b, n] for (a, b), n in v.most_common()] for k, v in errs.items()}, "idx_vs_noidx_disagree": {f"{a}|{b}": n for (a, b), n in cross.items()},
           "oracle_sql_ne_cy": {f"{a}": n for (a, b), n in sql_eq_cy.items() if not b}}, open("out/stats.json", "w"), indent=1)
json.dump(mism, open("out/mismatch.json", "w"), indent=1)
print(json.dumps(json.load(open("out/stats.json")), indent=1))
