#!/usr/bin/env python3
"""gen.py OUTDIR : seeded graph + paired SQL MATCH / openCypher queries + brute-force oracles."""
import json, random, sys, os
rnd = random.Random(20261018)
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
N = 300; STRS = ["a", "b", "ab", "abc", "", "x y"]; OPS = ["=", "<>", "<", ">", "<=", ">="]
V = []
for vid in range(N):
    v = {"id": vid, "type": ["A", "B", "C"][vid % 3], "g": rnd.randrange(5)}
    if rnd.random() > 0.2: v["i"] = rnd.choice([-3, -1, 0, 0, 1, 1, 2, 2, 3, 5])
    if rnd.random() > 0.2: v["s"] = rnd.choice(STRS)
    V.append(v)
live = list(range(N - 20))
E = []
def mk(t, s, d):
    e = {"eid": len(E), "type": t, "src": s, "dst": d}
    if t in ("R", "R2") and rnd.random() > 0.25: e["w"] = rnd.choice([-1, 0, 1, 2, 3, 5])
    if t == "R" and rnd.random() > 0.3: e["t"] = rnd.choice(["x", "y", ""])
    E.append(e)
for _ in range(500): mk("R", rnd.choice(live), rnd.choice(live))
for _ in range(10): x = rnd.choice(live); mk("R", x, x)
for _ in range(40): e = rnd.choice(E[:500]); mk("R", e["src"], e["dst"])
for _ in range(150): mk("R2", rnd.choice(live), rnd.choice(live))
for _ in range(3): x = rnd.choice(live); mk("R2", x, x)
for _ in range(120): mk("R3", rnd.choice(live), rnd.choice(live))
for _ in range(5): x = rnd.choice(live); mk("R3", x, x)
json.dump({"vertices": V, "edges": E}, open(f"{OUT}/data.json", "w"))
OUTE = {i: [] for i in range(N)}; INE = {i: [] for i in range(N)}
for e in E: OUTE[e["src"]].append(e); INE[e["dst"]].append(e)

def ev(o, c):
    p, op, k = c; x = o.get(p)
    if op == "isnull": return x is None
    if op == "notnull": return x is not None
    if x is None: return False
    return {"=": x == k, "<>": x != k, "<": x < k, ">": x > k, "<=": x <= k, ">=": x >= k}[op]
def tmatch(vid, spec):
    v = V[vid]; t = spec.get("type")
    if t == "A" and v["type"] not in ("A", "B"): return False
    if t in ("B", "C") and v["type"] != t: return False
    return all(ev(v, c) for c in spec.get("f", []))
def lit(k): return "'%s'" % k if isinstance(k, str) else str(k)
def csql(c, pre=""):
    p, op, k = c
    return f"{p} is null" if op == "isnull" else f"{p} is not null" if op == "notnull" else f"{p} {op} {lit(k)}"
def ccy(c, al):
    p, op, k = c
    return f"{al}.{p} IS NULL" if op == "isnull" else f"{al}.{p} IS NOT NULL" if op == "notnull" else f"{al}.{p} {op} {lit(k)}"
def rfilter(pr=0.4):
    if rnd.random() > pr: return []
    fs = []
    for _ in range(rnd.choice([1, 1, 2])):
        r = rnd.random()
        if r < .5: fs.append(("i", rnd.choice(OPS), rnd.choice([-1, 0, 1, 2, 3])))
        elif r < .7: fs.append(("g", rnd.choice(OPS), rnd.randrange(5)))
        elif r < .85: fs.append(("s", rnd.choice(["=", "<>"]), rnd.choice(STRS)))
        else: fs.append((rnd.choice(["i", "s"]), rnd.choice(["isnull", "notnull"]), None))
    return fs
def rspec(start=False):
    t = rnd.choice(["A", "B", "C", "V"] if start else [None, None, "A", "B", "C"])
    return {"type": t, "f": rfilter()}
def sqlnode(s, al, extra=""):
    parts = []
    if s.get("type"): parts.append(f"type: {s['type']}")
    parts.append(f"as: {al}")
    if s["f"]: parts.append("where: (" + " AND ".join(csql(c) for c in s["f"]) + ")")
    if extra: parts.append(extra)
    return "{" + ", ".join(parts) + "}"
def cynode(s, al):
    t = s.get("type"); return f"({al}" + (f":{t}" if t and t != "V" else "") + ")"
