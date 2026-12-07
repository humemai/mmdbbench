"""Six agent-memory tasks on LadybugDB (PyPI `ladybug`, embedded Cypher graph database).
Run: uv run --no-project --python 3.12 --with ladybug --with numpy python ladybug_tasks.py
T4 is an exact scan with array_cosine_similarity: the vector index needs `INSTALL vector`,
which downloads the extension (fails offline, checked with a dead proxy)."""

import os
import sys

import ladybug as lb
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memory_common as C

SCHEMA = [
    "CREATE NODE TABLE Entity(name STRING PRIMARY KEY, kind STRING)",
    "CREATE NODE TABLE Memory(key STRING PRIMARY KEY, text STRING, ts INT64, importance DOUBLE, embedding FLOAT[8])",
    "CREATE REL TABLE ABOUT(FROM Memory TO Entity)",
    "CREATE REL TABLE MENTIONS(FROM Memory TO Entity)",
]


def t1_insert_with_links(con, m):
    p = dict(ow=m["owner"][0], ok=m["owner"][1], key=m["key"], text=m["text"], ts=m["ts"],
             imp=m["importance"], emb=m["emb"], ms=[{"name": n, "kind": k} for n, k in m["mentions"]])
    con.execute("MERGE (o:Entity {name: $ow}) ON CREATE SET o.kind = $ok "
                "CREATE (m:Memory {key: $key, text: $text, ts: $ts, importance: $imp, embedding: $emb}) "
                "CREATE (m)-[:ABOUT]->(o)", p)
    if m["mentions"]:
        con.execute("MATCH (m:Memory {key: $key}) UNWIND $ms AS x "
                    "MERGE (e:Entity {name: x.name}) ON CREATE SET e.kind = x.kind "
                    "MERGE (m)-[:MENTIONS]->(e)", p)


def t2_upsert(con, m):
    con.execute("MATCH (o:Entity {name: $ow}) "
                "MERGE (m:Memory {key: $key}) "
                "ON CREATE SET m.text = $text, m.ts = $ts, m.importance = $imp, m.embedding = $emb "
                "ON MATCH SET m.text = $text, m.ts = $ts "
                "MERGE (m)-[:ABOUT]->(o)",
                dict(ow=m["owner"][0], key=m["key"], text=m["text"], ts=m["ts"], imp=m["importance"], emb=m["emb"]))


def t3_latest(con, name):
    res = con.execute("MATCH (m:Memory)-[:ABOUT]->(:Entity {name: $n}) "
                      "RETURN m.text AS text, m.ts AS ts ORDER BY ts DESC LIMIT 5", {"n": name})
    return list(res.rows_as_dict())


def t4_nearest(con, q):
    res = con.execute("MATCH (m:Memory) WHERE m.importance >= 0.5 "
                      "RETURN m.key AS key, array_cosine_similarity(m.embedding, $q) AS s "
                      "ORDER BY s DESC LIMIT 3", {"q": q})
    return [r["key"] for r in res.rows_as_dict()]


def t5_delete_entity(con, name):
    con.execute("MATCH (e:Entity {name: $n}) OPTIONAL MATCH (m:Memory)-[:ABOUT]->(e) DETACH DELETE m, e",
                {"n": name})


def t6_dedupe(con):
    con.execute("MATCH (a:Memory), (b:Memory) "
                "WHERE a.text = b.text AND (a.ts < b.ts OR (a.ts = b.ts AND a.key < b.key)) "
                "WITH DISTINCT b DETACH DELETE b")


def dump(db):
    raw = db._o
    ents = {r["name"]: r["kind"] for r in raw.execute("MATCH (e:Entity) RETURN e.name AS name, e.kind AS kind").rows_as_dict()}
    mems = {}
    for r in raw.execute("MATCH (m:Memory) OPTIONAL MATCH (m)-[:ABOUT]->(o:Entity) "
                         "RETURN m.key AS key, m.text AS text, m.ts AS ts, m.importance AS imp, "
                         "m.embedding AS emb, o.name AS owner").rows_as_dict():
        mems[r["key"]] = dict(text=r["text"], ts=r["ts"], importance=r["imp"], emb=r["emb"], owner=r["owner"], mentions=[])
    for r in raw.execute("MATCH (m:Memory)-[:MENTIONS]->(e:Entity) RETURN m.key AS k, e.name AS n").rows_as_dict():
        mems[r["k"]]["mentions"].append(r["n"])
    return ents, mems


if __name__ == "__main__":
    d = C.fresh_dir("ladybug")
    database = lb.Database(os.path.join(d, "mem.lbdb"))
    raw = lb.Connection(database)
    import importlib.metadata as md
    print("ladybug", md.version("ladybug"))
    for stmt in SCHEMA:
        raw.execute(stmt)
    db = C.Counted(raw, calls={"execute"}, tx=set())
    C.run_all("ladybug", db, t1_insert_with_links, t2_upsert, t3_latest, t4_nearest,
              t5_delete_entity, t6_dedupe, dump)
