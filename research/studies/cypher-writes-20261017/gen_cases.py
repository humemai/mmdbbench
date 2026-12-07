#!/usr/bin/env python3
"""gen_cases.py gen OUT N SEED | manual IN.json OUT   (REMOVE WHEN: the cypher-writes candidates are filed or dropped)
A case = tiny seeded graph (setup CREATE) + ONE write query. manual IN: [{"id","nodes":[["A",{"k":0}]],"rels":[[0,"R",1,null]],"q"}]"""
import json, random, re, sys

def lit(v):
    if v is None: return "null"
    if v is True: return "true"
    if v is False: return "false"
    if isinstance(v, int): return str(v)
    if isinstance(v, str): return "'" + v + "'"
    if isinstance(v, list): return "[" + ", ".join(lit(x) for x in v) + "]"
    raise TypeError(v)

def setup_stmt(nodes, rels):
    if not nodes: return ""
    parts = ["(n%d:%s {%s})" % (i, lab, ", ".join("%s: %s" % (k, lit(v)) for k, v in p.items())) for i, (lab, p) in enumerate(nodes)]
    parts += ["(n%d)-[:%s%s]->(n%d)" % (a, t, "" if w is None else " {w: %d}" % w, b) for a, t, b, w in rels]
    return "CREATE " + ", ".join(parts)

def build(cid, tmpl, nodes, rels, q):
    return {"id": cid, "tmpl": tmpl, "setup": setup_stmt(nodes, rels), "q": q, "ret": " RETURN " in q, "seed": {"nodes": nodes, "rels": rels}}

def seed(rng):
    n = rng.choice([0, 1, 2, 2, 3, 3, 4, 4, 5, 6]); nodes = []
    for k in range(n):
        p = {"k": k}
        if rng.random() < .7: p["i"] = rng.choice([0, 1, 2, 3, 5, 10, -1])
        if rng.random() < .5: p["s"] = rng.choice(["x", "y", "z", ""])
        if rng.random() < .4: p["b"] = rng.random() < .5
        if rng.random() < .35: p["li"] = rng.choice([[1], [1, 2], [3, 1, 2], [0]])
        nodes.append((rng.choice("AB"), p))
    rels = []
    if n:
        for _ in range(rng.choice([0, 0, 1, 2, 2, 3, 4, 6])):
            a = rng.randrange(n); b = a if rng.random() < .2 else rng.randrange(n)
            rels.append((a, rng.choice(["R", "R", "S"]), b, rng.choice([None, 1, 2, 3])))
    return nodes, rels

# (group, weight, [templates]); <X> placeholders are filled recursively
G = []
def g(name, w, *ts): G.append((name, w, ts))
g("merge_node", 10,
  "MERGE (n:<L> {k: <K>})", "MERGE (n:<L> {k: <K>}) RETURN n.k AS k, n.i AS i, labels(n) AS l",
  "MERGE (n:<L> {k: <K>}) ON CREATE SET n.i = <V> ON MATCH SET n.i = <V> RETURN n.i AS i",
  "MERGE (n:<L> {k: <K>}) ON CREATE SET n.s = <S> RETURN n.s AS s", "MERGE (n:<L> {k: <K>}) ON MATCH SET n.s = <S>, n.i = <V>",
  "MERGE (n:<L> {k: <K>, i: <V>})", "MERGE (n:<L> {k: <K>, i: <V>}) RETURN n.k AS k, n.i AS i",
  "MERGE (n:<L> {<MAPP>}) RETURN count(*) AS c", "MERGE (n:<L> {<MAPP>})", "MERGE (n:<L>) RETURN n.k AS k",
  "MERGE (n:<L>) ON CREATE SET n.k = <K> RETURN count(*) AS c", "MERGE (n {k: <K>})", "MERGE (n:A:B {k: <K>})",
  "MERGE (n:<L> {k: <K>}) SET n.i = <V>", "MERGE (n:<L> {k: <K>}) SET n:<L> RETURN labels(n) AS l",
  "MERGE (n:<L> {k: <K>}) ON CREATE SET n:<L> ON MATCH SET n += {s: <S>}", "MERGE (n:<L> {k: <K>}) ON CREATE SET n = {k: <K>, s: <S>}",
  "MERGE (n:<L> {k: <K>}) WITH n MATCH (m:<L>) RETURN count(m) AS c")
g("merge_null", 5,
  "MERGE (n:<L> {k: null})", "MERGE (n:<L> {i: null})", "MERGE (n:<L> {k: <K>, i: null})", "UNWIND [<K>, null] AS x MERGE (n:<L> {k: x})",
  "UNWIND [null, <K>] AS x MERGE (n:<L> {k: x})", "MATCH (a) MERGE (n:<L> {i: a.i})", "MATCH (a) MERGE (n:<L> {s: a.s}) RETURN count(*) AS c",
  "OPTIONAL MATCH (a {k: 99}) MERGE (n:<L> {k: a.k})", "CREATE (:<L> {k: 500}) MERGE (n:<L> {k: null})",
  "UNWIND [{k: 1}, {k: null}] AS m MERGE (n:<L> {k: m.k})", "MERGE (a:<L> {k: <K>}) MERGE (b:<L> {k: null})",
  "MERGE (n:<L> {k: <K>}) ON CREATE SET n.i = null", "MERGE (a:<L> {k: <K>})-[:R]->(b:<L> {k: null})",
  "MERGE (a:A {k: <K>})-[r:R {w: null}]->(b:B {k: <K>})")
