#!/usr/bin/env python3
"""Second query family: random MATCH shapes, parameters, subqueries, temporal. usage: qgen2.py graph.json SEED OUT.jsonl"""
import json
import random
import sys

gpath, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
g = json.load(open(gpath))
N = len(g["nodes"])
rnd = random.Random(seed * 7919)
qs = []


def add(q, ordered=False, bag=False, params=None):
    d = {"id": f"r2-{len(qs):04d}", "q": q}
    if ordered:
        d["ordered"] = True
    if bag:
        d["bag"] = True
    if params is not None:
        d["params"] = params
    qs.append(d)


LAB = ["", "", "", ":A", ":B", ":C", ":A&B", ":A|B", ":A|C"]
TYP = ["", "", ":R", ":S", ":T", ":R|S", ":R|T"]
NPROP = ["", "", "", " {y: 1}", " {flag: true}", " {name: 'ann'}"]
RPROP = ["", "", "", " {w: 2}", " {k: 'p'}"]


def node(v):
    return f"({v}{rnd.choice(LAB)}{rnd.choice(NPROP)})"


def rel(v, allow_var):
    t = rnd.choice(TYP)
    vl = ""
    if allow_var and rnd.random() < 0.3:
        vl = rnd.choice(["*1..2", "*0..1", "*2", "*..2", "*1..3"])
    p = "" if vl else rnd.choice(RPROP)
    body = f"[{v}{t}{vl}{p}]"
    d = rnd.random()
    if d < 0.4:
        return f"-{body}->"
    if d < 0.7:
        return f"<-{body}-"
    return f"-{body}-"


def path(vars_, rvars, allow_var):
    s = node(vars_[0])
    for i in range(1, len(vars_)):
        s += rel(rvars[i - 1], allow_var) + node(vars_[i])
    return s


for i in range(300):
    hops = rnd.randint(1, 3)
    nv = [f"n{j}" for j in range(hops + 1)]
    rv = [f"r{j}" for j in range(hops)]
    # occasionally repeat a node variable (cycles)
    if hops >= 2 and rnd.random() < 0.2:
        nv[-1] = nv[0]
    p = path(nv, rv, allow_var=True)
    where = ""
    if rnd.random() < 0.4:
        cond = rnd.choice([f"{nv[0]}.id < {rnd.randrange(N)}", f"{nv[-1]}.y >= 2", f"{nv[0]} <> {nv[-1]}", f"{nv[0]}.id = {rnd.randrange(N)}",
                           f"{nv[-1]}.x IS NULL", f"NOT {nv[0]}:A"])
        where = f" WHERE {cond}"
    if rnd.random() < 0.3:
        add(f"MATCH {p}{where} RETURN count(*) AS c")
    elif rnd.random() < 0.5:
        add(f"MATCH {p}{where} RETURN {nv[0]}.id AS a, {nv[-1]}.id AS z, count(*) AS c")
    else:
        add(f"MATCH {p}{where} RETURN " + ", ".join(f"{v}.id AS {v}" for v in dict.fromkeys(nv)))
# two-part patterns sharing variables
for i in range(80):
    p1 = path(["a", "b"], ["r1"], allow_var=False)
    p2 = path(["b", "c"], ["r2"], allow_var=rnd.random() < 0.3)
    sep = rnd.choice([", ", " MATCH ", " OPTIONAL MATCH "])
    add(f"MATCH {p1}{sep}{p2} RETURN a.id AS a, b.id AS b, c.id AS c")
# optional match shapes
for i in range(60):
    p1 = path(["a"], [], allow_var=False)
    p2 = path(["a", "b"], ["r"], allow_var=True)
    w = rnd.choice(["", " WHERE b.y > 1", " WHERE b.id < a.id", " WHERE b:A"])
    add(f"MATCH {p1} OPTIONAL MATCH {p2}{w} RETURN a.id AS a, b.id AS b")
    add(f"MATCH {p1} OPTIONAL MATCH {p2}{w} RETURN a.id AS a, count(b) AS c, count(*) AS s")
# parameters
for v in [{"I": 3}, {"F": 3.0}, "3", None, True, [{"I": 1}, {"I": 3}], [{"F": 2.0}, None], [], {"M": {"a": {"I": 1}}}]:
    add("MATCH (n) WHERE n.x = $p RETURN n.id AS id", params={"p": v})
    add("MATCH (n) WHERE n.x IN $l RETURN n.id AS id", params={"l": v if isinstance(v, list) else [v]})
    add("MATCH (n) WHERE n.y = $p OR n.v = $p RETURN n.id AS id", params={"p": v})
    add("RETURN $p AS p, $p = $p AS e, $p IS NULL AS n", params={"p": v})
    add("MATCH (n:A {x: $p}) RETURN n.id AS id", params={"p": v})
