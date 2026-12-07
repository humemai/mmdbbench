#!/usr/bin/env python3
"""Query sets for the differential. usage: qgen.py graph.json SEED OUTDIR
Writes match.jsonl, where.jsonl, agg.jsonl, proj.jsonl, write.jsonl into OUTDIR.
Every column is aliased. "ordered" means compare as a sequence; "bag" means lists inside values are compared as multisets.
"""
import json
import os
import random
import sys

gpath, seed, outdir = sys.argv[1], int(sys.argv[2]), sys.argv[3]
g = json.load(open(gpath))
N = len(g["nodes"])
rnd = random.Random(seed)
os.makedirs(outdir, exist_ok=True)
SMALL = N <= 15

sets = {k: [] for k in ("match", "where", "agg", "proj", "write")}


def add(set_, q, ordered=False, bag=False, readback=None, params=None):
    d = {"id": f"{set_}-{len(sets[set_]):04d}", "q": q}
    if ordered:
        d["ordered"] = True
    if bag:
        d["bag"] = True
    if readback:
        d["readback"] = readback
    if params:
        d["params"] = params
    sets[set_].append(d)


def nid():
    return rnd.randrange(N)


LABS = "[l IN ['A','B','C','D'] WHERE l IN labels({v})]"

# ---------------------------------------------------------------- 1. MATCH patterns
M = "match"
pats = [
    "(a)-[r]->(b)", "(a)<-[r]-(b)", "(a)-[r]-(b)", "(a:A)-[r]->(b)", "(a)-[r:R]->(b:B)", "(a:A)-[r:R|S]->(b)",
    "(a)-[r:T]-(b:C)", "(a:A:B)-[r]-(b)", "(a)-[r]->(a)", "(a)-[r]-(a)", "(a:B)<-[r:S]-(b:A)", "(a)-[r:R|T]-(b)",
    "(a {name: 'ann'})-[r]->(b)", "(a:A {x: 3})-[r]-(b)", "(a {x: 3.0})-[r]->(b)", "(a {x: '3'})-[r]->(b)",
    "(a)-[r {w: 2}]->(b)", "(a)-[r {w: 2.0}]->(b)", "(a)-[r:R {k: 'p'}]-(b)", "(a)-[r {k: ''}]->(b)",
    "(a:A|B)-[r]->(b)", "(a:!A)-[r]->(b)", "(a:A&B)-[r]->(b)", "(a:A|C)-[r:S]-(b:!C)", "(a:%)-[r]->(b)",
    "(a)-[r:!R]->(b)", "(a)-[r:R|S|T]->(b:A|B)",
]
for p in pats:
    add(M, f"MATCH {p} RETURN a.id AS a, r.eid AS r, b.id AS b")
    add(M, f"MATCH {p} RETURN count(*) AS c")
add(M, "MATCH (a)-[r1]->(b)-[r2]->(c) RETURN a.id AS a, r1.eid AS r1, b.id AS b, r2.eid AS r2, c.id AS c")
add(M, "MATCH (a)-[r1]-(b)-[r2]-(c) RETURN a.id AS a, r1.eid AS r1, b.id AS b, r2.eid AS r2, c.id AS c")
add(M, "MATCH (a)-[r1]-(b)-[r2]-(a) RETURN a.id AS a, r1.eid AS r1, b.id AS b, r2.eid AS r2")
add(M, "MATCH (a)-[r1]->(b)<-[r2]-(a) RETURN a.id AS a, r1.eid AS r1, b.id AS b, r2.eid AS r2")
add(M, "MATCH (a)-[r1:R]->(b)-[r2:R]->(c)-[r3:R]->(a) RETURN a.id AS a, b.id AS b, c.id AS c, r1.eid AS r1")
add(M, "MATCH (a)-->(b), (b)-->(c) RETURN a.id AS a, b.id AS b, c.id AS c")
add(M, "MATCH (a)-[r1]->(b), (b)-[r2]->(c) RETURN count(*) AS n")
add(M, "MATCH (a)-[r1]->(b) MATCH (b)-[r2]->(c) RETURN count(*) AS n")
add(M, "MATCH (a)-[r1]-(b), (c)-[r2]-(d) WHERE a.id = 1 AND c.id = 1 RETURN r1.eid AS r1, r2.eid AS r2, b.id AS b, d.id AS d")
add(M, "MATCH (a)-[r1]-(b) MATCH (c)-[r2]-(d) WHERE a.id = 1 AND c.id = 1 RETURN r1.eid AS r1, r2.eid AS r2, b.id AS b, d.id AS d")
add(M, "MATCH (a), (b) WHERE a.id < 3 AND b.id < 3 RETURN a.id AS a, b.id AS b")
add(M, "MATCH (a)-[r]->(b) WHERE a = b RETURN a.id AS a, r.eid AS r")
add(M, "MATCH (a)-[r]->(b) WHERE a <> b RETURN count(*) AS c")
add(M, "MATCH (a)-[r]->(b)-[s]->(a) WHERE a.id <= b.id RETURN a.id AS a, b.id AS b, r.eid AS r, s.eid AS s")
add(M, "MATCH (n) RETURN n.id AS id, " + LABS.format(v="n") + " AS labs")
add(M, "MATCH (n:A) RETURN n.id AS id")
add(M, "MATCH (n:A:B) RETURN n.id AS id")
add(M, "MATCH (n:A:C) RETURN n.id AS id")
add(M, "MATCH (n) WHERE n:A RETURN n.id AS id")
add(M, "MATCH (n) WHERE n:A OR n:B RETURN n.id AS id")
add(M, "MATCH (n) WHERE NOT n:A RETURN n.id AS id")
add(M, "MATCH (n) WHERE n:A AND NOT n:B RETURN n.id AS id")
add(M, "MATCH (n) WHERE n:A:B RETURN n.id AS id")
add(M, "MATCH (n) WHERE size(labels(n)) = 0 RETURN n.id AS id")
add(M, "MATCH (n) RETURN size(labels(n)) AS s, count(*) AS c")
add(M, "MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS c")
add(M, "MATCH (a)-[r]->(b) RETURN startNode(r).id AS s, endNode(r).id AS e, r.eid AS r")
add(M, "MATCH (a)-[r]-(b) RETURN startNode(r).id AS s, endNode(r).id AS e, a.id AS a, b.id AS b, r.eid AS r")
add(M, "MATCH (a)-[r]->(b) WHERE type(r) = 'S' RETURN r.eid AS r")
add(M, "MATCH (a)-[r]->(b) WHERE type(r) IN ['R', 'T'] AND b:A RETURN r.eid AS r")
# variable length
for a in sorted({0, 1, 2, nid(), nid()}):
    add(M, f"MATCH (a {{id: {a}}})-[*1..3]->(b) RETURN b.id AS b")
    add(M, f"MATCH (a {{id: {a}}})-[*0..2]->(b) RETURN b.id AS b")
    add(M, f"MATCH (a {{id: {a}}})-[*0..2]-(b) RETURN b.id AS b")
    add(M, f"MATCH p = (a {{id: {a}}})-[*1..3]-(b) RETURN b.id AS b, length(p) AS len")
    add(M, f"MATCH (a {{id: {a}}})-[rs:R*1..3]->(b) RETURN [r IN rs | r.eid] AS rs, b.id AS b")
    add(M, f"MATCH (a {{id: {a}}})-[rs:R|S*2]-(b) RETURN [r IN rs | r.eid] AS rs, b.id AS b")
    add(M, f"MATCH (a {{id: {a}}})-[rs*0..1]->(b) RETURN size(rs) AS s, b.id AS b")
    add(M, f"MATCH (a {{id: {a}}})-[rs*1..2 {{k: 'p'}}]->(b) RETURN [r IN rs | r.eid] AS rs, b.id AS b")
    add(M, f"MATCH (a {{id: {a}}})-[*2..2]->(b) RETURN count(*) AS c, count(DISTINCT b) AS d")
    add(M, f"MATCH (a {{id: {a}}})-[*..2]->(b) RETURN count(*) AS c")
    add(M, f"MATCH (a {{id: {a}}})-[*3]-(b) RETURN count(*) AS c")
    add(M, f"MATCH (a {{id: {a}}})-[*1..3]->(b)-[:S]->(c) RETURN c.id AS c")
    add(M, f"MATCH (a {{id: {a}}})-[rs*1..2]->(b) WHERE all(r IN rs WHERE r.w > 1) RETURN [r IN rs | r.eid] AS rs")
    add(M, f"MATCH (a {{id: {a}}})-[*1..2]->(b:A) RETURN DISTINCT b.id AS b")
    add(M, f"MATCH p = (a {{id: {a}}})-[*0..2]->(b) RETURN p AS p")
    add(M, f"MATCH p = (a {{id: {a}}})-[:R*1..2]->(b) RETURN [n IN nodes(p) | n.id] AS ns, [r IN relationships(p) | r.eid] AS rs")
    add(M, f"MATCH (a {{id: {a}}})<-[*1..2]-(b) RETURN b.id AS b")
    add(M, f"MATCH (a {{id: {a}}})-[*1..2]->(a) RETURN count(*) AS c")
    add(M, f"MATCH (a {{id: {a}}})-[r*1..2]-(a) RETURN [x IN r | x.eid] AS rs")
    if SMALL:
        add(M, f"MATCH (a {{id: {a}}})-[*]->(b) RETURN count(*) AS c")
        add(M, f"MATCH (a {{id: {a}}})-[rs*]->(b) RETURN [r IN rs | r.eid] AS rs")
        add(M, f"MATCH (a {{id: {a}}})-[:R*]-(b) RETURN b.id AS b")
        add(M, f"MATCH (a {{id: {a}}})-[*0..]->(b) RETURN count(DISTINCT b) AS c")