g("merge_rel", 12,
  "<MP> MERGE (a)-[r:<RT>]->(b)", "<MP> MERGE (a)-[r:<RT>]->(b) RETURN count(*) AS c, count(r) AS cr", "<MP> MERGE (a)-[r:<RT>]-(b)",
  "<MP> MERGE (a)<-[r:<RT>]-(b)", "<MP> MERGE (a)-[r:<RT> {w: <V>}]->(b)",
  "<MP> MERGE (a)-[r:<RT>]->(b) ON CREATE SET r.w = <V> ON MATCH SET r.w = coalesce(r.w, 0) + 1 RETURN r.w AS w",
  "<MP> MERGE (a)-[r:<RT>]->(b) SET r.w = <V> RETURN r.w AS w", "<MP> MERGE (a)-[r:R]->(b) MERGE (b)-[s:S]->(a)",
  "<MP> MERGE (a)-[r:R]->(b) WITH a, b MERGE (a)-[r2:R]->(b) RETURN count(*) AS c",
  "MATCH (a:<L>) MERGE (a)-[r:<RT>]->(a)", "MATCH (a:<L>) MERGE (a)-[r:<RT>]->(a) RETURN count(*) AS c",
  "MATCH (a {k: <K>}) MERGE (a)-[r:<RT>]->(b:<L> {k: <K>})", "MATCH (a:<L>) MERGE (a)-[r:<RT>]->(b)",
  "MATCH (a:<L>) MERGE (a)-[r:<RT>]->(b) RETURN count(*) AS c", "MATCH (a) MERGE (a)-[:<RT>]->(:B {k: 50})",
  "MATCH (a) MERGE (a)<-[:<RT>]-(b:A {k: 60}) RETURN count(*) AS c", "MATCH (a)-[r:R]->(b) MERGE (a)-[r2:R]->(b) RETURN count(*) AS c",
  "MATCH (a)-[r:R]->(b) MERGE (b)-[r2:R]->(a)", "MATCH (a)-[r]->(b) MERGE (b)-[:<RT>]->(a)")
g("merge_path", 8,
  "MERGE (a:A {k: <K>})-[:R]->(b:B {k: <K>})", "MERGE (a:A {k: <K>})-[:R]->(b:B {k: <K>}) RETURN a.k AS ak, b.k AS bk",
  "MERGE (a:A {k: <K>})-[r:R {w: <V>}]->(b:B {k: <K>}) RETURN r.w AS w", "MERGE (a:A {k: <K>})-[:R]->(b:B {k: <K>})-[:S]->(c:A {k: <K>})",
  "MERGE (a:<L> {k: <K>})-[r:R]->(a)", "MERGE (a:<L> {k: <K>})-[:R]-(b:<L> {k: <K>})",
  "MERGE (a:<L> {k: <K>}) MERGE (b:<L> {k: <K>}) MERGE (a)-[r:<RT>]->(b) RETURN a.k AS ak, b.k AS bk",
  "MERGE (a:<L> {k: <K>}) MERGE (a)-[:<RT>]->(b:<L> {k: <K>})", "MERGE p = (a:A {k: <K>})-[:R]->(b:B {k: <K>}) RETURN length(p) AS len",
  "MERGE (a:A {k: <K>})-[:R]->(b:B {k: <K>}) MERGE (a)-[:R]->(b)")
g("merge_dup", 8,
  "UNWIND [<K>, <K>, <K>] AS x MERGE (n:<L> {k: x})", "UNWIND range(1, 3) AS x MERGE (n:<L> {k: x % 2}) RETURN count(*) AS c",
  "UNWIND [1, 1, 2] AS x MERGE (n:<L> {k: 40}) ON CREATE SET n.i = x ON MATCH SET n.i = coalesce(n.i, 0) + x RETURN n.i AS i",
  "UNWIND [1, 2] AS x MATCH (a) MERGE (a)-[:<RT>]->(:B {k: 50})",
  "UNWIND [<K>, <K>] AS x MATCH (a {k: x}) MERGE (a)-[r:<RT>]->(b:B {k: 51}) RETURN count(*) AS c",
  "UNWIND range(1, 3) AS x MERGE (n:<L> {k: <K>}) RETURN count(*) AS c", "MATCH (a) MERGE (n:<L> {k: 70}) RETURN count(*) AS c",
  "MATCH (a) MERGE (n:<L> {k: 70 + a.k}) RETURN count(*) AS c",
  "MATCH (a), (b) MERGE (n:<L> {k: 80}) ON CREATE SET n.i = 1 ON MATCH SET n.i = n.i + 1 RETURN n.i AS i",
  "UNWIND [1, 2, 1] AS x MERGE (a:A {k: x})-[:R]->(b:B {k: x}) RETURN count(*) AS c")
g("set_prop", 10,
  "<MN> SET <SETP>", "<MN> SET <SETP> RETURN n.k AS k, n.i AS i, n.s AS s", "<MN> SET <SETP>, <SETP>", "<MN> SET n.i = null",
  "<MN> SET n.i = null, n.s = null RETURN n.k AS k, n.i AS i", "<MN> SET n.<P> = null RETURN count(*) AS c",
  "<MN> SET n.i = n.i + <V> RETURN n.i AS i", "<MN> SET n.i = n.k * 2", "<MN> SET n.s = n.s + 'q' RETURN n.s AS s",
  "<MN> SET n.li = n.li + [<V>] RETURN n.li AS li", "<MN> SET n.li = [x IN n.li | x + 1]", "<MN> SET n.b = NOT n.b RETURN n.b AS b",
  "<MN> SET n.i = coalesce(n.i, 0) + 1 RETURN sum(n.i) AS s, count(*) AS c", "<MN> SET n.k = n.k + 1", "<MN> SET n.k = null",
  "<MN> SET n.i = n.k, n.s = toString(n.i) RETURN n.i AS i, n.s AS s", "<MN> SET n.i = n.s", "<MN> SET n.i = <S>",
  "<MN> SET n.x = 1.5 RETURN n.x AS x", "<MN> SET n.i = n.i + 1 SET n.i = n.i + 1 RETURN n.i AS i",
  "MATCH (n) WITH n ORDER BY n.k DESC SKIP 1 SET n.i = 0")
