"""Filtered vector search and Cypher dynamic-label probes through the Python bindings (ArcadeDB release).
Run: uv run --with arcadedb-embedded==26.10.2.post1 python -I probe.py <workdir>"""
import random, shutil, sys, os
import arcadedb_embedded as adb

work = sys.argv[1]
shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
random.seed(7)

def rows(rs):
    return [r.to_dict() for r in rs] if rs is not None else []

def probe(db, label, lang, stmt, params=None, kind="query"):
    try:
        fn = db.query if kind == "query" else db.command
        out = rows(fn(lang, stmt, params) if params is not None else fn(lang, stmt))
        return out, None
    except Exception as e:
        return None, str(e).replace("\n", " ")[:230]

def tenant_of(row):
    for k in ("record", "node", "n"):
        v = row.get(k)
        if isinstance(v, dict) and "tenant" in v: return v["tenant"]
    return row.get("tenant")

# ---------------- vector part
db = adb.create_database(os.path.join(work, "vec"))
db.command("sql", "CREATE DOCUMENT TYPE Doc")
db.command("sql", "CREATE PROPERTY Doc.tenant STRING")
db.command("sql", "CREATE PROPERTY Doc.vector ARRAY_OF_FLOATS")
db.command("sql", 'CREATE INDEX ON Doc (vector) LSM_VECTOR METADATA {"dimensions": 4, "similarity": "COSINE"}')
Q = [1.0, 0.0, 0.0, 0.0]
with db.transaction():
    for i in range(900):   # tenant b: all within a small angle of the query
        v = [1.0] + [random.uniform(-0.2, 0.2) for _ in range(3)]
        db.command("sql", "INSERT INTO Doc SET tenant = 'b', vector = ?", [v])
    for i in range(100):   # tenant a: all at 90 degrees or more from the query
        v = [random.uniform(-1, 0.0)] + [random.uniform(-1, 1) for _ in range(3)]
        db.command("sql", "INSERT INTO Doc SET tenant = 'a', vector = ?", [v])
P = {"q": Q}
print(f"engine: {adb.__version__ if hasattr(adb, '__version__') else '?'}")
print("tenant a has 100 records, tenant b 900; every b record is nearer to the query than every a record")
cases = [
 ("V0 unfiltered k=10", "sql", "SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10))", "all tenants"),
 ("V1 SQL vector.neighbors, WHERE after expand (post-filter), tenant a", "sql",
  "SELECT FROM (SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10))) WHERE record.tenant = 'a'", None),
 ("V2 SQL vector.neighbors, filter option (RID subquery), tenant a", "sql",
  "SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10, {filter: (SELECT @rid FROM Doc WHERE tenant = 'a')}))", None),
 ("V3 SQL vector.neighbors, where option (map), tenant a", "sql",
  "SELECT expand(`vector.neighbors`('Doc[vector]', :q, 10, {where: {tenant: 'a'}}))", None),
 ("V4 legacy vectorNeighbors, WHERE after expand, tenant a", "sql",
  "SELECT FROM (SELECT expand(vectorNeighbors('Doc[vector]', :q, 10))) WHERE record.tenant = 'a'", None),
 ("C1 Cypher db.index.vector.queryNodes ... YIELD ... WHERE tenant a", "opencypher",
  "CALL db.index.vector.queryNodes('Doc[vector]', 10, $q) YIELD node, score WHERE node.tenant = 'a' RETURN node.tenant AS tenant, score", None),
 ("C2 Cypher queryNodes with a fourth (filter) argument", "opencypher",
  "CALL db.index.vector.queryNodes('Doc[vector]', 10, $q, {tenant: 'a'}) YIELD node, score RETURN node.tenant AS tenant, score", None),
 ("C3 Cypher: vector.neighbors as a function with a filter option", "opencypher",
  "UNWIND `vector.neighbors`('Doc[vector]', $q, 10, {where: {tenant: 'a'}}) AS r RETURN r", None),
 ("C3b Cypher: CALL vector.neighbors(...) with a filter option", "opencypher",
  "CALL `vector.neighbors`('Doc[vector]', $q, 10, {where: {tenant: 'a'}}) YIELD record RETURN record", None),
 ("C4 Cypher queryNodes k=1000 then WHERE tenant a LIMIT 10 (over-fetch)", "opencypher",
  "CALL db.index.vector.queryNodes('Doc[vector]', 1000, $q) YIELD node, score WHERE node.tenant = 'a' RETURN node.tenant AS tenant, score LIMIT 10", None),
]
for name, lang, stmt, _ in cases:
    out, err = probe(db, name, lang, stmt, P, kind="command" if lang == "opencypher" else "query")
    if err: print(f"{name}\n    ERROR: {err}")
    else:
        t = {}
        for r in out:
            k = tenant_of(r); t[k] = t.get(k, 0) + 1
        print(f"{name}\n    rows={len(out)} by tenant={t}")