add(M, "MATCH (a)-[*0]->(b) RETURN a.id AS a, b.id AS b")
add(M, "MATCH (a)-[:R*1..2]->(b) RETURN count(*) AS c")
add(M, "MATCH (a:A)-[:R|S*1..2]-(b:B) RETURN count(*) AS c")
add(M, "MATCH (a)-[rs*2]->(b) WHERE a.id = b.id RETURN a.id AS a, [r IN rs | r.eid] AS rs")
# optional match
add(M, "MATCH (a) OPTIONAL MATCH (a)-[r:T]->(b) RETURN a.id AS a, r.eid AS r, b.id AS b")
add(M, "MATCH (a) OPTIONAL MATCH (a)-[:R]->(b) WHERE b.x > 2 RETURN a.id AS a, b.id AS b")
add(M, "MATCH (a) OPTIONAL MATCH (a)-[:R]->(b) WHERE b.y = 1 RETURN a.id AS a, b.id AS b")
add(M, "MATCH (a:A) OPTIONAL MATCH (a)-[:R]->(b) OPTIONAL MATCH (b)-[:S]->(c) RETURN a.id AS a, b.id AS b, c.id AS c")
add(M, "MATCH (a:A) OPTIONAL MATCH (a)-[:R]->(b)-[:S]->(c) RETURN a.id AS a, b.id AS b, c.id AS c")
add(M, "OPTIONAL MATCH (a:Nope) RETURN a AS a")
add(M, "OPTIONAL MATCH (a:Nope) RETURN a.id AS a, count(*) AS c")
add(M, "MATCH (a:A) OPTIONAL MATCH (a)-[r]->(a) RETURN a.id AS a, r.eid AS r")
add(M, "MATCH (a:A) OPTIONAL MATCH (a)-[r]-(b:B) WHERE r.w >= 2 RETURN a.id AS a, r.eid AS r, b.id AS b")
add(M, "MATCH (a) OPTIONAL MATCH (a)-[r]->(b) WITH a, r, b WHERE b IS NULL RETURN a.id AS a")
add(M, "MATCH (a) OPTIONAL MATCH (a)-[r]->(b) WHERE r IS NULL RETURN a.id AS a")
add(M, "MATCH (a:B) OPTIONAL MATCH (a)<-[r:S]-(b:A) RETURN a.id AS a, collect(b.id) AS bs", bag=True)
add(M, "OPTIONAL MATCH (a:A) WHERE a.y = 99 OPTIONAL MATCH (a)-->(b) RETURN a.id AS a, b.id AS b")
add(M, "MATCH (a {id: 0}) OPTIONAL MATCH (a)-[*1..2]->(b) RETURN b.id AS b")
add(M, "MATCH (a) OPTIONAL MATCH (a)-[r1]->(b) OPTIONAL MATCH (b)-[r2]->(a) RETURN a.id AS a, r1.eid AS r1, r2.eid AS r2")
add(M, "MATCH (a:C) OPTIONAL MATCH (a)--(b) WITH a, count(b) AS d RETURN a.id AS a, d AS d")
add(M, "MATCH (a:A) OPTIONAL MATCH p = (a)-[:S]->(b) RETURN a.id AS a, p AS p")
add(M, "MATCH (a:A) OPTIONAL MATCH (a)-[:R]->(b:A) OPTIONAL MATCH (a)-[:S]->(c) WHERE c.id > b.id RETURN a.id AS a, b.id AS b, c.id AS c")
# shortest path
for _ in range(6):
    x, y = nid(), nid()
    if x == y:
        continue
    add(M, f"MATCH p = shortestPath((a {{id: {x}}})-[*]-(b {{id: {y}}})) RETURN length(p) AS len")
    add(M, f"MATCH p = shortestPath((a {{id: {x}}})-[*]->(b {{id: {y}}})) RETURN length(p) AS len")
    add(M, f"MATCH p = allShortestPaths((a {{id: {x}}})-[*]-(b {{id: {y}}})) RETURN [n IN nodes(p) | n.id] AS ns, [r IN relationships(p) | r.eid] AS rs")
    add(M, f"MATCH p = allShortestPaths((a {{id: {x}}})-[:R|S*]->(b {{id: {y}}})) RETURN count(p) AS c, min(length(p)) AS l")
    add(M, f"MATCH p = shortestPath((a {{id: {x}}})-[:R*..3]-(b {{id: {y}}})) RETURN length(p) AS len")
    add(M, f"MATCH (a {{id: {x}}}), (b {{id: {y}}}) OPTIONAL MATCH p = shortestPath((a)-[:T*]->(b)) RETURN length(p) AS len")
add(M, "MATCH (a {id: 0}), (b) WHERE b.id IN [1, 2, 3] MATCH p = shortestPath((a)-[*]-(b)) RETURN b.id AS b, length(p) AS len")
add(M, "MATCH (a {id: 1}) MATCH p = shortestPath((a)-[*0..]-(a)) RETURN length(p) AS len")

# ---------------------------------------------------------------- 2. WHERE semantics
W = "where"
CONSTS = ["3", "3.0", "2.5", "'3'", "'a'", "null", "true", "-1", "0", "10", "1e10"]
EQ_ONLY = ["n.x", "n.v", "n.f", "n.nums", "n.tags"]
ORD_SAFE = [("n.y", ["0", "2", "2.0", "1.5", "4", "null", "-1"]), ("n.name", ["'ann'", "'b'", "''", "'A'", "null", "'bo'"]),
            ("n.f", ["0.0", "1.5", "3", "-3", "null", "1e10"]), ("n.flag", ["true", "false", "null"])]