g("set_map", 8,
  "<MN> SET n = {k: n.k, i: <V>} RETURN n.k AS k, n.i AS i, n.s AS s", "<MN> SET n = {}", "<MN> SET n = {s: <S>, i: null} RETURN keys(n) AS ks",
  "<MN> SET n = n RETURN keys(n) AS ks", "<MN> SET n = properties(n)", "<MN> SET n += {i: <V>, s: <S>}", "<MN> SET n += {i: null} RETURN keys(n) AS ks",
  "<MN> SET n += {}", "<MN> SET n += {k: n.k + 10}", "<MN> SET n += {<MAPP>} RETURN properties(n) AS p", "<MN> SET n = {<MAPP>} RETURN properties(n) AS p",
  "<MP> SET a = b", "<MP> SET a += b", "<MP> SET a += properties(b) RETURN a.k AS ak, a.i AS ai", "<MP> SET a.i = b.i", "<MP> SET a.i = b.i, b.i = a.i",
  "<MP> SET a.i = b.k, b.i = a.k RETURN a.i AS ai, b.i AS bi", "<MP> SET a = {}, b = {k: 1}")
g("set_label", 6,
  "<MN> SET n:<L>", "<MN> SET n:A:B", "<MN> SET n:<L> RETURN labels(n) AS l", "<MN> SET n:<L>, n.i = <V> RETURN labels(n) AS l, n.i AS i",
  "<MN> SET n:A:B RETURN count(*) AS c", "<MN> SET n:<L> WITH n MATCH (m:<L>) RETURN count(m) AS c", "<MN> REMOVE n:<L> SET n:<L> RETURN labels(n) AS l",
  "<MN> SET n:<L> REMOVE n:<L>", "OPTIONAL MATCH (n {k: 99}) SET n:<L> RETURN count(*) AS c")
g("set_rel", 8,
  "<MR> SET r.w = <V>", "<MR> SET r.w = a.k + b.k RETURN r.w AS w", "<MR> SET r = {w: <V>}", "<MR> SET r += {w: null}", "<MR> SET r.w = null RETURN count(*) AS c",
  "<MR> SET r = {}", "<MR> SET r.t = <S> RETURN r.t AS t", "<MR> SET r += {w: coalesce(r.w, 0) + 1} RETURN r.w AS w",
  "<MR> SET r.w = coalesce(r.w, 0) + 1 RETURN r.w AS w", "<MR> SET r.w = a.i", "<MR> SET r.w = r.w + 1",
  "<MR> SET a.i = r.w, b.i = r.w RETURN a.i AS ai, b.i AS bi", "<MR> SET r.w = 1 RETURN count(r) AS c, sum(r.w) AS s")
g("null_entity", 5,
  "OPTIONAL MATCH (n {k: 99}) SET n.i = 1", "OPTIONAL MATCH (n {k: 99}) SET n += {i: 1} RETURN count(*) AS c", "OPTIONAL MATCH (n {k: 99}) SET n = {i: 1}",
  "OPTIONAL MATCH (n {k: 99}) REMOVE n.i", "OPTIONAL MATCH (n {k: 99}) REMOVE n:A", "OPTIONAL MATCH (n {k: 99}) DELETE n",
  "OPTIONAL MATCH (n {k: 99}) DETACH DELETE n RETURN count(*) AS c", "OPTIONAL MATCH (a {k: 99}) MERGE (a)-[:R]->(b:B {k: 5})",
  "OPTIONAL MATCH (a {k: 99}) CREATE (a)-[:R]->(b:B {k: 5})", "OPTIONAL MATCH (a {k: 99}) MERGE (n:A {k: 5}) RETURN count(*) AS c",
  "OPTIONAL MATCH (a {k: 99}) CREATE (n:A {k: 5}) RETURN count(*) AS c", "OPTIONAL MATCH (a {k: 99}) FOREACH (x IN [1] | CREATE (:A {k: 6}))",
  "OPTIONAL MATCH (a:A)-[r]->(b) SET r.w = 1 RETURN count(*) AS c", "OPTIONAL MATCH (a:A)-[r]->(b) SET b.i = 1",
  "MATCH (a:A) OPTIONAL MATCH (a)-[r]->(b) SET b.i = <V>", "MATCH (a:A) OPTIONAL MATCH (a)-[r]->(b) DELETE r",
  "MATCH (a) OPTIONAL MATCH (a)-[r]->(b) DETACH DELETE b", "MATCH (a) OPTIONAL MATCH (a)-[r]->(b) MERGE (a)-[:S]->(b)")