def cywhere(specs, als, extra=()):
    cs = [ccy(c, al) for s, al in zip(specs, als) for c in s["f"]] + list(extra)
    return (" WHERE " + " AND ".join(cs)) if cs else ""
def expand(v, d, et, lang):
    res = []
    if d in ("out", "both"): res += [(e, e["dst"]) for e in OUTE[v] if e["type"] == et]
    if d in ("in", "both"):
        for e in INE[v]:
            if e["type"] == et:
                if d == "both" and lang == "cy" and e["src"] == e["dst"]: continue
                res.append((e, e["src"]))
    return res
def chain_rows(nodes, steps, lang, cap=20000):
    rows = []
    def rec(i, b, used):
        if len(rows) > cap: return
        if i == len(steps): rows.append(tuple(b)); return
        d, et = steps[i]
        for e, o in expand(b[-1], d, et, lang):
            if lang == "cy" and e["eid"] in used: continue
            if tmatch(o, nodes[i + 1]): rec(i + 1, b + [o], used | {e["eid"]})
    for v in range(N):
        if tmatch(v, nodes[0]): rec(0, [v], frozenset())
    return rows
def dstr(d, et, lang):
    if lang == "sql": return f".{d}('{et}')"
    return {"out": f"-[:{et}]->", "in": f"<-[:{et}]-", "both": f"-[:{et}]-"}[d]
AL = "abcde"
Q = []   # dicts: id, shape, sql, cy, osql, ocy, ordered
def add(shape, sql, cy, osql, ocy, ordered=False):
    if osql is None or ocy is None: return
    Q.append({"id": f"q{len(Q):04d}", "shape": shape, "sql": sql, "cy": cy, "osql": osql, "ocy": ocy, "ordered": ordered})

# ---- chains (1-3 hops) with tails
for _ in range(700):
    k = rnd.choice([1, 1, 2, 2, 3]); nodes = [rspec(True)] + [rspec() for _ in range(k)]
    steps = [(rnd.choice(["out", "out", "in", "in", "both"] if k < 3 else ["out", "in", "out", "in", "both"]), rnd.choice(["R", "R", "R2", "R3"])) for _ in range(k)]
    rs, rc = chain_rows(nodes, steps, "sql"), chain_rows(nodes, steps, "cy")
    if len(rs) > 20000 or len(rc) > 20000: continue
    als = AL[:k + 1]
    sql = "MATCH " + sqlnode(nodes[0], als[0]) + "".join(dstr(d, et, "sql") + sqlnode(nodes[i + 1], als[i + 1]) for i, (d, et) in enumerate(steps))
    cy = "MATCH " + cynode(nodes[0], als[0]) + "".join(dstr(d, et, "cy") + cynode(nodes[i + 1], als[i + 1]) for i, (d, et) in enumerate(steps)) + cywhere(nodes, als)
    full = ", ".join(f"{a}.id AS {a}" for a in als); fsql = ", ".join(f"{a}.id as {a}" for a in als)
    r = rnd.random(); shape = f"chain{k}"
    if r < .55: add(shape, sql + " RETURN " + fsql, cy + " RETURN " + full, rs, rc)
    elif r < .70:
        l = als[-1]; shape += "+distinct"
        add(shape, sql + f" RETURN DISTINCT {l}.id as {l}", cy + f" RETURN DISTINCT {l}.id AS {l}", sorted({(x[-1],) for x in rs}), sorted({(x[-1],) for x in rc}))
    elif r < .85:
        shape += "+count"; add(shape, sql + " RETURN count(*) as cnt", cy + " RETURN count(*) AS cnt", [(len(rs),)], [(len(rc),)])
    else:
        lim = rnd.choice([1, 3, 10]); sk = rnd.choice([0, 0, 2]); shape += "+order"
        ob = ", ".join(als); tail_s = f" ORDER BY {ob}" + (f" SKIP {sk}" if sk else "") + f" LIMIT {lim}"
        add(shape, sql + " RETURN " + fsql + tail_s, cy + " RETURN " + full + tail_s, sorted(rs)[sk:sk + lim], sorted(rc)[sk:sk + lim], True)