def atom(cross):
    k = rnd.randrange(16)
    if k == 0:
        p = rnd.choice(EQ_ONLY)
        return f"{p} {rnd.choice(['=', '<>'])} {rnd.choice(CONSTS)}"
    if k == 1:
        p, cs = rnd.choice(ORD_SAFE)
        return f"{p} {rnd.choice(['<', '<=', '>', '>=', '=', '<>'])} {rnd.choice(cs)}"
    if k == 2:
        return f"{rnd.choice(['n.x', 'n.y', 'n.name', 'n.tags', 'n.flag', 'n.v', 'n.z', 'n.nope'])} IS {rnd.choice(['NULL', 'NOT NULL'])}"
    if k == 3:
        lst = rnd.choice(["[1, 2, null]", "[3, '3']", "[]", "[null]", "[3.0, 2]", "[0, 1, 2]", "['ann', 'bob']", "[true]", "[[0], [1]]"])
        return f"{rnd.choice(['n.x', 'n.y', 'n.name', 'n.v', 'n.flag'])} IN {lst}"
    if k == 4:
        s = rnd.choice(["'a'", "'b'", "''", "'A'", "null", "'n'", "'%'", "'.'"])
        return f"n.name {rnd.choice(['STARTS WITH', 'ENDS WITH', 'CONTAINS'])} {s}"
    if k == 5:
        r = rnd.choice(["'a.*'", "'(?i)ann'", "'.*b.*'", "''", "'a'", "'[ab].*'", "'.*'", "'b%b'"])
        return f"n.name =~ {r}"
    if k == 6:
        return rnd.choice(["n.flag", "NOT n.flag", "n.flag = true", "n.flag <> false", "n.flag IS NOT NULL AND n.flag"])
    if k == 7:
        return rnd.choice(["'a' IN n.tags", "size(n.tags) > 1", "n.tags = []", "n.nums[0] = 1", "1 IN n.nums", "null IN n.tags",
                           "n.tags[0] = 'a'", "size(n.nums) = 0", "any(t IN n.tags WHERE t = 'b')", "all(t IN n.tags WHERE t = 'a')",
                           "none(t IN n.nums WHERE t > 1)", "single(t IN n.tags WHERE t = 'c')", "n.nums = [1]", "n.nums = [1.0]",
                           "isEmpty(n.tags)", "n.tags IS NOT NULL AND size(n.tags) = 0"])
    if k == 8:
        return rnd.choice(["(n)-[:R]->()", "NOT (n)-[:S]-()", "EXISTS { (n)-[:S]->(:B) }", "COUNT { (n)-->() } > 1", "(n)<-[:T]-(:A)",
                           "EXISTS { MATCH (n)-[r]->(m) WHERE r.w > 2 }", "COUNT { (n)--() } = 0", "(n)-[{w: 2}]->()",
                           "EXISTS { MATCH (n)-->(m) WHERE m.x IS NULL }", "NOT EXISTS { (n)-[:R]->(n) }"])
    if k == 9:
        return rnd.choice(["n.x = n.y", "n.y < n.id", "n.f = n.x", "n.y = n.v", "n.y + 1 > n.id % 5", "n.y * 1.0 = n.x",
                           "n.id % 3 = n.y", "toFloat(n.y) = n.x"])
    if k == 10:
        return rnd.choice(["n:A", "n:B", "NOT n:C", "n:A:B"])
    if k == 11:
        return rnd.choice(["n.id < 10", "n.id >= 5", "n.id IN [1, 3, 5, 7, 11, 13]", "n.id % 2 = 0", "n.id <> 4"])
    if k == 12:
        return rnd.choice(["null", "true", "false", "NOT null", "null = null", "null <> null", "n.nope = null"])
    if k == 13:
        return rnd.choice(["n.x = 3", "n.x = 3.0", "n.x = '3'", "n.x <> 3", "n.x IN [3]", "n.x IN [2.0, 3]", "n.f = 3", "n.f = 1",
                           "n.x = 2", "n.x = 2.0", "n.v = 1", "n.v = 1.0", "n.v = '1'", "n.v = true", "n.v = [0]", "n.v = ['x']",
                           "n.f = 1e10", "n.x = 1e10", "n.x = 0.1"])
    if k == 14 and cross:
        return f"{rnd.choice(['n.x', 'n.v'])} {rnd.choice(['<', '<=', '>', '>='])} {rnd.choice(CONSTS)}"
    if k == 15:
        return rnd.choice(["n.y IN range(1, 3)", "n.y > 1 = true", "(n.y > 1) IS NULL", "(n.x = 3) IS NULL", "coalesce(n.y, 0) > 1",
                           "n.name >= 'b'", "n.name < 'b'", "toLower(n.name) = 'ann'", "size(n.name) > 2", "n.name + 'x' = 'annx'",
                           "substring(n.name, 0, 1) = 'a'", "trim(n.name) = n.name", "n.name IN ['ann', null]", "n.y IN [1, null]",
                           "NOT (n.y IN [1, null])", "n.y IN [] ", "NOT n.y IN []"])
    p, cs = rnd.choice(ORD_SAFE)
    return f"{p} = {rnd.choice(cs)}"


def pred(depth, cross):
    if depth == 0 or rnd.random() < 0.35:
        return atom(cross)
    op = rnd.choice(["AND", "OR", "XOR", "NOT", "AND", "OR"])
    if op == "NOT":
        return f"NOT ({pred(depth - 1, cross)})"
    return f"({pred(depth - 1, cross)}) {op} ({pred(depth - 1, cross)})"


for i in range(260):
    p = pred(3, cross=False)
    add(W, f"MATCH (n) WHERE {p} RETURN n.id AS id")
    add(W, f"MATCH (n) RETURN n.id AS id, ({p}) AS p")
for i in range(60):
    p = pred(2, cross=False)
    add(W, f"MATCH (n:A) WHERE {p} RETURN n.id AS id")
    add(W, f"MATCH (m)-[r]->(n) WHERE {p} AND r.w > 1 RETURN r.eid AS r")
    add(W, f"MATCH (m)-[r]->(n) WHERE {p.replace('n.', 'r.').replace('(n)', '(m)').replace('n:', 'm:')} RETURN r.eid AS r")
for i in range(60):
    p = pred(2, cross=True)
    add(W, f"MATCH (n) RETURN n.id AS id, ({p}) AS p")
# literal three-valued logic and comparisons
lits = ["null", "true", "false"]
for a in lits:
    add(W, f"RETURN NOT {a} AS r")
    for b in lits:
        for op in ["AND", "OR", "XOR", "=", "<>"]:
            add(W, f"RETURN {a} {op} {b} AS r")
for e in ["1 = 1.0", "1 <> 1.0", "1 < 1.5", "'a' < 'b'", "'B' < 'a'", "'' < 'a'", "false < true", "[1, 2] = [1, 2.0]", "[1, null] = [1, null]",
          "[1, 2] = [1, null]", "[1, 2] = [3, null]", "{a: 1} = {a: 1.0}", "{a: null} = {a: null}", "{a: 1} = {b: 1}", "1 = '1'",
          "1 = true", "[1] = [true]", "null IN []", "null IN [1]", "1 IN [null, 1]", "2 IN [null, 1]", "[1] IN [[1.0]]", "[null] IN [[null]]",
          "[1, null] IN [[1, null]]", "[1, null] IN [[1, 2]]", "[1] IN [[null]]", "1 IN [1.0]", "'1' IN [1]", "0.0 = -0.0", "1 < null",
          "'a' STARTS WITH ''", "'' ENDS WITH ''", "'abc' CONTAINS null", "null STARTS WITH 'a'", "'abc' =~ 'b'", "'abc' =~ '.*b.*'",
          "'ABC' =~ '(?i)abc'", "'a\\nb' =~ 'a.b'", "1 = null IS NULL", "NOT 1 = null", "[] = []", "[[]] = [[]]", "{} = {}",
          "[1, 'a'] = [1, 'a']", "{a: [1, 2]} = {a: [1, 2.0]}", "1.0 / 0.0 > 0", "0.0 / 0.0 = 0.0 / 0.0", "0.0 / 0.0 <> 0.0 / 0.0",
          "1 < 2 < 3", "3 > 2 > 1", "1 < 2 > 1", "2 >= 2 <= 1"]:
    add(W, f"RETURN {e} AS r")

# ---------------------------------------------------------------- 3. aggregation
G = "agg"
for p in ["n.x", "n.y", "n.f", "n.name", "n.v", "n.flag", "n.tags", "n.nums", "n.nope"]:
    add(G, f"MATCH (n) RETURN count({p}) AS c, count(DISTINCT {p}) AS d")
    add(G, f"MATCH (n) RETURN collect({p}) AS c", bag=True)
    add(G, f"MATCH (n) RETURN collect(DISTINCT {p}) AS c", bag=True)
    add(G, f"MATCH (n) RETURN min({p}) AS mn, max({p}) AS mx")
    add(G, f"MATCH (n) RETURN {p} AS k, count(*) AS c")
    add(G, f"MATCH (n:A) RETURN {p} AS k, count(*) AS c, collect(n.id) AS ids", bag=True)