g("set_invalid", 5,
  "<MN> SET n.m = {a: 1}", "<MN> SET n.li = [1, 'a']", "<MN> SET n.li = [1, null]", "<MN> SET n.li = [[1]]", "<MN> SET n += {m: {a: 1}}",
  "<MN> SET n = {li: [1, null]}", "<MN> SET n.i = n", "<MN> SET n.i = <V>, n.m = {a: 1}", "<MN> SET n.i = 10 / (n.k - 1) RETURN n.i AS i",
  "UNWIND [1, 0] AS d <MN> SET n.i = 10 / d", "<MN> SET n.i = <V> WITH n SET n.li = [1, 'a']", "CREATE (:A {k: 1, m: {a: 1}})", "CREATE (:A {k: 1, li: [1, null]})",
  "<MN> SET n.i = <V> WITH n DELETE n", "<MN> SET n.i = <V> WITH n SET n.k = 1 / 0", "<MN> SET n.i = toInteger('abc') RETURN n.i AS i",
  "<MN> SET n.i = 'abc' RETURN n.i AS i, n.k AS k", "<MN> SET n.f = 1.5, n.i = n.f * 2 RETURN n.i AS i")
g("remove", 8,
  "<MN> REMOVE n.<P>", "<MN> REMOVE n.<P> RETURN n.k AS k, keys(n) AS ks", "<MN> REMOVE n.i, n.s", "<MN> REMOVE n.k", "<MN> REMOVE n.zzz", "<MN> REMOVE n:A",
  "<MN> REMOVE n:B RETURN labels(n) AS l", "<MN> REMOVE n:A:B RETURN labels(n) AS l, n.k AS k", "<MN> REMOVE n:A, n.i",
  "<MN> REMOVE n:<L> WITH n MATCH (m) WHERE size(labels(m)) = 0 RETURN count(m) AS c", "<MN> REMOVE n:<L> WITH n MATCH (m:<L>) RETURN count(m) AS c",
  "<MN> SET n:B REMOVE n:A RETURN labels(n) AS l", "<MN> REMOVE n.i RETURN n.i AS i", "<MR> REMOVE r.w RETURN count(*) AS c", "<MR> REMOVE r.w, a.i",
  "<MR> REMOVE a:A", "<MN> REMOVE n.i SET n.i = <V> RETURN n.i AS i")
g("delete", 14,
  "<MN> DELETE n", "<MN> DETACH DELETE n", "<MN> DETACH DELETE n RETURN count(*) AS c", "<MN> DELETE n RETURN count(*) AS c",
  "MATCH (n) WHERE NOT (n)--() DELETE n", "MATCH (n) WHERE NOT (n)-->() DETACH DELETE n", "MATCH (n) WHERE NOT (n)--() DELETE n RETURN count(*) AS c",
  "MATCH ()-[r]->() DELETE r", "MATCH ()-[r:<RT>]->() DELETE r RETURN count(*) AS c", "MATCH (a)-[r]->(b) DELETE r, a", "MATCH (a)-[r]->(b) DELETE a, r, b",
  "MATCH (a)-[r]->(b) DETACH DELETE a, b", "MATCH (n)-[r]-() DELETE n, r", "MATCH (n) OPTIONAL MATCH (n)-[r]-() DELETE r, n",
  "MATCH (n) OPTIONAL MATCH (n)-[r]-() DELETE n, r RETURN count(*) AS c", "<MN> DELETE n, n", "MATCH p = (a)-[r]->(b) DELETE p",
  "MATCH p = (a)-[r]->(b) DETACH DELETE p", "MATCH p = (a)-[r]->(b) DELETE r", "<MN> DELETE n.k", "<MN> DELETE 1", "<MN> DELETE n.i",
  "MATCH (n {k: <K>}) DELETE n RETURN n.k AS k", "MATCH (n {k: <K>}) DETACH DELETE n RETURN n.k AS k",
  "MATCH (n {k: <K>}) DETACH DELETE n WITH n MATCH (m) RETURN count(m) AS c",
  "MATCH (n:<L>) DETACH DELETE n WITH count(*) AS c MATCH (m) RETURN c, count(m) AS rest", "MATCH (n:<L>) DELETE n WITH count(*) AS c MATCH (m) RETURN c, count(m) AS rest",
  "MATCH (a)-[r]->(b) DELETE r WITH a, b CREATE (a)-[:S]->(b)", "MATCH (n) DETACH DELETE n CREATE (:A {k: 100})",
  "MATCH (n) WITH n ORDER BY n.k LIMIT 2 DETACH DELETE n", "MATCH (a)-[r]->(b) DELETE r RETURN count(*) AS c, count(a) AS ca", "MATCH (a)-[r]-(b) DELETE r",
  "MATCH (a)-[r]-(b) DETACH DELETE a", "MATCH (a:A)-[r]->(b) DELETE a, r", "MATCH (n) DELETE n WITH 1 AS z MATCH (m) RETURN count(m) AS c",
  "MATCH (a)-[r:R]->(b) DELETE r MERGE (a)-[r2:R]->(b) RETURN count(*) AS c", "MATCH (a)-[r:R]->(b) DELETE r CREATE (a)-[r2:R]->(b) RETURN count(*) AS c",
  "MATCH (n) WHERE n.i IS NOT NULL DETACH DELETE n", "MATCH (a), (b) WHERE a.k < b.k DETACH DELETE a, b")
