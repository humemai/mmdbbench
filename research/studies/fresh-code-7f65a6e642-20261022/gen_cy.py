#!/usr/bin/env python3
# REMOVE WHEN: see run.sh. gen_cy.py OUT.jsonl : #10544 differential queries (DISTINCT/grouping on temporals, quantified path patterns) for TArc (ArcadeDB) and run_neo4j.py (Neo4j).
import json, itertools, sys
Q = []
def add(id, q, write=False, qn=None, ordered=False):
    d = {"id": id, "q": q, "ordered": ordered}
    if write: d["write"] = True
    if qn: d["qn"] = qn
    Q.append(d)
add("setup", "CREATE (n0:N {id:0,k:0}),(n1:N {id:1,k:1}),(n2:N {id:2,k:2}),(n3:N {id:3,k:0}),(n4:N {id:4,k:1}),(n5:N {id:5,k:2}),(n6:N {id:6,k:0}),(n7:N {id:7,k:1}),"
    "(n0)-[:R {w:1}]->(n1),(n0)-[:R {w:2}]->(n1),(n1)-[:R {w:3}]->(n2),(n2)-[:R {w:4}]->(n3),(n3)-[:R {w:5}]->(n0),(n1)-[:R {w:6}]->(n1),(n2)-[:R {w:7}]->(n4),(n4)-[:R {w:8}]->(n5),(n5)-[:R {w:9}]->(n2),"
    "(n0)-[:S {w:1}]->(n2),(n2)-[:S {w:2}]->(n5),(n6)-[:S {w:3}]->(n7)", write=True)
# ---- temporal DISTINCT / grouping keys
T = {
 "dur": ["duration('PT1H')", "duration('PT60M')", "duration({hours:1})", "duration('PT3600S')", "duration('P1D')", "duration('PT24H')", "duration('P1M')", "duration('P30D')", "duration({months:1})", "duration('PT0S')", "duration({seconds:1, nanoseconds:500000000})", "duration({milliseconds:1500})", "duration('P1Y')", "duration('P12M')"],
 "date": ["date('2020-01-01')", "date({year:2020, month:1, day:1})", "date('2020-01-02')", "date('2020-W01-3')", "date('2020-001')"],
 "ldt": ["localdatetime('2020-01-01T00:00:00')", "localdatetime('2020-01-01T00:00')", "localdatetime({year:2020,month:1,day:1})", "localdatetime('2020-01-01T00:00:00.000000001')"],
 "dt": ["datetime('2020-01-01T00:00:00Z')", "datetime('2020-01-01T01:00:00+01:00')", "datetime('2019-12-31T23:00:00-01:00')", "datetime('2020-01-01T00:00:00+00:00')", "datetime({year:2020,month:1,day:1,timezone:'UTC'})", "datetime({year:2020,month:1,day:1,timezone:'Europe/Amsterdam'})", "datetime('2020-01-01T01:00:00[Europe/Amsterdam]')", "datetime('2020-01-01T00:00:00[UTC]')", "datetime({epochSeconds:1577836800})", "datetime('2020-07-01T00:00:00+02:00')", "datetime('2020-07-01T00:00:00[Europe/Amsterdam]')"],
 "lt": ["localtime('10:00')", "localtime('10:00:00')", "localtime('10:00:00.0')", "localtime('10:00:01')"],
 "tm": ["time('10:00:00Z')", "time('11:00:00+01:00')", "time('10:00:00+00:00')", "time('10:00:00+01:00')", "time('09:00:00-01:00')"],
}
for k, vs in T.items():
    lst = ", ".join(vs)
    add(f"d.{k}.countdistinct", f"UNWIND [{lst}] AS x RETURN count(DISTINCT x) AS c")
    add(f"d.{k}.distinctstr", f"UNWIND [{lst}] AS x WITH DISTINCT x AS d RETURN toString(d) AS v ORDER BY v", ordered=True)
    add(f"d.{k}.group", f"UNWIND [{lst}] AS x WITH x AS d, count(*) AS c RETURN toString(d) AS v, c ORDER BY v", ordered=True)
    add(f"d.{k}.collectdistinct", f"UNWIND [{lst}] AS x RETURN size(collect(DISTINCT x)) AS c")
    add(f"d.{k}.union", f"UNWIND [{lst}] AS x RETURN x AS d UNION UNWIND [{lst}] AS y RETURN y AS d", qn=None)
    add(f"d.{k}.eq", f"WITH [{lst}] AS l UNWIND range(0, size(l)-1) AS i UNWIND range(0, size(l)-1) AS j RETURN i, j, l[i] = l[j] AS e ORDER BY i, j", ordered=True)
    add(f"d.{k}.inlist", f"WITH [{lst}] AS l UNWIND l AS x RETURN toString(x) AS v, x IN l AS m, size([y IN l WHERE y = x]) AS n ORDER BY v", ordered=True)
    # distinct in lists / maps
    add(f"d.{k}.listkey", f"UNWIND [{lst}] AS x WITH [x] AS lk RETURN count(DISTINCT lk) AS c")
    add(f"d.{k}.mapkey", f"UNWIND [{lst}] AS x WITH {{a: x}} AS mk RETURN count(DISTINCT mk) AS c")
    add(f"d.{k}.sizegroup", f"UNWIND [{lst}] AS x WITH x, 1 AS one RETURN count(*) AS c, count(DISTINCT x) AS dd")