for p in ["n.y", "n.f", "n.x", "n.nope"]:
    add(G, f"MATCH (n) RETURN sum({p}) AS s, avg({p}) AS a")
    add(G, f"MATCH (n) WHERE {p} IS NOT NULL RETURN sum({p}) AS s")
for p in ["n.y", "n.f"]:
    add(G, f"MATCH (n) RETURN stDev({p}) AS s, stDevP({p}) AS sp")
    for q in ["0.0", "0.5", "0.3", "1.0"]:
        add(G, f"MATCH (n) RETURN percentileCont({p}, {q}) AS pc, percentileDisc({p}, {q}) AS pd")
add(G, "MATCH (n) WHERE n.x IS NOT NULL AND (n.x = toInteger(n.x) OR n.x = toFloat(n.x)) RETURN sum(n.x) AS s")
add(G, "MATCH (n) RETURN count(*) AS a, count(n) AS b")
add(G, "MATCH (n:Nope) RETURN count(*) AS c, sum(n.y) AS s, avg(n.y) AS a, min(n.y) AS mn, max(n.y) AS mx, collect(n.y) AS l, stDev(n.y) AS sd")
add(G, "MATCH (n:Nope) RETURN n.y AS k, count(*) AS c")
add(G, "MATCH (n) RETURN n.y % 2 AS k, sum(n.y) AS s, count(*) AS c")
add(G, "MATCH (n) RETURN count(*) + 1 AS c, sum(n.y) * 2 AS s")
add(G, "MATCH (n) RETURN n.y AS y, count(*) AS c ORDER BY c DESC, y LIMIT 3", ordered=True)
add(G, "MATCH (n) RETURN n.y AS y, count(*) AS c ORDER BY y DESC", ordered=True)
add(G, "MATCH (n) WITH n.y AS y, count(*) AS c WHERE c > 2 RETURN y, c")
add(G, "MATCH (n) WITH n.y AS y, count(*) AS c WHERE y IS NULL OR c > 3 RETURN y, c")
add(G, "MATCH (n) WITH n.name AS k, collect(n.id) AS ids WHERE size(ids) > 1 RETURN k, ids", bag=True)
add(G, "MATCH (a:A) OPTIONAL MATCH (a)-[:T]->(b) RETURN a.id AS a, count(b) AS c, count(*) AS s, collect(b.id) AS ids", bag=True)
add(G, "MATCH (a) OPTIONAL MATCH (a)-[r]->(b) RETURN count(r) AS r, count(*) AS s, count(DISTINCT b) AS d, sum(r.w) AS w")
add(G, "MATCH (a) OPTIONAL MATCH (a)-[r:R]->() RETURN a.y AS y, count(r) AS c, collect(r.eid) AS l", bag=True)
add(G, "MATCH (a)-[r]->(b) RETURN a.id AS a, count(*) AS out, sum(r.w) AS w, avg(r.w) AS aw, max(r.w) AS mx")
add(G, "MATCH (a)-[r]-(b) RETURN a.id AS a, count(*) AS deg")
add(G, "MATCH (a)-[r]->(b) RETURN type(r) AS t, b.y AS y, count(*) AS c")
add(G, "MATCH (a)-[r]->(b) RETURN {t: type(r), y: b.y} AS k, count(*) AS c")
add(G, "MATCH (a)-[r]->(b) RETURN [type(r), b.y] AS k, count(*) AS c")
add(G, "MATCH (a)-[r]->(b) RETURN b AS b, count(*) AS c")
add(G, "MATCH (a)-[r]->(b) RETURN r.k AS k, count(DISTINCT a) AS c, count(DISTINCT r.w) AS dw")
add(G, "MATCH (a)-[r]->(b) WITH a, count(*) AS c WHERE c >= 2 RETURN a.id AS a, c AS c")
add(G, "MATCH (a)-[r]->(b) WITH a, collect(b.id) AS bs RETURN a.id AS a, size(bs) AS s")
add(G, "MATCH (a)-[r]->(b) WITH a, count(*) AS c RETURN max(c) AS mx, min(c) AS mn, sum(c) AS s, count(*) AS n")
add(G, "MATCH (a)-[r]->(b) RETURN count(DISTINCT [a.id, b.id]) AS pairs, count(*) AS edges")
add(G, "MATCH (a)-[r]->(b) RETURN count(DISTINCT {a: a.id, b: b.id}) AS pairs")
add(G, "UNWIND [1, 1.0, 2, null, '1'] AS x RETURN count(DISTINCT x) AS c, count(x) AS n")
add(G, "UNWIND [1, 1.0, 2] AS x RETURN x AS k, count(*) AS c")
add(G, "UNWIND [[1], [1.0], [2]] AS x RETURN count(DISTINCT x) AS c")
add(G, "UNWIND [{a: 1}, {a: 1.0}, {a: 2}] AS x RETURN count(DISTINCT x) AS c")
add(G, "UNWIND [1, 2.5, 3] AS x RETURN sum(x) AS s, avg(x) AS a, min(x) AS mn, max(x) AS mx")
add(G, "UNWIND [1, 'a', [1], true, 2.0, null] AS x RETURN min(x) AS mn, max(x) AS mx")
add(G, "UNWIND ['b', 'a', 'B'] AS x RETURN min(x) AS mn, max(x) AS mx")
add(G, "UNWIND [true, false] AS x RETURN min(x) AS mn, max(x) AS mx")
add(G, "UNWIND [[1, 2], [1], [0, 5]] AS x RETURN min(x) AS mn, max(x) AS mx")
add(G, "UNWIND [1, 2, 3] AS x RETURN sum(DISTINCT x % 2) AS s, avg(DISTINCT x) AS a, collect(DISTINCT x % 2) AS c", bag=True)
add(G, "UNWIND [null, null] AS x RETURN sum(x) AS s, avg(x) AS a, count(x) AS c, collect(x) AS l, min(x) AS mn")
add(G, "UNWIND [] AS x RETURN sum(x) AS s, count(*) AS c, collect(x) AS l")
add(G, "UNWIND [9223372036854775807, 1] AS x RETURN sum(x) AS s")
add(G, "UNWIND [1, 2, 3, 4] AS x RETURN percentileCont(x, 0.5) AS pc, percentileDisc(x, 0.5) AS pd, stDev(x) AS sd")
add(G, "UNWIND [1, 2, 3, 4] AS x WITH x WHERE x > 10 RETURN count(*) AS c, sum(x) AS s")
add(G, "UNWIND [1, 2, 3, 4] AS x WITH x % 2 AS k, x RETURN k, collect(x) AS l", bag=True)
add(G, "MATCH (n) WITH n ORDER BY n.id RETURN collect(n.id)[0..3] AS firsts")
add(G, "MATCH (n) RETURN count(n.x) AS c, count(*) - count(n.x) AS missing")
add(G, "MATCH (n) WITH count(*) AS total MATCH (m:A) RETURN total, count(m) AS a")
add(G, "MATCH (n:A) WITH n.y AS y, count(*) AS c RETURN sum(c) AS s, count(y) AS ys")
add(G, "MATCH (n) RETURN n.y AS y, count(*) AS c, sum(n.id) AS ids, max(n.name) AS mx")
add(G, "MATCH (n) RETURN n.name AS k, min(n.y) AS mn, max(n.f) AS mx")
add(G, "MATCH (n) RETURN n.flag AS k, avg(n.y) AS a")
add(G, "MATCH (n) RETURN n.tags AS k, count(*) AS c")
add(G, "MATCH (n) RETURN n.nums AS k, count(*) AS c")
add(G, "MATCH (n) RETURN n.x AS k, count(*) AS c, collect(n.id) AS ids", bag=True)
add(G, "MATCH (n) RETURN n.v AS k, count(*) AS c")
add(G, "MATCH (n) RETURN size(n.tags) AS k, count(*) AS c")
add(G, "MATCH (n) RETURN n.x IS NULL AS k, count(*) AS c")
add(G, "MATCH (n) WITH n, n.y AS y RETURN y, count(n) AS c")
add(G, "MATCH (a)-[r]->(b) WITH a, r ORDER BY r.eid RETURN a.id AS a, collect(r.eid) AS rs", bag=True)
add(G, "MATCH (n) RETURN count(*) AS c ORDER BY c")
add(G, "MATCH (n) RETURN DISTINCT n.y AS y, count(*) AS c")
add(G, "MATCH (a)-->(b) RETURN DISTINCT a.y AS y, count(*) AS c")