g("create", 12,
  "CREATE (n:<L> {k: <K>, i: <V>})", "CREATE (n:<L> {k: <K>, i: <V>}) RETURN n.k AS k, n.i AS i, labels(n) AS l", "CREATE (n:A:B {k: <K>})",
  "CREATE (n:<L>) RETURN count(*) AS c", "CREATE (n {k: 5})", "CREATE (n:<L> {k: <K>, i: null}) RETURN keys(n) AS ks",
  "CREATE (a:A {k: 30})-[:R {w: 1}]->(b:B {k: 31}) RETURN a.k AS ak, b.k AS bk", "CREATE (a:A {k: 30})-[:R]->(b:B {k: 31})-[:S]->(c:A {k: 32})",
  "CREATE (a:A {k: 30}), (a)-[:R]->(a)", "CREATE (a:A {k: 30})-[:R]->(a)", "CREATE (a:A {k: 30})-[r:R {w: <V>}]->(a) RETURN r.w AS w, type(r) AS t",
  "<MP> CREATE (a)-[:<RT> {w: <V>}]->(b)", "<MP> CREATE (a)-[r:<RT>]->(b) RETURN count(r) AS c", "<MP> CREATE (a)-[:<RT>]->(b), (b)-[:<RT>]->(a)",
  "MATCH (a:<L>) CREATE (a)-[:<RT>]->(a)", "MATCH (a:<L>) CREATE (a)<-[:<RT>]-(a)", "<MN> CREATE (n)-[:<RT>]->(m:<L> {k: n.k + 100}) RETURN count(*) AS c",
  "<MN> CREATE (m:<L> {k: n.k + 100}) RETURN count(*) AS c", "<MN> CREATE (m:<L> {k: n.k + 100, i: n.i}) RETURN m.k AS k, m.i AS i",
  "MATCH (a)-[r:R]->(b) CREATE (a)-[:R]->(b)", "MATCH (a)-[r]->(b) CREATE (b)-[:S]->(a) RETURN count(*) AS c", "MATCH (a), (b) CREATE (a)-[:S]->(b)",
  "MATCH (n) CREATE (n)-[:R]->(n)", "<MN> SET n:B CREATE (:A {k: n.k + 100})", "<MN> CREATE (m:A {k: 1}) WITH n, m CREATE (n)-[:R]->(m) RETURN count(*) AS c",
  "CREATE (a:A {k: 1})-[:R]-(b:B {k: 2})", "<MP> CREATE (a)-[r]->(b)", "<MP> CREATE (a)-[:R|S]->(b)", "CREATE (a:A {k: 1}), (a:B)", "CREATE (a:A {k: 1}) CREATE (a:B)",
  "CREATE (a)-[:R]->(b) RETURN count(*) AS c", "CREATE (n:A {k: 1}), (n)-[:R]->(m), (m)-[:S]->(n) RETURN count(*) AS c",
  "CREATE (a:A {k: <K>}) CREATE (a)-[:R]->(a) RETURN a.k AS k", "CREATE (n:<L> {k: 1}) SET n.i = 2 RETURN n.k AS k, n.i AS i",
  "CREATE (n:<L> {k: <K>}) WITH n SET n.i = <V> WITH n RETURN n.i AS i")
g("create_unwind", 10,
  "UNWIND range(1, 3) AS x CREATE (n:<L> {k: 20 + x, i: x})",
  "UNWIND range(1, 3) AS x CREATE (n:<L> {k: 20 + x, i: x}) RETURN count(n) AS c, sum(n.i) AS s, collect(n.k) AS ks",
  "UNWIND [1, 2] AS x CREATE (:A {k: x})-[:R]->(:B {k: x})", "UNWIND [{k: 20, i: 1}, {k: 21, s: 'q'}] AS m CREATE (n:B) SET n = m RETURN keys(n) AS ks",
  "UNWIND [{k: 20, i: 1}, {k: 21, s: 'q'}] AS m CREATE (n:B) SET n += m",
  "UNWIND [{k: 20, i: 1}, {k: 21, s: 'q'}] AS m CREATE (n:B {k: m.k, i: m.i, s: m.s}) RETURN n.k AS k, n.i AS i, n.s AS s",
  "UNWIND [] AS x CREATE (:A {k: 99})", "UNWIND [] AS x CREATE (:A {k: 99}) RETURN count(*) AS c", "UNWIND [1, null] AS x CREATE (n:A {k: x}) RETURN keys(n) AS ks",
  "UNWIND [{a: 1}, {a: 2}] AS m CREATE (n:A {k: m.a, i: m.zzz}) RETURN keys(n) AS ks", "UNWIND range(1, 2) AS x UNWIND range(1, 2) AS y CREATE (:A {k: x * 10 + y})",
  "UNWIND [[1, 2], [3]] AS l CREATE (n:A {k: 1, li: l}) RETURN n.li AS li", "UNWIND [1, 1, 1] AS x CREATE (:A {k: 1})",
  "UNWIND range(1, 3) AS x MATCH (n {k: <K>}) CREATE (n)-[:S {w: x}]->(:A {k: 40 + x}) RETURN count(*) AS c", "UNWIND range(1, 3) AS x CREATE (a:A {k: 50 + x}) CREATE (a)-[:R]->(a)",
  "UNWIND [0, 1] AS x UNWIND [0, 1] AS y MATCH (a {k: x}), (b {k: y}) CREATE (a)-[:S]->(b) RETURN count(*) AS c")
