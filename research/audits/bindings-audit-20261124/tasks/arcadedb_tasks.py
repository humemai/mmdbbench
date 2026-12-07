"""Six agent-memory tasks on the ArcadeDB Python bindings (JVM or native wheel).
Run (JVM):    PYTHONPATH=<x-jvm> uv run --no-project --python 3.12 --with jpype1 --with numpy --with pyarrow python arcadedb_tasks.py strict|auto
Run (native): PYTHONPATH=<x-native> uv run --no-project --python 3.12 --with numpy --with pyarrow python arcadedb_tasks.py strict|auto
`strict` = as shipped (writes inside `with db.transaction():`). `auto` = the same task
functions with the transaction line removed by a source transform, after
db.set_auto_transaction(True)."""

import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arcadedb
import memory_common as C

SCHEMA = [
    "CREATE VERTEX TYPE Entity",
    "CREATE PROPERTY Entity.name STRING",
    "CREATE PROPERTY Entity.kind STRING",
    "CREATE INDEX ON Entity (name) UNIQUE",
    "CREATE VERTEX TYPE Memory",
    "CREATE PROPERTY Memory.key STRING",
    "CREATE PROPERTY Memory.text STRING",
    "CREATE PROPERTY Memory.ts LONG",
    "CREATE PROPERTY Memory.importance DOUBLE",
    "CREATE PROPERTY Memory.embedding ARRAY_OF_FLOATS",
    "CREATE INDEX ON Memory (key) UNIQUE",
    'CREATE INDEX ON Memory (embedding) LSM_VECTOR METADATA {"dimensions": 8, "similarity": "COSINE"}',
    "CREATE EDGE TYPE ABOUT",
    "CREATE EDGE TYPE MENTIONS",
]


def t1_insert_with_links(db, m):
    with db.transaction():
        for name, kind in [m["owner"], *m["mentions"]]:
            db.command("sql", "UPDATE Entity SET name = ?, kind = ? UPSERT WHERE name = ?", name, kind, name)
        db.command("sql", "CREATE VERTEX Memory SET key = ?, text = ?, ts = ?, importance = ?, embedding = ?",
                   m["key"], m["text"], m["ts"], m["importance"], m["emb"])
        db.command("sql", "CREATE EDGE ABOUT FROM (SELECT FROM Memory WHERE key = ?) "
                          "TO (SELECT FROM Entity WHERE name = ?)", m["key"], m["owner"][0])
        db.command("sql", "CREATE EDGE MENTIONS FROM (SELECT FROM Memory WHERE key = :key) "
                          "TO (SELECT FROM Entity WHERE name IN :names)",
                   {"key": m["key"], "names": [n for n, _ in m["mentions"]]})


def t2_upsert(db, m):
    with db.transaction():
        db.command("sql", "UPDATE Memory SET text = ?, ts = ?, importance = ifnull(importance, ?), "
                          "embedding = ifnull(embedding, ?) UPSERT WHERE key = ?",
                   m["text"], m["ts"], m["importance"], m["emb"], m["key"])
        db.command("sql", "CREATE EDGE ABOUT FROM (SELECT FROM Memory WHERE key = ?) "
                          "TO (SELECT FROM Entity WHERE name = ?) IF NOT EXISTS", m["key"], m["owner"][0])


def t3_latest(db, name):
    return db.query("opencypher", "MATCH (m:Memory)-[:ABOUT]->(:Entity {name: $n}) "
                                  "RETURN m.text AS text, m.ts AS ts ORDER BY ts DESC LIMIT 5", {"n": name}).to_list()


def t4_nearest(db, q):
    rows = db.query("sql", "SELECT key, distance FROM (SELECT expand(vectorNeighbors("
                           "'Memory[embedding]', ?, 3, {where: 'importance >= 0.5'}))) ORDER BY distance", q)
    return [r["key"] for r in rows.to_list()]


def t5_delete_entity(db, name):
    with db.transaction():
        db.command("sql", "DELETE FROM Memory WHERE @rid IN (SELECT expand(in('ABOUT')) FROM Entity WHERE name = ?)", name)
        db.command("sql", "DELETE FROM Entity WHERE name = ?", name)


def t6_dedupe(db):
    seen, doomed = set(), []
    for r in db.query("sql", "SELECT key, text FROM Memory ORDER BY ts, key").to_list():
        if r["text"] in seen:
            doomed.append(r["key"])
        seen.add(r["text"])
    with db.transaction():
        db.command("sql", "DELETE FROM Memory WHERE key IN :keys", {"keys": doomed})


def derive_auto(fn):
    """The same function with its `with db.transaction():` line removed and the block dedented."""
    import inspect
    lines = inspect.getsource(fn).splitlines()
    out, k = [], None
    for ln in lines:
        if ln.strip() == "with db.transaction():":
            k = len(ln) - len(ln.lstrip())
            continue
        if k is not None and ln.strip() and len(ln) - len(ln.lstrip()) > k:
            ln = ln[4:]
        out.append(ln)
    src = "\n".join(out) + "\n"
    ns = dict(globals())
    exec(compile(src, f"<auto {fn.__name__}>", "exec"), ns)
    f = ns[fn.__name__]
    f._src = src
    return f


def dump(db):
    raw = db._o
    ents = {r["name"]: r["kind"] for r in raw.query("sql", "SELECT name, kind FROM Entity").to_list()}
    mems = {}
    for r in raw.query("sql", "SELECT key, text, ts, importance, embedding, out('ABOUT').name AS owner, "
                              "out('MENTIONS').name AS mentions FROM Memory").to_list():
        owner = r["owner"]
        assert isinstance(owner, list) and len(owner) == 1, ("memory without exactly one owner", r["key"], owner)
        mems[r["key"]] = dict(text=r["text"], ts=r["ts"], importance=r["importance"], emb=r["embedding"],
                              owner=owner[0], mentions=list(r["mentions"] or []))
    n_about = raw.query("sql", "SELECT count(*) AS n FROM ABOUT").first().get("n")
    n_ment = raw.query("sql", "SELECT count(*) AS n FROM MENTIONS").first().get("n")
    assert n_about == len(mems), ("dangling ABOUT edges", n_about, len(mems))
    assert n_ment == sum(len(v["mentions"]) for v in mems.values()), ("dangling MENTIONS edges", n_ment)
    return ents, mems


if __name__ == "__main__":
    variant = sys.argv[1]
    assert variant in ("strict", "auto")
    d = C.fresh_dir(f"arcadedb-{arcadedb.__backend__}-{variant}")
    raw = arcadedb.create_database(os.path.join(d, "db"))
    print("arcadedb", arcadedb.__backend__, arcadedb.__version__, variant, flush=True)
    try:
        for stmt in SCHEMA:
            raw.command("sql", stmt)
        fns = [t1_insert_with_links, t2_upsert, t3_latest, t4_nearest, t5_delete_entity, t6_dedupe]
        if variant == "auto":
            raw.set_auto_transaction(True)
            fns = [derive_auto(f) if "db.transaction()" in __import__("inspect").getsource(f) else f for f in fns]
        db = C.Counted(raw, calls={"command", "query"}, tx={"transaction", "begin", "commit", "rollback"})
        C.run_all("arcadedb-" + arcadedb.__backend__, db, *fns, dump, tag="-" + variant)
    finally:
        raw.close()