# ---------------------------------------------------------------- 4. projection, clauses, functions
P = "proj"
add(P, "UNWIND [] AS x RETURN x AS x")
add(P, "UNWIND null AS x RETURN x AS x")
add(P, "UNWIND [1, null, 2] AS x RETURN x AS x")
add(P, "UNWIND [[1, 2], [], null, [3]] AS l UNWIND l AS x RETURN x AS x")
add(P, "MATCH (n) UNWIND n.tags AS t RETURN n.id AS id, t AS t")
add(P, "MATCH (n) UNWIND n.y AS t RETURN n.id AS id, t AS t")
add(P, "MATCH (n) UNWIND coalesce(n.nums, []) AS t RETURN n.id AS id, t AS t")
add(P, "MATCH (n) UNWIND [n.y, n.f] AS t RETURN n.id AS id, t AS t")
add(P, "UNWIND range(1, 3) AS x UNWIND range(1, x) AS y RETURN x AS x, y AS y")
for key in ["n.x", "n.y", "n.name", "n.f", "n.v", "n.flag", "n.tags", "n.nums"]:
    add(P, f"MATCH (n) RETURN n.id AS id, {key} AS k ORDER BY {key}, n.id", ordered=True)
    add(P, f"MATCH (n) RETURN n.id AS id, {key} AS k ORDER BY {key} DESC, n.id", ordered=True)
    add(P, f"MATCH (n) RETURN n.id AS id ORDER BY {key}, n.id SKIP 2 LIMIT 5", ordered=True)
    add(P, f"MATCH (n) WITH n ORDER BY {key} DESC, n.id LIMIT 4 RETURN n.id AS id", ordered=True)