g("foreach", 10,
  "FOREACH (x IN [1, 2, 3] | CREATE (:A {k: 60 + x}))", "FOREACH (x IN [1, 1, 2] | MERGE (:B {k: x}))", "FOREACH (x IN [1, 1, 2] | MERGE (n:B {k: x}) ON CREATE SET n.i = x)",
  "<MN> FOREACH (x IN [1, 2] | SET n.i = x)", "<MN> FOREACH (x IN [n.k] | SET n.i = x)", "<MN> FOREACH (x IN [1] | SET n.i = x) RETURN n.i AS i",
  "MATCH p = (a)-[r]->(b) FOREACH (n IN nodes(p) | SET n.i = 7)", "MATCH p = (a)-[r]->(b) FOREACH (q IN relationships(p) | SET q.w = 9)",
  "MATCH p = (a)-[r]->(b) FOREACH (n IN nodes(p) | DETACH DELETE n)", "MATCH p = (a)-[r]->(b) FOREACH (n IN nodes(p) | DELETE n)", "<MN> FOREACH (x IN [] | DETACH DELETE n)",
  "FOREACH (x IN [1, 2] | FOREACH (y IN [1, 2] | CREATE (:A {k: x * 10 + y})))", "FOREACH (x IN null | CREATE (:A {k: 1}))",
  "MATCH (n:<L>) WITH collect(n) AS ns FOREACH (m IN ns | SET m.i = size(ns))", "FOREACH (x IN [1, 2] | CREATE (a:A {k: x}) MERGE (a)-[:R]->(b:B {k: x}))",
  "<MN> FOREACH (x IN range(1, 2) | CREATE (n)-[:S]->(:A {k: x}))", "FOREACH (x IN [1, 2] | CREATE (:A {k: 90 + x})) WITH 1 AS z MATCH (m:A) RETURN count(m) AS c",
  "MATCH (a), (b) WHERE a.k < b.k FOREACH (x IN [1] | MERGE (a)-[:S]->(b))", "<MN> FOREACH (x IN [1, 2] | SET n.i = x, n.s = 'f')",
  "<MN> FOREACH (x IN [1, 2] | REMOVE n.i)", "<MN> FOREACH (x IN [1] | REMOVE n:A SET n:B)")
g("write_return", 6,
  "CREATE (n:A {k: 70, i: 5}) RETURN n.k AS k, n.i AS i, labels(n) AS l, keys(n) AS ks", "CREATE (a:A {k: 70})-[r:R {w: 2}]->(b:B {k: 71}) RETURN r.w AS w, type(r) AS t, a.k AS ak, b.k AS bk",
  "<MN> SET n.i = <V> RETURN n.i AS i, n.k AS k", "<MN> SET n.i = null RETURN n.i AS i, n.i IS NULL AS isn", "<MN> SET n = {} RETURN keys(n) AS ks", "<MN> SET n:B RETURN labels(n) AS l",
  "<MN> SET n.i = <V> RETURN properties(n) AS p", "<MN> SET n.i = <V> RETURN n.i + 1 AS j, n.s AS s",
  "<MN> SET n.i = coalesce(n.i, 0) + n.k RETURN sum(n.i) AS s, max(n.i) AS mx, min(n.i) AS mn, collect(n.i) AS cs", "<MN> REMOVE n.i RETURN n.i AS i",
  "<MN> SET n.i = <V> RETURN count(*) AS c, sum(n.i) AS s", "<MN> SET n.s = 'u' RETURN collect(n.s) AS ss")
g("with_after_write", 12,
  "MATCH (n:A) SET n.i = 5 WITH n WHERE n.k > 0 SET n.s = 'x' RETURN n.k AS k, n.s AS s", "<MN> SET n.i = 5 WITH n.i AS v, count(*) AS c RETURN v, c",
  "<MN> SET n.i = n.k WITH n ORDER BY n.k DESC SKIP 1 SET n.s = 'q' RETURN n.k AS k, n.s AS s", "MATCH (n) SET n.i = 1 WITH count(*) AS c CREATE (:B {k: 500, i: c})",
  "CREATE (a:A {k: 80}) WITH a MATCH (m:A) RETURN count(m) AS c", "CREATE (a:A {k: 80}) WITH a MATCH (a)-[r]-() RETURN count(r) AS c",
  "<MN> CREATE (m:B {k: n.k + 100}) WITH n, m MATCH (m) RETURN count(*) AS c", "<MN> SET n:B WITH n MATCH (m:B) RETURN count(m) AS c",
  "<MN> REMOVE n:A WITH n MATCH (m:A) RETURN count(m) AS c", "<MN> SET n.i = 7 WITH n MATCH (m {i: 7}) RETURN count(m) AS c",
  "MATCH (n) DETACH DELETE n WITH count(*) AS c MATCH (m) RETURN c, count(m) AS rest", "MERGE (a:<L> {k: <K>}) WITH a MERGE (a)-[:R]->(b:B {k: <K>}) RETURN a.k AS ak, b.k AS bk",
  "CREATE (n:A {k: 1}) WITH n CREATE (n)-[:R]->(m:B {k: 2}) WITH m MATCH (m)<-[r]-(x) RETURN x.k AS xk, type(r) AS t",
  "<MN> SET n.i = 1 WITH n MATCH (m) WHERE m.i = 1 RETURN count(m) AS c", "<MN> SET n.i = <V> WITH n.i AS v CREATE (:A {k: 200, i: v})",
  "<MN> WITH n SET n.i = 1 WITH n MATCH (n)-[r]-() SET r.w = n.i RETURN count(r) AS c",
  "CREATE (a:A {k: 300}) WITH a CREATE (b:A {k: 301}) WITH a, b CREATE (a)-[:R]->(b) WITH a, b MATCH (x)-[r]->(y) RETURN count(r) AS c",
  "<MN> SET n.i = <V> WITH n MATCH (n)-[r]->(m) SET m.i = n.i RETURN count(*) AS c", "<MN> DETACH DELETE n WITH count(*) AS c CREATE (:A {k: 400, i: c})")
