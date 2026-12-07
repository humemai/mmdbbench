"""Rich result shapes (graph, Cypher, SQL functions, aggregates): new transport vs the per-row path, same query."""
import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
from arcadedb_embedded import results

db, path = fresh_db("p10")
db.command("sql", "CREATE VERTEX TYPE Person"); db.command("sql", "CREATE EDGE TYPE Knows")
db.command("sql", "CREATE DOCUMENT TYPE Doc")
with db.transaction():
    vs = [db.new_vertex("Person").set("name", f"p{i}").set("age", i).set("tags", ["a", "b"]).set("m", {"k": i}).save() for i in range(6)]
    for a, b in [(0, 1), (1, 2), (2, 3), (3, 4), (0, 4), (4, 5), (2, 0)]:
        db.command("sql", f"CREATE EDGE Knows FROM {vs[a].get_identity()} TO {vs[b].get_identity()} SET w = {a + b}.5, since = date('2020-01-0{a + 1}')")
    db.command("sql", "INSERT INTO Doc SET a = [1,2,3], e = {'x': {'y': [1, {'z': 2}]}}, s = 'q', dec = 1.5, ds = set(1,2)")

QUERIES = [
 ("sql", "SELECT FROM Person"), ("sql", "SELECT FROM Knows"),
 ("sql", "SELECT out('Knows') AS o, in('Knows') AS i, outE('Knows') AS oe, both() AS b FROM Person"),
 ("sql", "SELECT name, out('Knows').name AS friends, out('Knows').size() AS n FROM Person"),
 ("sql", "SELECT expand(out('Knows')) FROM Person WHERE name = 'p0'"),
 ("sql", "SELECT $path AS pa, $depth AS d FROM (TRAVERSE out('Knows') FROM (SELECT FROM Person WHERE name = 'p0') MAXDEPTH 3)"),
 ("sql", "SELECT shortestPath((SELECT FROM Person WHERE name='p0'), (SELECT FROM Person WHERE name='p5')) AS sp"),
 ("sql", "SELECT dijkstra((SELECT FROM Person WHERE name='p0'), (SELECT FROM Person WHERE name='p5'), 'w') AS sp"),
 ("sql", "MATCH {type: Person, as: a}-Knows->{as: b} RETURN a, b, $matches"),
 ("sql", "MATCH {type: Person, as: a}-Knows->{as: b} RETURN a.name AS an, b.name AS bn, $paths"),
 ("sql", "SELECT name, (SELECT FROM Person WHERE age > $parent.$current.age ORDER BY age LIMIT 2) AS sub FROM Person"),
 ("sql", "SELECT name, $x AS x FROM Person LET $x = (SELECT count(*) AS c FROM Knows)"),
 ("sql", "SELECT list(name) AS l, set(age) AS s, map(name, age) AS m, avg(age) AS av, sum(age) AS su, count(*) AS c, min(name) AS mn FROM Person"),
 ("sql", "SELECT age % 2 AS g, list(@this) AS recs, list(@rid) AS rids FROM Person GROUP BY age % 2"),
 ("sql", "SELECT @rid, @type, @class, @this FROM Person"),
 ("sql", "SELECT a, e, s, dec, ds, a.size() AS n, e.x.y AS ey FROM Doc"),
 ("sql", "SELECT sysdate() AS t, date() AS d, uuid() AS u, eval('1 + 1') AS two, 10 / 4 AS q, 10.0 / 4 AS r, 2 * 3.5 AS m, 'x' + 'y' AS cat"),
 ("sql", "SELECT FROM schema:types"), ("sql", "SELECT FROM schema:indexes"), ("sql", "SELECT FROM schema:database"),
 ("opencypher", "MATCH (n:Person) RETURN n"), ("opencypher", "MATCH (n:Person) RETURN n.name AS name, n.age AS age, n.tags AS tags, n.m AS m"),
 ("opencypher", "MATCH (a:Person)-[r:Knows]->(b:Person) RETURN a, r, b"),
 ("opencypher", "MATCH p = (a:Person)-[:Knows*1..2]->(b:Person) RETURN p, length(p) AS len, nodes(p) AS ns, relationships(p) AS rs"),
 ("opencypher", "MATCH (n:Person) RETURN collect(n.name) AS names, count(n) AS c, avg(n.age) AS a, collect(n) AS ns"),
 ("opencypher", "MATCH (n:Person) RETURN {name: n.name, nested: {a: [1, 2, {b: 3}]}} AS mp"),
 ("opencypher", "RETURN 1 AS i, 1.5 AS f, 'x' AS s, true AS b, null AS n, [1, 2.5, 'a', null] AS l, {a: 1} AS m, date('2020-01-01') AS d, datetime('2020-01-01T10:00:00') AS dt"),
 ("opencypher", "UNWIND range(1, 2500) AS i RETURN i, i * 2 AS j"),
]
bad = 0; n = 0
def rows(q_lang, q, old):
    results._BRIDGE_CLASSES["TypedRows"] = None if old else results._BRIDGE_CLASSES.get("TypedRows")
    if not old: results._BRIDGE_CLASSES.pop("TypedRows", None)
    try:
        return rs_all(q_lang, q)
    finally:
        results._BRIDGE_CLASSES.pop("TypedRows", None)
def rs_all(lang, q):
    try:
        return ("ok", [exact(r) for r in db.query(lang, q).to_list()])
    except Exception as e:
        return ("err", type(e).__name__ + ":" + str(e)[:100])
for lang, q in QUERIES:
    a = rows(lang, q, True)
    b = rows(lang, q, False)
    c = ("ok", [exact(r) for r in db.query(lang, q).iter_dicts()]) if b[0] == "ok" else b
    d = ("ok", [exact(r.to_dict()) for r in db.query(lang, q)]) if b[0] == "ok" else b
    n += 1
    status = "same" if (a == b == c == d) else "DIFF"
    if status == "DIFF":
        bad += 1
        print("DIFF", lang, q[:90]); print("   old :", str(a)[:240]); print("   new :", str(b)[:240]); print("   iter:", str(c)[:240]); print("   rowwise:", str(d)[:240])
    elif a[0] == "err":
        print("both error:", lang, q[:70], a[1][:90])
print("queries", n, "diff", bad)
db.close()