add(P, "UNWIND [1, 'a', [1], true, 2.0, null, {a: 1}, -1, 'B', [], false, 1.5, '', [null]] AS x RETURN x AS x ORDER BY x", ordered=True)
add(P, "UNWIND [1, 'a', [1], true, 2.0, null, {a: 1}, -1, 'B', [], false, 1.5, '', [null]] AS x RETURN x AS x ORDER BY x DESC", ordered=True)
add(P, "UNWIND [[1, 2], [1], [1, null], [2], [], [1, 'a'], ['a'], [null], [0.5]] AS x RETURN x AS x ORDER BY x", ordered=True)
add(P, "UNWIND [0.0 / 0.0, 1.0, -1.0 / 0.0, 1.0 / 0.0, null, 2] AS x RETURN x AS x ORDER BY x", ordered=True)
add(P, "UNWIND [3, 1, 2] AS x RETURN x AS x ORDER BY x SKIP 1", ordered=True)
add(P, "UNWIND [3, 1, 2] AS x RETURN x AS x ORDER BY x LIMIT 0", ordered=True)
add(P, "UNWIND [3, 1, 2] AS x RETURN x AS x ORDER BY x SKIP 5", ordered=True)
add(P, "UNWIND [3, 1, 2] AS x RETURN x AS x ORDER BY -x", ordered=True)
add(P, "UNWIND [3, 1, 2] AS x WITH x ORDER BY x DESC LIMIT 2 RETURN collect(x) AS l")
add(P, "UNWIND [1, 2, 3, 4, 5] AS x RETURN x AS x ORDER BY x % 2, x DESC", ordered=True)
add(P, "UNWIND ['b', 'a', 'B', 'A', '', 'aa', 'é', 'e', 'z'] AS x RETURN x AS x ORDER BY x", ordered=True)
add(P, "MATCH (n) RETURN DISTINCT n.y AS y")
add(P, "MATCH (n) RETURN DISTINCT {y: n.y} AS m")
add(P, "MATCH (n) RETURN DISTINCT n.tags AS t")
add(P, "MATCH (n) RETURN DISTINCT n.x AS x")
add(P, "MATCH (n) RETURN DISTINCT n.v AS v")
add(P, "MATCH (n) RETURN DISTINCT [n.y, n.flag] AS l")
add(P, "MATCH (a)-[*1..2]->(b) RETURN DISTINCT b AS b")
add(P, "MATCH (a)-->(b) RETURN DISTINCT a AS a, b AS b")
add(P, "MATCH (a)-[r]-(b) RETURN DISTINCT r AS r")
add(P, "UNWIND [1, 1.0, 2] AS x RETURN DISTINCT x AS x")
add(P, "UNWIND [[1], [1.0]] AS x RETURN DISTINCT x AS x")
add(P, "UNWIND [{a: 1}, {a: 1.0}, {a: 1, b: null}] AS x RETURN DISTINCT x AS x")
add(P, "UNWIND [null, null, 1] AS x RETURN DISTINCT x AS x")
add(P, "UNWIND [[null], [null]] AS x RETURN DISTINCT x AS x")
add(P, "UNWIND [0.0, -0.0] AS x RETURN DISTINCT x AS x")
add(P, "MATCH (n) WITH DISTINCT n.y AS y RETURN count(*) AS c")
add(P, "MATCH (n) RETURN n.id AS id, CASE n.x WHEN 3 THEN 'three' WHEN null THEN 'null' WHEN '3' THEN 's3' ELSE 'other' END AS c")
add(P, "MATCH (n) RETURN n.id AS id, CASE WHEN n.y > 2 THEN 'big' WHEN n.y IS NULL THEN 'none' ELSE 'small' END AS c")
add(P, "MATCH (n) RETURN n.id AS id, CASE WHEN n.x > 2 THEN 1 END AS c")
add(P, "MATCH (n) RETURN n.id AS id, CASE n.flag WHEN true THEN 1 WHEN false THEN 0 END AS c")
add(P, "MATCH (n) RETURN n.id AS id, CASE n.x WHEN 3.0 THEN 'f' WHEN 2 THEN 'i' END AS c")
add(P, "MATCH (n) RETURN n.id AS id, CASE WHEN null THEN 1 WHEN n.y = 1 THEN 2 ELSE 3 END AS c")
add(P, "MATCH (n) RETURN n.id AS id, CASE n.tags WHEN [] THEN 'empty' WHEN ['a'] THEN 'a' ELSE 'x' END AS c")
add(P, "MATCH (n) RETURN n.id AS id, [x IN n.nums WHERE x > 0 | x * 2] AS l")
add(P, "MATCH (n) RETURN n.id AS id, [x IN n.tags | x + '!'] AS l")
add(P, "MATCH (n) RETURN n.id AS id, [x IN n.nums WHERE x IS NOT NULL] AS l")
add(P, "MATCH (n) RETURN n.id AS id, [x IN range(0, n.y) | x * x] AS l")
add(P, "MATCH (n) RETURN n.id AS id, [(n)-[:R]->(m) | m.id] AS l", bag=True)
add(P, "MATCH (n) RETURN n.id AS id, [(n)-[r]-(m) WHERE r.w > 1 | r.eid] AS l", bag=True)
add(P, "MATCH (n) RETURN n.id AS id, [(n)-[:S]->(m:B) | m.y] AS l", bag=True)
add(P, "MATCH (n) RETURN n.id AS id, size([(n)-->() | 1]) AS d")
add(P, "MATCH (n) RETURN n.id AS id, [p = (n)-[:R*1..2]->() | length(p)] AS l", bag=True)
add(P, "MATCH (n) RETURN n.id AS id, reduce(s = 0, x IN n.nums | s + x) AS r")
add(P, "MATCH (n) RETURN n.id AS id, reduce(s = '', x IN n.tags | s + x) AS r", bag=False)
add(P, "MATCH (n) RETURN n.id AS id, reduce(s = null, x IN [1, 2] | s + x) AS r")
add(P, "MATCH (n) RETURN n.id AS id, reduce(s = 1, x IN [] | s * x) AS r")
add(P, "MATCH (n) RETURN n.id AS id, n {.id, .name} AS m")
add(P, "MATCH (n) RETURN n.id AS id, n {.*} AS m")
add(P, "MATCH (n) RETURN n.id AS id, n {.id, extra: 1, .nope} AS m")
add(P, "MATCH (n) RETURN n.id AS id, n {.id, y: n.y * 2, tags: n.tags} AS m")
add(P, "MATCH (a:A) OPTIONAL MATCH (a)-[:T]->(b) RETURN a.id AS id, b {.id, .y} AS m")
add(P, "MATCH (a)-[r]->(b) RETURN r.eid AS id, r {.*} AS m")
add(P, "MATCH (a)-[r]->(b) RETURN r.eid AS id, properties(r) AS m")
add(P, "MATCH (n) RETURN n.id AS id, properties(n) AS m")
add(P, "MATCH (n) RETURN n.id AS id, keys(n) AS k", bag=True)
add(P, "MATCH (a)-[r]->(b) RETURN r.eid AS id, keys(r) AS k", bag=True)
add(P, "MATCH (n) WITH n, n {.y} AS m WITH n, m RETURN n.id AS id, m.y AS y")
add(P, "WITH {a: 1, b: {c: [1, 2]}} AS m RETURN m.a AS a, m.b.c AS c, m['a'] AS a2, m.nope AS z, keys(m) AS k")
add(P, "WITH 'a' AS k, {a: 1} AS m RETURN m[k] AS v")
add(P, "MATCH (n) WITH n, 'name' AS k RETURN n.id AS id, n[k] AS v")
fns = [
    "substring('hello', 1, 3)", "substring('hello', 1)", "substring('hello', 0, 0)", "substring('hello', 10)", "substring('hello', 2, 10)",
    "substring(null, 1)", "left('hello', 2)", "right('hello', 2)", "left('hi', 5)", "left(null, 2)", "toUpper('abc')", "toLower('ABÇ')",
    "trim('  a b ')", "ltrim('  a ')", "rtrim('  a ')", "replace('aXbXc', 'X', '-')", "replace('aaa', 'a', '')", "replace(null, 'a', 'b')",
    "split('a,b,,c', ',')", "split('abc', '')", "split('', ',')", "split(null, ',')", "split('a b', ' ')", "reverse('abc')",
    "reverse([1, 2, 3])", "size('abc')", "size([1, null])", "size(null)", "size('')", "toString(1)", "toString(1.0)",
    "toString(1.5)", "toString(true)", "toString(null)", "toString('x')", "toInteger('3')", "toInteger('a')", "toInteger('2.7')",
    "toInteger(2.7)", "toInteger(-2.7)", "toInteger(null)", "toInteger(' 3 ')", "toInteger('0x1F')", "toInteger('1e2')", "toInteger(true)",
    "toFloat('3')", "toFloat('x')", "toFloat('1e3')", "toFloat(3)", "toFloat(null)", "toFloat(' 2.5 ')", "toFloat('NaN')",
    "toBoolean('true')", "toBoolean('TRUE')", "toBoolean('x')", "toBoolean(null)", "toBoolean(' true ')", "toBoolean(1)",
    "toIntegerOrNull('x')", "toIntegerOrNull([1])", "toFloatOrNull('x')", "toBooleanOrNull(2)", "toStringOrNull([1])",
    "abs(-3)", "abs(-3.5)", "abs(null)", "ceil(2.1)", "ceil(-2.1)", "floor(2.9)", "floor(-2.1)", "round(2.5)", "round(-2.5)",
    "round(2.4)", "round(1.255, 2)", "round(-1.5)", "round(0.5)", "round(3)", "sign(-2)", "sign(0.0)", "sign(3.2)", "sqrt(16)",
    "sqrt(-1)", "log(0)", "log10(100)", "exp(0)", "e()", "pi()", "7 / 2", "-7 / 2", "7 % 3", "-7 % 3", "7 % -3", "7.5 % 2",
    "7 / 2.0", "2 ^ 3", "2 ^ -1", "(-8) ^ (1.0 / 3)", "1.0 / 0", "-1.0 / 0", "0.0 / 0", "1 / 0", "1 % 0", "'a' + 1", "'a' + null",
    "'a' + 1.5", "1 + '1'", "[1] + 2", "[1] + [2]", "[1] + null", "null + [1]", "2 + [1]", "'a' + ['b']", "[1, 2, 3][-1]",
    "[1, 2, 3][5]", "[1, 2, 3][1..]", "[1, 2, 3][..-1]", "[1, 2, 3][-2..]", "[1, 2, 3][2..1]", "[1, 2, 3][0..10]", "[1, 2, 3][null]",
    "null[0]", "[1, 2, 3][1.0]", "head([])", "head([1, 2])", "last([1, 2])", "last([])", "tail([1])", "tail([])", "tail(null)",
    "range(0, 10, 3)", "range(5, 1, -2)", "range(1, 0)", "range(0, 0)", "coalesce(null, 1, 2)", "coalesce(null, null)",
    "[x IN [1, 2, 3] WHERE x > 5]", "any(x IN [] WHERE x > 0)", "all(x IN [] WHERE x > 0)", "none(x IN [null] WHERE x > 0)",
    "any(x IN [null, 1] WHERE x > 0)", "all(x IN [null, 1] WHERE x > 0)", "single(x IN [1, 1] WHERE x = 1)", "single(x IN [null, 1] WHERE x = 1)",
    "isEmpty([])", "isEmpty('')", "isEmpty(null)", "isEmpty({})", "9223372036854775807 + 1", "-9223372036854775808 - 1",
    "9223372036854775807 * 2", "toInteger(9223372036854775807.0)", "4611686018427387904 * 2", "abs(-9223372036854775808)",
    "1e308 * 10", "0.1 + 0.2", "1 - 0.9", "3 * 0.1", "100000000000000000000", "toInteger('9223372036854775808')",
    "toInteger(1e19)", "toString(1e20)", "toString(0.1)", "toString(100.0)", "toString(1.0E-5)", "toString(12345678.9)",
    "char_length('héllo')", "size('héllo')", "toUpper('ß')", "substring('héllo', 1, 2)", "reverse('héllo')", "left('😀a', 1)",
    "size('😀')", "substring('😀a', 1)", "'😀' < 'ｚ'", "split('a😀b', '😀')", "trim('\\ta\\n')", "btrim('xxaxx', 'x')",
    "ltrim('xxa', 'x')", "lower('AB')", "upper('ab')", "normalize('é')", "valueType(1)", "valueType(1.0)", "valueType('a')",
    "valueType([1, 'a'])", "valueType(null)", "valueType({a: 1})", "toString([1, 2])", "[1, 2] = [1, 2]",
    "coalesce([]) = []", "exists({a: 1}.a)", "{a: 1}.b IS NULL", "{a: null}.a IS NULL", "keys({a: 1, b: null})",
    "size(keys({a: null}))", "properties({a: 1, b: null})", "nullIf(1, 1)", "nullIf(1, 2)", "cot(1)", "atan2(1, 1)", "haversin(0.5)",
    "degrees(pi())", "radians(180)", "isNaN(0.0/0.0)", "isNaN(1)", "toInteger(0.0/0.0)", "1 IN null", "null IN null",
    "[1, 2, 3][-4]", "'abc'[0]", "rand() >= 0", "sum(1)", "toString(-0.0)", "-0.0", "0.0 * -1", "abs(-0.0)",
]
for f in fns:
    add(P, f"RETURN {f} AS r")
