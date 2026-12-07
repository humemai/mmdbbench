"""Six agent-memory tasks on sqlite3 (stdlib) + numpy.
Run: uv run --no-project --python 3.12 --with numpy python sqlite3_tasks.py
T4 is numpy brute force: sqlite3 has no vector search."""

import os
import sqlite3
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memory_common as C

SCHEMA = """
CREATE TABLE entities (name TEXT PRIMARY KEY, kind TEXT);
CREATE TABLE memories (
    key TEXT PRIMARY KEY, text TEXT, ts INTEGER, importance REAL, embedding BLOB,
    entity TEXT REFERENCES entities(name) ON DELETE CASCADE);
CREATE TABLE mentions (
    memory TEXT REFERENCES memories(key) ON DELETE CASCADE,
    entity TEXT REFERENCES entities(name) ON DELETE CASCADE,
    PRIMARY KEY (memory, entity));
"""


def t1_insert_with_links(con, m):
    for name, kind in [m["owner"], *m["mentions"]]:
        con.execute("INSERT INTO entities VALUES (?, ?) ON CONFLICT(name) DO NOTHING", (name, kind))
    con.execute("INSERT INTO memories VALUES (?, ?, ?, ?, ?, ?)",
                (m["key"], m["text"], m["ts"], m["importance"], m["emb"].tobytes(), m["owner"][0]))
    con.executemany("INSERT INTO mentions VALUES (?, ?)", [(m["key"], n) for n, _ in m["mentions"]])
    con.commit()


def t2_upsert(con, m):
    con.execute("INSERT INTO memories VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET text = excluded.text, ts = excluded.ts",
                (m["key"], m["text"], m["ts"], m["importance"], m["emb"].tobytes(), m["owner"][0]))
    con.commit()


def t3_latest(con, name):
    cur = con.execute("SELECT text, ts FROM memories WHERE entity = ? ORDER BY ts DESC LIMIT 5", (name,))
    return [dict(r) for r in cur.fetchall()]


def t4_nearest(con, q):
    rows = con.execute("SELECT key, embedding FROM memories WHERE importance >= 0.5").fetchall()
    E = np.stack([np.frombuffer(r["embedding"], dtype=np.float32) for r in rows])
    sims = E @ q / (np.linalg.norm(E, axis=1) * np.linalg.norm(q))
    return [rows[i]["key"] for i in np.argsort(-sims)[:3]]


def t5_delete_entity(con, name):
    con.execute("DELETE FROM entities WHERE name = ?", (name,))
    con.commit()


def t6_dedupe(con):
    con.execute("DELETE FROM memories WHERE key IN (SELECT key FROM (SELECT key, "
                "row_number() OVER (PARTITION BY text ORDER BY ts, key) AS rn FROM memories) WHERE rn > 1)")
    con.commit()


def dump(db):
    raw = db._o
    other = sqlite3.connect(PATH)  # a second connection: only committed data is visible
    other.row_factory = sqlite3.Row
    ents = {r["name"]: r["kind"] for r in other.execute("SELECT * FROM entities")}
    mems = {r["key"]: dict(text=r["text"], ts=r["ts"], importance=r["importance"],
                           emb=np.frombuffer(r["embedding"], dtype=np.float32), owner=r["entity"], mentions=[])
            for r in other.execute("SELECT * FROM memories")}
    for r in other.execute("SELECT * FROM mentions"):
        mems[r["memory"]]["mentions"].append(r["entity"])  # KeyError here = orphan link
    other.close()
    return ents, mems


if __name__ == "__main__":
    d = C.fresh_dir("sqlite3")
    PATH = os.path.join(d, "mem.db")
    raw = sqlite3.connect(PATH)
    raw.row_factory = sqlite3.Row
    print("sqlite3", sqlite3.sqlite_version)
    raw.execute("PRAGMA foreign_keys = ON")
    raw.executescript(SCHEMA)
    db = C.Counted(raw, calls={"execute", "executemany", "executescript"}, tx={"commit", "rollback"})
    C.run_all("sqlite3", db, t1_insert_with_links, t2_upsert, t3_latest, t4_nearest,
              t5_delete_entity, t6_dedupe, dump)