# mixed
add("d.mix.numeric", "UNWIND [1, 1.0, 2, 2.0, 0.5, -0.0, 0.0, 9007199254740993, 9007199254740992.0] AS x RETURN count(DISTINCT x) AS c")
add("d.mix.numlist", "UNWIND [[1], [1.0], [2], [1,2], [1.0,2.0]] AS x RETURN count(DISTINCT x) AS c")
add("d.mix.durlist", "UNWIND [[duration('PT1H')], [duration('PT60M')]] AS x RETURN count(DISTINCT x) AS c")
add("d.mix.durmap", "UNWIND [{a: duration('PT1H')}, {a: duration('PT60M')}] AS x RETURN count(DISTINCT x) AS c")
add("d.mix.dtlist", "UNWIND [[datetime('2020-01-01T00:00:00Z')], [datetime('2020-01-01T01:00:00+01:00')]] AS x RETURN count(DISTINCT x) AS c")
add("d.mix.nulls", "UNWIND [null, null, 1, 1] AS x RETURN count(DISTINCT x) AS c, count(x) AS d")
add("d.mix.nullinlist", "UNWIND [[null], [null], [1, null]] AS x RETURN count(DISTINCT x) AS c")
add("d.mix.dateVsDt", "UNWIND [date('2020-01-01'), localdatetime('2020-01-01T00:00:00'), datetime('2020-01-01T00:00:00Z')] AS x RETURN count(DISTINCT x) AS c")
add("d.mix.durvsstr", "UNWIND [duration('PT1H'), 'PT1H'] AS x RETURN count(DISTINCT x) AS c")
# graph-based DISTINCT on stored temporal properties
add("d.stored.dur", "CREATE (:T {d: duration('PT1H')}), (:T {d: duration('PT60M')}), (:T {d: duration({minutes: 60})}), (:T {d: duration('P1D')}), (:T {d: duration('PT24H')}), (:T {dt: datetime('2020-01-01T00:00:00Z')}), (:T {dt: datetime('2020-01-01T01:00:00+01:00')})", write=True)
add("d.stored.q1", "MATCH (t:T) WHERE t.d IS NOT NULL RETURN count(DISTINCT t.d) AS c")
add("d.stored.q2", "MATCH (t:T) WHERE t.d IS NOT NULL WITH t.d AS d, count(*) AS c RETURN toString(d) AS v, c ORDER BY v", ordered=True)
add("d.stored.q3", "MATCH (t:T) WHERE t.dt IS NOT NULL RETURN count(DISTINCT t.dt) AS c")
add("d.stored.q4", "MATCH (a:T), (b:T) WHERE a.d = b.d AND a <> b RETURN count(*) AS c")
add("d.stored.q5", "MATCH (t:T) WHERE t.d IS NOT NULL RETURN DISTINCT toString(t.d) AS v ORDER BY v", ordered=True)
# ---- quantified path patterns
quants = ["{1,2}", "{0,2}", "{2}", "{1,3}", "{2,}", "+", "*", "{0,1}", "{3}"]
inner = {
 "r": "(x:N)-[:R]->(y:N)",
 "rw": "(x:N)-[:R]->(y:N) WHERE y.id <> 4",
 "rid": "(x:N)-[:R]->(y:N) WHERE x.id < y.id",
 "rw2": "(x)-[e:R]->(y) WHERE e.w > 2",
 "any": "(x)-[]->(y)",
 "two": "(x)-[:R]->(m)-[:R]->(y)",
 "kk": "(x:N)-[:R|S]->(y:N) WHERE x.k <> y.k",
 "un": "(x)-[:R]-(y)",
 "inc": "(x)<-[:R]-(y)",
}
for (iname, ipat), qn in itertools.product(inner.items(), quants):
    if qn in ("{2,}", "+", "*") and iname in ("un", "any", "kk", "inc", "two"):
        continue  # unbounded on cyclic data over dense patterns: skip
    base = f"(a:N {{id: 0}}) ({ipat}){qn} (b)"
    add(f"q.{iname}.{qn}.cnt", f"MATCH {base} RETURN count(*) AS c")
    add(f"q.{iname}.{qn}.pairs", f"MATCH {base} RETURN a.id AS a, b.id AS b ORDER BY a, b", ordered=True)
    add(f"q.{iname}.{qn}.lists", f"MATCH {base} RETURN a.id AS a, [n IN x | n.id] AS xs, [n IN y | n.id] AS ys ORDER BY xs, ys", ordered=True) if iname in ("r","rw","rid","kk","un") else None
    add(f"q.{iname}.{qn}.free", f"MATCH ({ipat}){qn} RETURN count(*) AS c") if qn in ("{1,2}", "{2}", "{0,1}") else None
    add(f"q.{iname}.{qn}.dist", f"MATCH {base} RETURN count(DISTINCT b) AS c")