add(P, "MATCH (n) RETURN n.id AS id, size(n.name) AS s, toInteger(n.x) AS i, toFloat(n.x) AS f, toString(n.x) AS t")
add(P, "MATCH (n) RETURN n.id AS id, substring(n.name, 1) AS s, left(n.name, 1) AS l, split(n.name, 'b') AS sp, reverse(n.name) AS r")
add(P, "MATCH (n) RETURN n.id AS id, toUpper(n.name) AS u, n.name + n.y AS c, n.y + n.f AS s, n.y * 2.5 AS m, n.y / 2 AS d")
add(P, "MATCH (n) RETURN n.id AS id, n.tags + n.nums AS l, n.tags[0] AS h, n.nums[-1] AS t, size(n.tags) AS s")
add(P, "MATCH (n) RETURN n.id AS id, coalesce(n.x, n.y, n.name, -1) AS c, n.nope AS z")
add(P, "MATCH (n) RETURN n.id AS id, toBoolean(n.v) AS b, toIntegerOrNull(n.v) AS i, toFloatOrNull(n.v) AS f, toStringOrNull(n.v) AS s")
add(P, "MATCH (n) RETURN n.id AS id, abs(n.y - 2) AS a, sign(n.f) AS s, round(n.f) AS r, floor(n.f) AS fl, ceil(n.f) AS c")
add(P, "MATCH (n) RETURN n.id AS id, n.y % 3 AS m, -n.y AS neg, n.y ^ 2 AS p")
add(P, "MATCH (n) RETURN n.id AS id, head(n.tags) AS h, last(n.nums) AS l, tail(n.tags) AS t")
add(P, "MATCH (n) RETURN n.id AS id, [x IN n.tags WHERE x <> 'a'] AS l, any(x IN n.tags WHERE x = 'a') AS a")
add(P, "MATCH (n) RETURN n.id AS id, n.x + 1 AS p")
add(P, "MATCH (n) RETURN n.id AS id, n.v + 1 AS p")
add(P, "MATCH (n) RETURN n.id AS id, n.flag AND n.y > 1 AS p, n.flag OR n.y > 1 AS q, n.flag XOR n.y > 1 AS r")
add(P, "MATCH (a)-[r]->(b) RETURN r.eid AS id, r.w * 2 AS w, r.k + '!' AS k, type(r) AS t")
add(P, "MATCH p = (a)-[r]->(b) RETURN r.eid AS id, length(p) AS l, size(nodes(p)) AS n, [x IN nodes(p) | x.id] AS ns")
add(P, "MATCH (a {id: 0}) WITH a MATCH (a)-[r]-(b) RETURN r.eid AS r, b.id AS b")
add(P, "MATCH (a) WITH a WHERE a.y > 1 WITH a.id AS id ORDER BY id DESC LIMIT 3 RETURN id", ordered=True)
add(P, "MATCH (a) WITH a SKIP 0 LIMIT 1000 MATCH (a)-->(b) RETURN count(*) AS c")
add(P, "MATCH (a:A) RETURN a.id AS id UNION MATCH (a:B) RETURN a.id AS id")
add(P, "MATCH (a:A) RETURN a.id AS id UNION ALL MATCH (a:B) RETURN a.id AS id")
add(P, "MATCH (a:A) RETURN a.y AS id UNION MATCH (a:B) RETURN a.y AS id")
add(P, "RETURN 1 AS x UNION RETURN 1.0 AS x")
add(P, "RETURN null AS x UNION RETURN null AS x")
add(P, "MATCH (a:A) CALL (a) { MATCH (a)-->(b) RETURN count(b) AS d } RETURN a.id AS id, d AS d")
add(P, "MATCH (a:A) CALL { WITH a MATCH (a)-[r]->(b) RETURN b.id AS b } RETURN a.id AS id, b AS b")
add(P, "MATCH (a:A) CALL (a) { OPTIONAL MATCH (a)-[:T]->(b) RETURN b } RETURN a.id AS id, b.id AS b")
add(P, "MATCH (a) RETURN a.id AS id, COUNT { (a)-->() } AS o, COUNT { (a)<--() } AS i, COUNT { (a)--() } AS u")
add(P, "MATCH (a) RETURN a.id AS id, EXISTS { (a)-[:R]->(:A) } AS e")
add(P, "MATCH (a) RETURN a.id AS id, COLLECT { MATCH (a)-->(b) RETURN b.id } AS l", bag=True)
add(P, "MATCH (a) RETURN a.id AS id, COUNT { MATCH (a)-[r]->(b) WHERE r.w > 1 RETURN r } AS c")
add(P, "MATCH (a) WHERE COUNT { (a)-[:R]-() } >= 2 RETURN a.id AS id")
add(P, "MATCH (a)-[r]->(b) WITH a, b, count(r) AS c WHERE c > 1 RETURN a.id AS a, b.id AS b, c AS c")
add(P, "MATCH (a) WITH a.y AS y WITH y WHERE y IS NOT NULL RETURN y, count(*) AS c")
add(P, "UNWIND [1, 2, 3] AS x WITH x WHERE x > 1 WITH collect(x) AS l UNWIND l AS y RETURN y")
add(P, "WITH [1, 2, 3] AS l RETURN l[1] AS a, l[-1] AS b, l[0..2] AS c, size(l) AS d")
add(P, "WITH null AS x RETURN x.a AS a")
add(P, "MATCH (n) WITH n LIMIT 0 RETURN count(*) AS c")
add(P, "MATCH (n) RETURN n.id AS id ORDER BY n.id LIMIT 3", ordered=True)
add(P, "MATCH (n) RETURN n.id AS id ORDER BY id DESC SKIP 3 LIMIT 3", ordered=True)
add(P, "MATCH (n) WITH n.y AS y ORDER BY y RETURN collect(y) AS l")
add(P, "MATCH (n) WITH n ORDER BY n.name, n.id RETURN collect(n.name) AS l")
add(P, "MATCH (n) RETURN n.y AS y, n.id AS id ORDER BY y IS NULL, y, id", ordered=True)
add(P, "MATCH (n) RETURN n.id AS id ORDER BY n.y DESC, n.f, n.id", ordered=True)
add(P, "MATCH (n) RETURN n.id AS id ORDER BY size(n.tags), n.id", ordered=True)
add(P, "MATCH (n) RETURN n.id AS id ORDER BY n.name DESC, id", ordered=True)
add(P, "MATCH (n) WITH n.y AS y, count(*) AS c ORDER BY y DESC RETURN y, c", ordered=True)
add(P, "MATCH (n) RETURN n.y AS y, count(*) AS c ORDER BY y", ordered=True)