g("halloween", 8,
  "MATCH (n:<L>) CREATE (m:<L> {k: n.k + 100})", "MATCH (n:<L>) CREATE (m:<L> {k: n.k + 100}) RETURN count(*) AS c", "MATCH (n) CREATE (m:A {k: 100 + n.k}) RETURN count(*) AS c",
  "MATCH (n:<L>) CREATE (n)-[:S]->(:<L> {k: n.k + 100}) RETURN count(*) AS c", "MATCH (a)-[r:R]->(b) CREATE (a)-[:R]->(b) RETURN count(*) AS c",
  "MATCH (a)-[r]->(b) CREATE (b)-[:S]->(a)", "MATCH (n) CREATE (n)-[:R]->(n) RETURN count(*) AS c", "MATCH (a:A) MERGE (b:A {k: a.k + 100}) RETURN count(*) AS c",
  "MATCH (a:A) MERGE (b:A {k: a.k + 1}) RETURN count(*) AS c", "MATCH (a:A) MERGE (a)-[:R]->(b:A {k: a.k + 100}) RETURN count(*) AS c",
  "MATCH (a)-[:R]->(b) MERGE (b)-[:R]->(c:A {k: 500 + b.k}) RETURN count(*) AS c", "MATCH (n) SET n.k = n.k + 100 RETURN count(*) AS c",
  "MATCH (n {i: 1}) SET n.i = 2 RETURN count(*) AS c", "MATCH (n) WHERE n.i < 3 SET n.i = n.i + 10 RETURN count(*) AS c", "MATCH (n:A) SET n:B WITH n MATCH (m:B) RETURN count(*) AS c",
  "MATCH (n:A) SET n:B RETURN count(*) AS c", "MATCH (n:A) REMOVE n:A RETURN count(*) AS c", "MATCH (n) WHERE NOT n:B SET n:B RETURN count(*) AS c",
  "MATCH (n) WHERE n:A CREATE (m:A {k: 1}) RETURN count(*) AS c", "MATCH (a:A), (b:A) CREATE (:A {k: 1}) RETURN count(*) AS c")
g("agg_write", 6,
  "MATCH (n:<L>) WITH count(n) AS c CREATE (:B {k: 200, i: c})", "MATCH (n:<L>) WITH collect(n) AS ns UNWIND ns AS m SET m.i = size(ns) RETURN count(*) AS c",
  "MATCH (n) WITH n.i AS g, count(*) AS c CREATE (:B {k: 300, i: c})", "MATCH (n:<L>) WITH sum(n.i) AS s CREATE (:A {k: 1, i: s}) RETURN s",
  "MATCH (n:<L>) WITH max(n.k) AS m MERGE (x:A {k: m + 1}) RETURN x.k AS k", "MATCH (n:<L>) WITH min(n.k) AS m MERGE (x:A {k: m}) RETURN count(*) AS c",
  "MATCH (n) WITH collect(n.k) AS ks CREATE (:A {k: 600, li: ks}) RETURN size(ks) AS sz",
  "UNWIND range(1, 4) AS x CREATE (n:A {k: 100 + x, i: x}) RETURN count(n) AS c, sum(n.i) AS s, collect(n.k) AS ks",
  "UNWIND range(1, 4) AS x MERGE (n:A {k: 100 + x % 2}) RETURN count(n) AS c, count(DISTINCT n) AS d",
  "MATCH (n:<L>) SET n.i = coalesce(n.i, 0) + 1 RETURN sum(n.i) AS s, count(*) AS c", "MATCH (n) WITH count(*) AS c MERGE (x:A {k: c}) RETURN x.k AS k",
  "MATCH (n) WITH count(*) AS c UNWIND range(1, c) AS i CREATE (:B {k: 700 + i})", "CREATE (n:A {k: 1}) WITH count(*) AS c RETURN c")
g("zero_rows", 6,
  "MATCH (n {k: 999}) SET n.i = 1", "MATCH (n {k: 999}) CREATE (:A {k: 1})", "MATCH (n:A) WHERE false DELETE n", "MATCH (n {k: 999}) MERGE (m:A {k: 5})",
  "MATCH (n {k: 999}) MERGE (m:A {k: 5}) RETURN count(*) AS c", "OPTIONAL MATCH (n {k: 999}) MERGE (m:A {k: 5}) RETURN count(*) AS c", "MATCH (n {k: 999}) WITH n CREATE (:A {k: 1})",
  "UNWIND [] AS x MERGE (:A {k: 5})", "MATCH (n:A) WHERE n.i > 1000 FOREACH (x IN [1] | CREATE (:A {k: 77}))", "MATCH (n {k: 999}) WITH count(*) AS c CREATE (:A {k: c})",
  "MATCH (n {k: 999}) WITH count(*) AS c MERGE (:A {k: c}) RETURN c", "MATCH (n {k: 999}) DETACH DELETE n RETURN count(*) AS c",
  "MATCH (n {k: 999}) SET n.i = 1 RETURN count(*) AS c, sum(n.i) AS s, collect(n.i) AS cs", "MATCH (n {k: 999}) REMOVE n:A",
  "MATCH (n {k: 999}) FOREACH (x IN [1] | CREATE (:A {k: 3}))", "MATCH (a {k: 999}), (b) CREATE (a)-[:R]->(b)", "UNWIND [] AS x CREATE (:A {k: 99}) RETURN count(*) AS c",
  "CREATE (:A {k: 5}) WITH 1 AS z MATCH (n {k: 999}) SET n.i = 1 RETURN count(*) AS c")