db.close()

# ---------------- dynamic labels
forms = [
 ("L1 SET n:$(node.labels) (string property of a row map)", "UNWIND $nodes AS node MERGE (n:Entity {uuid: node.uuid}) SET n:$(node.labels) RETURN labels(n) AS l", {"nodes": [{"uuid": "a", "labels": "Finding"}]}),
 ("L2 SET n:$($label) (parameter)", "MERGE (n:Entity {uuid: 'b'}) SET n:$($label) RETURN labels(n) AS l", {"label": "Finding"}),
 ("L3 SET n:$(list) (list of labels)", "MERGE (n:Entity {uuid: 'c'}) SET n:$($labels) RETURN labels(n) AS l", {"labels": ["Finding", "Person"]}),
 ("L4 CREATE (n:$($label))", "CREATE (n:$($label) {uuid: 'd'}) RETURN labels(n) AS l", {"label": "Finding"}),
 ("L5 MERGE (n:$($label) {uuid})", "MERGE (n:$($label) {uuid: 'e'}) RETURN labels(n) AS l", {"label": "Finding"}),
 ("L5b read back: MATCH (n) WHERE n.uuid IN ['d','e'] RETURN n.uuid, labels(n)", "MATCH (n) WHERE n.uuid IN ['d','e'] RETURN n.uuid AS uuid, labels(n) AS l ORDER BY uuid", {}),
 ("L5c static control: CREATE (n:Finding {uuid:'g'}) / MERGE (n:Finding {uuid:'h'})", "CREATE (n:Finding {uuid: 'g'}) WITH n MERGE (m:Finding {uuid: 'h'}) RETURN labels(n) AS l, labels(m) AS m", {}),
 ("L6 MATCH (n:$($label))", "MATCH (n:$($label)) RETURN count(n) AS c", {"label": "Finding"}),
 ("L7 REMOVE n:$($label)", "MATCH (n:Entity {uuid: 'a'}) REMOVE n:$($label) RETURN labels(n) AS l", {"label": "Finding"}),
 ("L8 SET n:$label (bare parameter, no parentheses)", "MERGE (n:Entity {uuid: 'f'}) SET n:$label RETURN labels(n) AS l", {"label": "Finding"}),
 ("L9 WHERE n:$($label) (label predicate)", "MATCH (n:Entity) WHERE n:$($label) RETURN count(n) AS c", {"label": "Finding"}),
 ("L10 MATCH (n:Entity) WHERE any(l IN labels(n) WHERE l = $label)", "MATCH (n:Entity) WHERE $label IN labels(n) RETURN count(n) AS c", {"label": "Finding"}),
]
db = adb.create_database(os.path.join(work, "lab"))
for name, stmt, p in forms:
    out, err = probe(db, name, "opencypher", stmt, p, kind="command")
    print(f"{name}\n    " + (f"ERROR: {err}" if err else f"{out}"))
types = sorted(r["name"] for r in rows(db.query("sql", "SELECT name FROM schema:types")))
print("schema types:", types)
db.close()