# ---- edge alias filtered
for _ in range(150):
    d = rnd.choice(["out", "in"]); et = rnd.choice(["R", "R", "R2"]); na, nb = rspec(True), rspec()
    ef = []
    for _ in range(rnd.choice([1, 1, 2])):
        r = rnd.random()
        ef.append(("w", rnd.choice(OPS), rnd.choice([-1, 0, 1, 2, 3])) if r < .6 else (("t", rnd.choice(["=", "<>"]), rnd.choice(["x", "y", ""])) if et == "R" else ("w", "isnull", None)))
    rows = []
    for v in range(N):
        if not tmatch(v, na): continue
        for e, o in expand(v, d, et, "sql"):
            if all(ev(e, c) for c in ef) and tmatch(o, nb): rows.append((v, e["eid"], o))
    if len(rows) > 20000: continue
    sd, ed = ("outE", "inV") if d == "out" else ("inE", "outV")
    sql = ("MATCH " + sqlnode(na, "a") + f".{sd}('{et}')" + "{as: e, where: (" + " AND ".join(csql(c) for c in ef) + ")}" + f".{ed}()" + sqlnode(nb, "b") + " RETURN a.id as a, e.eid as e, b.id as b")
    cy = ("MATCH " + cynode(na, "a") + dstr(d, et, "cy").replace("[", "[e") + cynode(nb, "b") + cywhere([na, nb], "ab", [ccy(c, "e") for c in ef]) + " RETURN a.id AS a, e.eid AS e, b.id AS b")
    add("edgealias", sql, cy, rows, rows)

# ---- optional
for _ in range(120):
    d = rnd.choice(["out", "in", "both"]); et = rnd.choice(["R", "R2", "R3"]); na, nb = rspec(True), rspec()
    rows = []
    for v in range(N):
        if not tmatch(v, na): continue
        ms = [o for e, o in expand(v, d, et, "sql") if tmatch(o, nb)]; rows += [(v, o) for o in ms] or [(v, None)]
    rc = []
    for v in range(N):
        if not tmatch(v, na): continue
        ms = [o for e, o in expand(v, d, et, "cy") if tmatch(o, nb)]; rc += [(v, o) for o in ms] or [(v, None)]
    sql = "MATCH " + sqlnode(na, "a") + dstr(d, et, "sql") + sqlnode(nb, "b", "optional: true") + " RETURN a.id as a, b.id as b"
    wa = cywhere([na], "a"); wb = cywhere([nb], "b")
    cy = "MATCH " + cynode(na, "a") + wa + " OPTIONAL MATCH (a)" + dstr(d, et, "cy") + cynode(nb, "b") + wb + " RETURN a.id AS a, b.id AS b"
    add("optional", sql, cy, rows, rc)
for _ in range(60):
    d1, d2 = rnd.choice(["out", "in"]), rnd.choice(["out", "in"]); e1, e2 = rnd.sample(["R", "R2", "R3"], 2); na, nb, nc = rspec(True), rspec(), rspec()
    rows = []
    for v in range(N):
        if not tmatch(v, na): continue
        bs = [o for e, o in expand(v, d1, e1, "sql") if tmatch(o, nb)] or [None]
        cs = [o for e, o in expand(v, d2, e2, "sql") if tmatch(o, nc)] or [None]
        rows += [(v, b, c) for b in bs for c in cs]
    if len(rows) > 20000: continue
    sql = "MATCH " + sqlnode(na, "a") + ", {as: a}" + dstr(d1, e1, "sql") + sqlnode(nb, "b", "optional: true") + ", {as: a}" + dstr(d2, e2, "sql") + sqlnode(nc, "c", "optional: true") + " RETURN a.id as a, b.id as b, c.id as c"
    cy = "MATCH " + cynode(na, "a") + cywhere([na], "a") + " OPTIONAL MATCH (a)" + dstr(d1, e1, "cy") + cynode(nb, "b") + cywhere([nb], "b") + " OPTIONAL MATCH (a)" + dstr(d2, e2, "cy") + cynode(nc, "c") + cywhere([nc], "c") + " RETURN a.id AS a, b.id AS b, c.id AS c"
    add("optional2", sql, cy, rows, rows)

# ---- NOT patterns
def has_edge(a, b, d, et):
    return any(e["type"] == et and ((d == "out" and e["src"] == a and e["dst"] == b) or (d == "in" and e["src"] == b and e["dst"] == a)) for e in OUTE[a] + INE[a])