# ---------------------------------------------------------------- 5. writes (run in a transaction that is rolled back)
X = "write"
RB_NODES = "MATCH (n) RETURN n.id AS id, n.x AS x, n.y AS y, n.name AS name, n.m AS m, n.c AS c, n.tags AS tags, " + LABS.format(v="n") + " AS labs"
RB_EDGES = "MATCH (a)-[r]->(b) RETURN a.id AS a, type(r) AS t, r.eid AS r, b.id AS b, r.w AS w, r.k AS k, r.m AS m"
RB_KEYS = "MATCH (n) RETURN n.id AS id, keys(n) AS k"
i1, i2 = 1, 2
writes = [
    ("MERGE (n:A {id: 1}) ON MATCH SET n.m = 1 ON CREATE SET n.c = 1 RETURN n.id AS id, n.m AS m, n.c AS c", RB_NODES),
    ("MERGE (n:A {id: 9999}) ON MATCH SET n.m = 1 ON CREATE SET n.c = 1 RETURN n.id AS id, n.m AS m, n.c AS c", RB_NODES),
    ("MERGE (n {id: 3}) ON MATCH SET n.m = 2 RETURN n.id AS id, n.m AS m", RB_NODES),
    ("MERGE (n:A {x: 3}) ON MATCH SET n.m = 3 ON CREATE SET n.c = 3 RETURN n.id AS id, n.m AS m, n.c AS c", RB_NODES),
    ("MERGE (n:A {x: 3.0}) ON MATCH SET n.m = 4 ON CREATE SET n.c = 4 RETURN n.id AS id, n.m AS m, n.c AS c", RB_NODES),
    ("MERGE (n:A {x: '3'}) ON MATCH SET n.m = 5 ON CREATE SET n.c = 5 RETURN n.id AS id, n.m AS m, n.c AS c", RB_NODES),
    ("MERGE (n:B {y: 1, flag: true}) ON MATCH SET n.m = 6 RETURN n.id AS id, n.m AS m", RB_NODES),
    ("MERGE (n:A:B {id: 77777}) RETURN n.id AS id", RB_NODES),
    ("MERGE (n:A {x: null}) RETURN n.id AS id", RB_NODES),
    ("MERGE (n:A {tags: ['a']}) ON MATCH SET n.m = 7 RETURN n.id AS id, n.m AS m", RB_NODES),
    ("MATCH (a {id: 0}), (b {id: 1}) MERGE (a)-[r:R]->(b) ON CREATE SET r.m = 1 ON MATCH SET r.m = 2 RETURN r.eid AS r, r.m AS m", RB_EDGES),
    ("MATCH (a {id: 1}), (b {id: 0}) MERGE (a)-[r:R]-(b) ON CREATE SET r.m = 1 ON MATCH SET r.m = 2 RETURN r.eid AS r, r.m AS m", RB_EDGES),
    ("MATCH (a)-[e]->(b) WITH DISTINCT a, b LIMIT 1000 MERGE (a)-[r:Z]->(b) RETURN count(r) AS c", RB_EDGES),
    ("MATCH (a)-[e:R]->(b) MERGE (a)-[r:R]->(b) ON MATCH SET r.m = coalesce(r.m, 0) + 1 RETURN count(*) AS c", RB_EDGES),
    ("MATCH (a)-[e:R {w: 2}]->(b) MERGE (b)-[r:R {w: 2}]->(a) RETURN count(*) AS c", RB_EDGES),
    ("MERGE (a:A {id: 0})-[r:S]->(b:B {id: 1}) RETURN a.id AS a, b.id AS b", RB_NODES),
    ("MERGE (a:Q {id: 1})-[r:R]->(b:Q {id: 2}) RETURN a.id AS a, b.id AS b", RB_NODES),
    ("UNWIND [1, 1, 2] AS i MERGE (n:Q {id: i}) RETURN n.id AS id", RB_NODES),
    ("UNWIND [1, 1.0, '1'] AS i MERGE (n:Q {k: i}) RETURN n.k AS k", "MATCH (n:Q) RETURN n.k AS k"),
    ("MATCH (n:A) SET n.y = n.y + 1 RETURN n.id AS id, n.y AS y", RB_NODES),
    ("MATCH (n:A) SET n.x = null RETURN n.id AS id, n.x AS x", RB_KEYS),
    ("MATCH (n:B) SET n += {m: 1, y: null} RETURN n.id AS id, n.m AS m, n.y AS y", RB_KEYS),
    ("MATCH (n:B) SET n = {m: 1, z: null} RETURN n.id AS id, keys(n) AS k", RB_KEYS),
    ("MATCH (n:C) SET n = {} RETURN count(*) AS c", RB_KEYS),
    ("MATCH (n {id: 2}) SET n.tags = coalesce(n.tags, []) + 'z' RETURN n.tags AS t", RB_NODES),
    ("MATCH (n:A) SET n:D RETURN count(*) AS c", RB_NODES),
    ("MATCH (n:A) SET n:B RETURN count(*) AS c", RB_NODES),
    ("MATCH (n:A) REMOVE n:A RETURN count(*) AS c", RB_NODES),
    ("MATCH (n:A:B) REMOVE n:B RETURN count(*) AS c", RB_NODES),
    ("MATCH (n:A) REMOVE n.x, n.name RETURN count(*) AS c", RB_NODES),
    ("MATCH (n:A) SET n:D WITH n MATCH (n)-[r]->(m) RETURN n.id AS n, r.eid AS r, m.id AS m", RB_EDGES),
    ("MATCH (n:A) SET n:B RETURN count(*) AS c", RB_EDGES),
    ("MATCH (n:B) REMOVE n:B RETURN count(*) AS c", RB_EDGES),
    ("MATCH (n:A) SET n:D", "MATCH (n:D)-[r]->(m) RETURN n.id AS n, r.eid AS r, m.id AS m"),
    ("MATCH (n:A) SET n:D", "MATCH (m)-[r]->(n:D) RETURN n.id AS n, r.eid AS r, m.id AS m"),
    ("MATCH (n:B) REMOVE n:B", "MATCH (n)-[r]-(m) WHERE n.id < m.id RETURN n.id AS n, r.eid AS r, m.id AS m"),
    ("MATCH ()-[r:R]->() DELETE r RETURN count(*) AS c", RB_EDGES),
    ("MATCH ()-[r]->() WHERE r.w > 2 DELETE r", RB_EDGES),
    ("MATCH (n:C) DETACH DELETE n RETURN count(*) AS c", RB_EDGES),
    ("MATCH (n:C) DETACH DELETE n", RB_NODES),
    ("MATCH (n) WHERE n.y = 0 DETACH DELETE n", "MATCH (n) RETURN count(*) AS n, sum(n.id) AS s"),
    ("MATCH (n) WHERE NOT (n)--() DELETE n", RB_NODES),
    ("MATCH (n {id: 0}) DELETE n", RB_NODES),
    ("MATCH (n {id: 0})-[r]-() DELETE r, n", RB_EDGES),
    ("MATCH (a)-[r]->(a) DELETE r", RB_EDGES),
    ("MATCH (a)-[r]-(b) DELETE r", RB_EDGES),
    ("MATCH (a:A) CREATE (b:D {id: a.id + 1000})", RB_NODES),
    ("MATCH (a:A) CREATE (a)-[:NEW {eid: a.id + 1000}]->(a)", RB_EDGES),
    ("MATCH (a:A) WITH a LIMIT 3 CREATE (a)-[r:NEW {eid: a.id + 2000}]->(b:D {id: a.id + 3000}) RETURN r.eid AS r", RB_EDGES),
    ("MATCH (a:A) SET a.y = 10 RETURN a.id AS id, a.y AS y", RB_NODES),
    ("MATCH (a:A) SET a.y = 10 WITH a MATCH (b:A) WHERE b.y = 10 RETURN count(*) AS c", RB_NODES),
    ("MATCH (a)-[r]->(b) SET r.w = coalesce(r.w, 0) * 10 RETURN r.eid AS r, r.w AS w", RB_EDGES),
    ("MATCH (a)-[r]->(b) SET r += {w: null, m: 5}", RB_EDGES),
    ("MATCH (a)-[r:S]->(b) SET r = {eid: r.eid}", RB_EDGES),
    ("MATCH (a:A) SET a.x = a.y, a.y = a.x RETURN a.id AS id, a.x AS x, a.y AS y", RB_NODES),
    ("MATCH (a:A), (b:A) WHERE a.id < b.id SET a.m = coalesce(a.m, 0) + 1", RB_NODES),
    ("MATCH (n) WHERE n.y IS NULL SET n.y = -1", "MATCH (n) RETURN n.y AS y, count(*) AS c"),
    ("MATCH (a)-[r]->(b) WHERE a.id = 1 DELETE r CREATE (a)-[:R {eid: r.eid}]->(b)", RB_EDGES),
    ("CREATE (n:D {id: 5000, tags: [], z: null}) RETURN keys(n) AS k, n.tags AS t", "MATCH (n:D) RETURN n.id AS id, keys(n) AS k, n.tags AS t"),
    ("CREATE (n:D {id: 5001, l: [1, 2.5]}) RETURN n.l AS l", "MATCH (n:D) RETURN n.l AS l"),
    ("MATCH (n:A) WITH n ORDER BY n.id LIMIT 2 DETACH DELETE n RETURN count(*) AS c", RB_NODES),
    ("MATCH (n:A) OPTIONAL MATCH (n)-[r:T]->(m) DELETE r", RB_EDGES),
    ("MATCH (n:A) FOREACH (x IN n.tags | SET n.m = coalesce(n.m, '') + x)", RB_NODES),
    ("MATCH (n:B) WITH n, n.y AS old SET n.y = 100 RETURN n.id AS id, old AS old, n.y AS y", RB_NODES),
    ("MATCH (n) WHERE n:A OR n:C SET n:B REMOVE n:C", RB_NODES),
    ("MATCH (n:A {id: 1}) SET n:B:C", "MATCH (n) WHERE n.id = 1 RETURN " + LABS.format(v="n") + " AS labs, n.x AS x"),
]
for w, rb in writes:
    add(X, w, readback=rb, bag=True)
# write then aggregate in one query
add(X, "MATCH (n:A) SET n.y = 1 RETURN sum(n.y) AS s, count(*) AS c", readback="MATCH (n:A) RETURN sum(n.y) AS s")
add(X, "MATCH (n) DETACH DELETE n RETURN count(*) AS c", readback="MATCH (n) RETURN count(*) AS c")
add(X, "MATCH (a)-[r]->(b) DELETE r RETURN count(*) AS c", readback="MATCH (a)-[r]-(b) RETURN count(*) AS c")

for k, v in sets.items():
    with open(os.path.join(outdir, f"{k}.jsonl"), "w") as fh:
        for d in v:
            fh.write(json.dumps(d) + "\n")
    print(k, len(v))
