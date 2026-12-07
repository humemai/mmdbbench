"""Six agent-memory tasks on duckdb (in-process, file database).
Run: uv run --no-project --python 3.12 --with duckdb --with numpy python duckdb_tasks.py
T4 uses the core array_cosine_distance on FLOAT[8] (exact scan, no vss extension)."""

import os
import sys

import duckdb
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memory_common as C

SCHEMA = [
    "CREATE TABLE entities (name VARCHAR PRIMARY KEY, kind VARCHAR)",
    "CREATE TABLE memories (key VARCHAR PRIMARY KEY, text VARCHAR, ts BIGINT, importance DOUBLE,"
    " embedding FLOAT[8], entity VARCHAR REFERENCES entities(name))",
    "CREATE TABLE mentions (memory VARCHAR REFERENCES memories(key),"
    " entity VARCHAR REFERENCES entities(name), PRIMARY KEY (memory, entity))",
]


def t1_insert_with_links(con, m):
    con.executemany("INSERT INTO entities VALUES (?, ?) ON CONFLICT DO NOTHING", [m["owner"], *m["mentions"]])
    con.execute("INSERT INTO memories VALUES (?, ?, ?, ?, ?, ?)",
                [m["key"], m["text"], m["ts"], m["importance"], m["emb"].tolist(), m["owner"][0]])
    if m["mentions"]:
        con.executemany("INSERT INTO mentions VALUES (?, ?)", [(m["key"], n) for n, _ in m["mentions"]])


def t2_upsert(con, m):
    con.execute("INSERT INTO memories VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT (key) DO UPDATE SET text = EXCLUDED.text, ts = EXCLUDED.ts",
                [m["key"], m["text"], m["ts"], m["importance"], m["emb"].tolist(), m["owner"][0]])


def t3_latest(con, name):
    cur = con.execute("SELECT text, ts FROM memories WHERE entity = ? ORDER BY ts DESC LIMIT 5", [name])
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def t4_nearest(con, q):
    cur = con.execute("SELECT key FROM memories WHERE importance >= 0.5 "
                      "ORDER BY array_cosine_distance(embedding, ?::FLOAT[8]) LIMIT 3", [q.tolist()])
    return [r[0] for r in cur.fetchall()]


def t5_delete_entity(con, name):
    con.execute("DELETE FROM mentions WHERE entity = ? OR memory IN (SELECT key FROM memories WHERE entity = ?)", [name, name])
    con.execute("DELETE FROM memories WHERE entity = ?", [name])
    con.execute("DELETE FROM entities WHERE name = ?", [name])


def t6_dedupe(con):
    doomed = ("SELECT key FROM (SELECT key, row_number() OVER (PARTITION BY text ORDER BY ts, key) AS rn "
              "FROM memories) WHERE rn > 1")
    con.execute(f"DELETE FROM mentions WHERE memory IN ({doomed})")
    con.execute(f"DELETE FROM memories WHERE key IN ({doomed})")


def dump(db):
    raw = db._o
    ents = {n: k for n, k in raw.execute("SELECT name, kind FROM entities").fetchall()}
    mems = {key: dict(text=t, ts=ts, importance=i, emb=np.asarray(e, dtype=np.float32), owner=o, mentions=[])
            for key, t, ts, i, e, o in raw.execute("SELECT * FROM memories").fetchall()}
    for mem, ent in raw.execute("SELECT memory, entity FROM mentions").fetchall():
        mems[mem]["mentions"].append(ent)
    return ents, mems


if __name__ == "__main__":
    d = C.fresh_dir("duckdb")
    raw = duckdb.connect(os.path.join(d, "mem.duckdb"))
    print("duckdb", duckdb.__version__)
    for stmt in SCHEMA:
        raw.execute(stmt)
    db = C.Counted(raw, calls={"execute", "executemany", "sql"}, tx={"begin", "commit", "rollback"})
    C.run_all("duckdb", db, t1_insert_with_links, t2_upsert, t3_latest, t4_nearest,
              t5_delete_entity, t6_dedupe, dump)