for _ in range(150):
    d1, d2 = rnd.choice(["out", "in"]), rnd.choice(["out", "in"]); e1, e2 = rnd.choice(["R", "R2", "R3"]), rnd.choice(["R", "R2", "R3"]); na, nb = rspec(True), rspec()
    rs = [r for r in chain_rows([na, nb], [(d1, e1)], "sql") if not has_edge(r[0], r[1], d2, e2)]
    rc = [r for r in chain_rows([na, nb], [(d1, e1)], "cy") if not has_edge(r[0], r[1], d2, e2)]
    sql = "MATCH " + sqlnode(na, "a") + dstr(d1, e1, "sql") + sqlnode(nb, "b") + ", NOT {as: a}" + dstr(d2, e2, "sql") + "{as: b} RETURN a.id as a, b.id as b"
    nt = "(a)" + dstr(d2, e2, "cy") + "(b)"
    cy = "MATCH " + cynode(na, "a") + dstr(d1, e1, "cy") + cynode(nb, "b") + cywhere([na, nb], "ab", [f"NOT {nt}"]) + " RETURN a.id AS a, b.id AS b"
    add("not", sql, cy, rs, rc)
for _ in range(80):
    d2 = rnd.choice(["out", "in"]); e2 = rnd.choice(["R", "R2", "R3"]); t = rnd.choice(["A", "B", "C"]); na = rspec(True)
    rows = [(v,) for v in range(N) if tmatch(v, na) and not any(tmatch(o, {"type": t}) for e, o in expand(v, d2, e2, "sql"))]
    sql = "MATCH " + sqlnode(na, "a") + f", NOT {{as: a}}{dstr(d2, e2, 'sql')}{{type: {t}}} RETURN a.id as a"
    cy = "MATCH " + cynode(na, "a") + cywhere([na], "a", [f"NOT (a){dstr(d2, e2, 'cy')}(:{t})"]) + " RETURN a.id AS a"
    add("not_anon", sql, cy, rows, rows)

# ---- variable length
def reach(v, d, et, k, lang):
    out = set()
    def rec(x, depth, used):
        if depth >= 1: out.add(x)
        if depth == k: return
        for e, o in expand(x, d, et, lang):
            if lang == "cy" and e["eid"] in used: continue
            rec(o, depth + 1, used | {e["eid"]})
    rec(v, 0, frozenset()); return out
for i in range(220):
    d = rnd.choice(["out", "in", "both"]); et = rnd.choice(["R", "R2", "R3"]); k = rnd.choice([1, 2, 3, 4]); na, nb = rspec(True), rspec()
    if et == "R" and d == "both" and k > 3: k = 3
    rs, rc = [], []
    for v in range(N):
        if not tmatch(v, na): continue
        rs += [(v, o) for o in sorted(reach(v, d, et, k, "sql")) if tmatch(o, nb)]
        rc += [(v, o) for o in sorted(reach(v, d, et, k, "cy")) if tmatch(o, nb)]
    wh = " AND ".join(["$depth >= 1"] + [csql(c) for c in nb["f"]])
    mode = "while: ($depth < %d)" % k if i % 2 == 0 else "maxDepth: %d" % k
    t = f"type: {nb['type']}, " if nb.get("type") else ""
    sql = "MATCH " + sqlnode(na, "a") + dstr(d, et, "sql") + "{" + t + f"as: b, {mode}, where: ({wh})" + "} RETURN DISTINCT a.id as a, b.id as b"
    cyr = {"out": f"-[:{et}*1..{k}]->", "in": f"<-[:{et}*1..{k}]-", "both": f"-[:{et}*1..{k}]-"}[d]
    cy = "MATCH " + cynode(na, "a") + cyr + cynode(nb, "b") + cywhere([na, nb], "ab") + " RETURN DISTINCT a.id AS a, b.id AS b"
    add("varlen_" + ("while" if i % 2 == 0 else "maxDepth"), sql, cy, rs, rc)

with open(f"{OUT}/queries.jsonl", "w") as o:
    for q in Q:
        o.write(json.dumps({"id": q["id"] + ".sql", "lang": "sql", "q": q["sql"]}) + "\n")
        o.write(json.dumps({"id": q["id"] + ".cy", "lang": "opencypher", "q": q["cy"]}) + "\n")
json.dump(Q, open(f"{OUT}/oracle.json", "w"))
from collections import Counter
print("pairs", len(Q), dict(Counter(q["shape"].split("+")[0] for q in Q)))