# relationship uniqueness across group and outside
for qn in ["{1,2}", "{1,3}", "{2}"]:
    add(f"u.prefix.{qn}", f"MATCH (a)-[r0:R]->(m) ((x)-[r:R]->(y)){qn} (b) WHERE a.id = 0 RETURN count(*) AS c")
    add(f"u.prefix.{qn}.l", f"MATCH (a)-[r0:R]->(m) ((x)-[r:R]->(y)){qn} (b) WHERE a.id = 0 RETURN r0.w AS w0, [e IN r | e.w] AS ws, b.id AS b ORDER BY w0, ws, b", ordered=True)
    add(f"u.suffix.{qn}", f"MATCH (a) ((x)-[r:R]->(y)){qn} (m)-[r1:R]->(b) WHERE a.id = 0 RETURN count(*) AS c")
    add(f"u.suffix.{qn}.l", f"MATCH (a) ((x)-[r:R]->(y)){qn} (m)-[r1:R]->(b) WHERE a.id = 0 RETURN [e IN r | e.w] AS ws, r1.w AS w1, b.id AS b ORDER BY ws, w1, b", ordered=True)
    add(f"u.two.{qn}", f"MATCH (a) ((x)-[r:R]->(y)){qn} (m) ((p)-[q:R]->(s)){qn} (b) WHERE a.id = 0 RETURN count(*) AS c")
    add(f"u.two.{qn}.l", f"MATCH (a) ((x)-[r:R]->(y)){qn} (m) ((p)-[q:R]->(s)){qn} (b) WHERE a.id = 0 RETURN [e IN r | e.w] AS rw, [e IN q | e.w] AS qw, b.id AS b ORDER BY rw, qw, b", ordered=True)
    add(f"u.comma.{qn}", f"MATCH (a)-[r0:R]->(m), (m) ((x)-[r:R]->(y)){qn} (b) WHERE a.id = 0 RETURN count(*) AS c")
    add(f"u.sameout.{qn}", f"MATCH (a)-[r0:R]->(b), (a) ((x)-[r:R]->(y)){qn} (b) WHERE a.id = 0 RETURN count(*) AS c")
    add(f"u.undirected.{qn}", f"MATCH (a) ((x)-[r:R]-(y)){qn} (b) WHERE a.id = 3 RETURN count(*) AS c")
    add(f"u.undirected.l.{qn}", f"MATCH (a) ((x)-[r:R]-(y)){qn} (b) WHERE a.id = 3 RETURN [e IN r | e.w] AS ws, b.id AS b ORDER BY ws, b", ordered=True)