g("fail", 14,
  "CREATE (:A {k: 500}) WITH 1 AS z RETURN 1 / (z - 1) AS e", "UNWIND [1, 0] AS d CREATE (:A {k: 100 / d})", "UNWIND [1, 0, 2] AS d MERGE (:A {k: 100 / d}) RETURN count(*) AS c",
  "MATCH (n) SET n.i = 10 / (n.k - 1)", "MATCH (n) SET n.i = 7 WITH n DELETE n", "CREATE (:A {k: 700}) WITH 1 AS z MATCH (n:A) DELETE n",
  "CREATE (:A {k: 701}) WITH 1 AS z MATCH (n) DELETE n", "MERGE (:A {k: 702}) MERGE (:A {k: null})", "UNWIND [1, 2] AS x CREATE (:A {k: 710 + x}) WITH x RETURN 1 / (x - 2) AS e",
  "MATCH (n:A) SET n.i = 99 WITH n RETURN 1 / (n.k - n.k) AS e", "CREATE (:A {k: 720}) WITH 1 AS z CREATE (:A {k: 721, m: {a: 1}})",
  "MATCH (n) WITH n SET n.i = 1 WITH n DETACH DELETE n WITH 1 AS z RETURN 1 / 0 AS e", "MATCH (a:A) CREATE (a)-[:R]->(:B {k: 730}) WITH a RETURN 1 / (a.k - a.k) AS e",
  "FOREACH (x IN [1, 2] | CREATE (:A {k: 740 + x})) WITH 1 AS z RETURN 1 / (z - 1) AS e", "CREATE (:A {k: 760}) WITH 1 AS z RETURN sqrt('a') AS e",
  "CREATE (:A {k: 761}) WITH 1 AS z RETURN 'a' * 2 AS e", "CREATE (:A {k: 762}) WITH 1 AS z RETURN size(5) AS e",
  "MERGE (a:A {k: 770}) WITH a MERGE (b:B {k: 771}) WITH a, b CREATE (a)-[:R]->(b) WITH a RETURN a.k / 0 AS e",
  "UNWIND range(1, 3) AS x MERGE (:A {k: 780 + x}) WITH x RETURN CASE WHEN x = 3 THEN 1 / 0 ELSE x END AS e",
  "MATCH (a:A) DETACH DELETE a WITH 1 AS z RETURN 1 / 0 AS e", "MATCH (n) REMOVE n.i WITH n SET n.s = 1 / 0")

def fill(rng, n, t, depth=0):
    K = lambda: str(rng.choice(list(range(max(n, 1))) * 2 + [7, 9]))
    L = lambda: rng.choice("AB")
    V = lambda: str(rng.choice([0, 1, 2, 3, 5, 10, -1, 100]))
    S = lambda: "'" + rng.choice(["x", "y", "z", "", "w"]) + "'"
    P = lambda: rng.choice(["i", "s", "b", "li"])
    PV = {"i": lambda: V(), "s": S, "b": lambda: rng.choice(["true", "false"]), "li": lambda: rng.choice(["[1]", "[1, 2]", "[3, 1, 2]", "[0]", "[]"])}
    def mapp(): p = P(); return "%s: %s" % (p, PV[p]())
    def setp(): p = P(); return "n.%s = %s" % (p, PV[p]())
    D = {"K": K, "L": L, "V": V, "S": S, "P": P, "RT": lambda: rng.choice(["R", "S"]), "MAPP": mapp, "SETP": setp,
         "MN": lambda: rng.choice(["MATCH (n:A)", "MATCH (n:B)", "MATCH (n)", "MATCH (n {k: <K>})", "MATCH (n:<L> {k: <K>})", "MATCH (n) WHERE n.i >= <V>", "MATCH (n:A) WHERE n.k < <K>",
                                   "MATCH (n) WHERE n.i IS NULL", "MATCH (n) WHERE n.s = <S>", "MATCH (n:B)", "MATCH (n:A)"]),
         "MP": lambda: rng.choice(["MATCH (a:A), (b:B)", "MATCH (a), (b) WHERE a.k < b.k", "MATCH (a {k: <K>}), (b {k: <K>})", "MATCH (a:A), (b:A)", "MATCH (a), (b) WHERE a.k <= b.k",
                                   "MATCH (a:<L>), (b:<L>) WHERE a.k <> b.k"]),
         "MR": lambda: rng.choice(["MATCH (a)-[r]->(b)", "MATCH (a)-[r:R]->(b)", "MATCH (a)-[r:S]->(b)", "MATCH (a:A)-[r]->(b)", "MATCH (a)-[r]-(b)", "MATCH (a)-[r:R]->(b) WHERE a <> b"])}
    while re.search(r"<([A-Z]+)>", t):
        t = re.sub(r"<([A-Z]+)>", lambda m: D[m.group(1)](), t, count=1)
    return t

def fail_tail(q):
    if " RETURN " in q: return q.replace(" RETURN ", " RETURN 1 / 0 AS _e, ", 1)
    return q + " WITH 1 AS _z RETURN 1 / (_z - 1) AS _e"

def gen(out, N, sd):
    rng = random.Random(sd); names = [x[0] for x in G]; ws = [x[1] for x in G]
    with open(out, "w") as o:
        for i in range(N):
            gi = rng.choices(range(len(G)), ws)[0]; name, _, ts = G[gi]
            nodes, rels = seed(rng); nodes = [(l, p) for l, p in nodes]
            q = fill(rng, len(nodes), rng.choice(ts)); tmpl = name
            if name != "fail" and rng.random() < 0.12: q = fail_tail(q); tmpl = name + "+fail"
            o.write(json.dumps(build("w%05d" % i, tmpl, nodes, rels, q)) + "\n")

if sys.argv[1] == "gen": gen(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
else:
    with open(sys.argv[3], "w") as o:
        for c in json.load(open(sys.argv[2])):
            o.write(json.dumps(build(c["id"], c.get("tmpl", "manual"), [tuple(x) for x in c["nodes"]], [tuple(x) for x in c["rels"]], c["q"])) + "\n")