add("UNWIND $rows AS r MATCH (n {id: r.id}) RETURN n.id AS id, r.v AS v", params={"rows": [{"M": {"id": {"I": 1}, "v": "a"}}, {"M": {"id": {"I": 2}, "v": None}}, {"M": {"id": {"I": 999}, "v": "z"}}]})
add("WITH $m AS m RETURN m.a AS a, m.b AS b, keys(m) AS k", params={"m": {"M": {"a": {"I": 1}, "b": None}}}, bag=True)
# subqueries
add("MATCH (a:A) CALL (a) { MATCH (a)-[r]->(b) RETURN b ORDER BY b.id LIMIT 1 } RETURN a.id AS a, b.id AS b")
add("MATCH (a:A) CALL (a) { MATCH (a)-[r]->(b) RETURN count(*) AS c } RETURN a.id AS a, c AS c")
add("MATCH (a:A) CALL (a) { MATCH (a)-->(b) RETURN b.id AS x UNION MATCH (a)<--(b) RETURN b.id AS x } RETURN a.id AS a, x AS x")
add("CALL () { MATCH (n:A) RETURN n UNION ALL MATCH (n:B) RETURN n } RETURN count(*) AS c")
add("MATCH (a) WHERE EXISTS { MATCH (a)-[:R]->(b) WHERE b.y = a.y } RETURN a.id AS a")
add("MATCH (a) WHERE NOT EXISTS { MATCH (a)-->(b:A) } RETURN a.id AS a")
add("MATCH (a) WHERE COUNT { MATCH (a)-->(b) WHERE b.id > a.id } >= 2 RETURN a.id AS a")
add("MATCH (a) RETURN a.id AS a, COLLECT { MATCH (a)-->(b) RETURN DISTINCT b.y } AS ys", bag=True)
add("MATCH (a) RETURN a.id AS a, COUNT { MATCH (a)-->(b) RETURN DISTINCT b } AS d")
add("MATCH (a) WITH a, [(a)-->(b) | b.id] AS bs WHERE size(bs) > 1 RETURN a.id AS a, size(bs) AS s")
add("MATCH (a)-[r]->(b) WITH a, collect(r) AS rs UNWIND rs AS r RETURN a.id AS a, r.eid AS r")
add("MATCH (a) WITH collect(a) AS ns UNWIND ns AS n MATCH (n)-->(m) RETURN count(*) AS c")
add("MATCH (a)-->(b) WITH DISTINCT a ORDER BY a.id LIMIT 5 RETURN a.id AS a", ordered=True)
add("MATCH (a)-->(b) WITH a, count(*) AS c ORDER BY c DESC, a.id LIMIT 5 RETURN a.id AS a, c AS c", ordered=True)
add("MATCH (a)-->(b) RETURN DISTINCT a.y AS y ORDER BY y", ordered=True)
add("MATCH (a)-->(b) RETURN a.y AS y, collect(DISTINCT b.y) AS bys ORDER BY y", ordered=True, bag=True)
add("MATCH (a) RETURN a.y AS y, count(*) AS c ORDER BY c DESC, y SKIP 1 LIMIT 2", ordered=True)
add("MATCH (a)-[*1..2]->(b) WITH a, count(DISTINCT b) AS reach RETURN reach AS r, count(*) AS n ORDER BY r", ordered=True)
add("MATCH p = (a)-[*1..2]->(b) WHERE a.id = 0 RETURN DISTINCT b.id AS b ORDER BY b", ordered=True)
add("MATCH p = (a)-[*1..2]->(b) WHERE a.id < 3 RETURN a.id AS a, length(p) AS l, count(*) AS c")
add("MATCH p = (a)-[*1..2]-(b) WHERE a.id < 3 AND all(n IN nodes(p) WHERE n.id <> 5) RETURN a.id AS a, count(*) AS c")
add("MATCH p = (a)-[rs*1..2]-(b) WHERE a.id < 3 AND none(r IN rs WHERE type(r) = 'S') RETURN a.id AS a, count(*) AS c")
add("MATCH (a)-[r*1..2]->(b) WHERE a.id < 4 RETURN a.id AS a, [x IN r | type(x)] AS ts", bag=False)
add("MATCH (a {id: 0})-[*0..3]-(b) WITH DISTINCT b RETURN count(*) AS c")
add("MATCH (a {id: 1}) OPTIONAL MATCH (a)-[*2..3]->(b) RETURN count(b) AS c, count(DISTINCT b) AS d")
add("MATCH (a)-[r1]->(b)-[r2*1..2]->(c) WHERE a.id < 5 RETURN count(*) AS c")
add("MATCH (a)-[r1*1..2]->(b)-[r2*1..2]->(c) WHERE a.id = 2 RETURN count(*) AS c")
add("MATCH (a)-[r1*1..2]-(b)<-[r2*1..2]-(c) WHERE a.id = 3 RETURN count(*) AS c")
# temporal (string-normalised)
for e in ["toString(date('2024-02-29') + duration('P1Y'))", "toString(date('2024-01-31') + duration('P1M'))",
          "toString(datetime('2024-03-10T12:00:00Z') + duration('PT36H'))", "toString(duration.between(date('2024-01-01'), date('2024-03-15')))",
          "toString(duration.inDays(date('2024-01-01'), date('2024-03-15')))", "date('2024-01-01') < date('2024-01-02')",
          "toString(date({year: 2024, month: 2, day: 30}))", "date('2024-01-01').dayOfWeek", "date('2024-12-30').weekYear",
          "date('2024-12-30').week", "toString(localdatetime('2024-01-01T10:00') + duration({minutes: 90}))",
          "datetime('2024-01-01T10:00:00+02:00') = datetime('2024-01-01T08:00:00Z')", "toString(time('12:00+01:00'))",
          "toString(duration('P1DT2H') * 2)", "toString(duration('PT90M'))", "toString(date('2024-03-15') - duration('P1M15D'))",
          "duration('P1D') = duration('PT24H')", "toString(date.truncate('month', date('2024-03-15')))", "toString(datetime.truncate('hour', datetime('2024-03-15T10:45:30Z')))",
          "date('2024-03-15').quarter", "toString(date('2024-01-01') + duration('PT25H'))"]:
    add(f"RETURN {e} AS r")

with open(out, "w") as fh:
    for d in qs:
        fh.write(json.dumps(d) + "\n")
print(len(qs))