# group variable use outside: functions / predicates / aggregates
for qn in ["{1,2}", "{2}"]:
    add(f"g.size.{qn}", f"MATCH (a:N {{id:0}}) ((x:N)-[:R]->(y:N)){qn} (b) RETURN size(x) AS n, count(*) AS c ORDER BY n, c", ordered=True)
    add(f"g.sum.{qn}", f"MATCH (a:N {{id:0}}) ((x:N)-[e:R]->(y:N)){qn} (b) RETURN reduce(s = 0, w IN [z IN e | z.w] | s + w) AS s, count(*) AS c ORDER BY s, c", ordered=True)
    add(f"g.where.{qn}", f"MATCH (a:N {{id:0}}) ((x:N)-[e:R]->(y:N)){qn} (b) WHERE size(x) = 2 AND all(n IN x WHERE n.k >= 0) RETURN count(*) AS c")
    add(f"g.innerfn.{qn}", f"MATCH (a:N {{id:0}}) ((x:N)-[e:R]->(y:N) WHERE abs(e.w) > 1 AND toInteger(x.id) <> 99){qn} (b) RETURN count(*) AS c")
    add(f"g.innerlabels.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[e]->(y:N) WHERE 'N' IN labels(x) AND type(e) = 'R'){qn} (b) RETURN count(*) AS c")
    add(f"g.innerprop.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[e:R {{w: 3}}]->(y)){qn} (b) RETURN count(*) AS c")
    add(f"g.exists.{qn}", f"MATCH (s:N) WHERE EXISTS {{ (s) ((x)-[:R]->(y)){qn} (:N {{id: 0}}) }} RETURN s.id AS i ORDER BY i", ordered=True)
    add(f"g.count.{qn}", f"MATCH (s:N) RETURN s.id AS i, COUNT {{ (s) ((x)-[:R]->(y)){qn} (t) }} AS c ORDER BY i", ordered=True)
    add(f"g.optional.{qn}", f"MATCH (s:N) OPTIONAL MATCH (s) ((x)-[:R]->(y)){qn} (t) RETURN s.id AS i, count(t) AS c ORDER BY i", ordered=True)
    add(f"g.path.{qn}", f"MATCH p = (a:N {{id:0}}) ((x)-[:R]->(y)){qn} (b) RETURN length(p) AS l, count(*) AS c ORDER BY l, c", ordered=True)
    add(f"g.pathnodes.{qn}", f"MATCH p = (a:N {{id:0}}) ((x)-[:R]->(y)){qn} (b) RETURN [n IN nodes(p) | n.id] AS ids ORDER BY ids", ordered=True)
    add(f"g.with.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y)){qn} (b) WITH b, count(*) AS c WHERE c > 1 RETURN b.id AS b, c ORDER BY b", ordered=True)
    add(f"g.inneragg.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y) WHERE count(x) > 0){qn} (b) RETURN count(*) AS c")
    add(f"g.innerparam.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y) WHERE x.nosuch IS NULL){qn} (b) RETURN count(*) AS c")
    add(f"g.innerrandom.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y) WHERE rand() < 2){qn} (b) RETURN count(*) AS c")
    add(f"g.badfn.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y) WHERE nosuchfn(x) = 1){qn} (b) RETURN count(*) AS c")
    add(f"g.badarg.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y) WHERE abs('x') > 0){qn} (b) RETURN count(*) AS c")
    add(f"g.badarg2.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y) WHERE size(1) > 0){qn} (b) RETURN count(*) AS c")
    add(f"g.undef.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[:R]->(y) WHERE zz.id > 0){qn} (b) RETURN count(*) AS c")
    add(f"g.reuse.{qn}", f"MATCH (a:N {{id:0}}) ((x)-[r:R]->(y)-[r:R]->(z)){qn} (b) RETURN count(*) AS c")
    add(f"g.reuse2.{qn}", f"MATCH (a)-[r:R]->(b) ((x)-[r:R]->(y)){qn} (c) RETURN count(*) AS c")
    add(f"g.create.{qn}", f"CREATE ((x)-[:R]->(y)){qn}")
    add(f"g.merge.{qn}", f"MERGE (a:N {{id:0}}) ((x)-[:R]->(y)){qn}")
    add(f"g.shortest.{qn}", f"MATCH p = SHORTEST 1 (a:N {{id:0}}) ((x)-[:R]->(y)){qn} (b:N {{id:3}}) RETURN length(p) AS l")
json.dump  # noqa
Q = [d for d in Q if d and not d["id"].startswith(("g.create", "g.merge"))] + [d for d in Q if d and d["id"].startswith(("g.create", "g.merge"))]
with open(sys.argv[1], "w") as o:
    for d in Q:
        if d: o.write(json.dumps(d) + "\n")
print(len(Q), "queries")
