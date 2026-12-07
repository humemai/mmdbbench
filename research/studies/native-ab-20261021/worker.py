#!/usr/bin/env python3
"""One timed figure in a fresh process: worker.py FIGURE DBDIR [--dry]. Prints one line: RESULT figure=<f> value=<seconds> ...

The backend is chosen by ARCADEDB_BACKEND (jpype | native); the code below is DSL-only so both arms run identical calls.
DBDIR is a private copy of the database prep.py built (the driver copies it before the run, outside the timed window).
"""
import os
import sys
import time

T0 = time.perf_counter()  # cold_open measures from here: import + library/JVM start + open + first query

fig, dbdir = sys.argv[1], sys.argv[2]
dry = "--dry" in sys.argv
import arcadedb_embedded as a  # noqa: E402

N_LOOKUP = 200 if dry else 20_000
N_INSERT = 2_000 if dry else 100_000
N_VEC_Q = 20 if dry else 1_000
N_HOP_Q = 20 if dry else 500
TPCH_REPS = 1 if dry else 5


def emit(value, **extra):
    extra_s = " ".join(f"{k}={v}" for k, v in extra.items())
    print(f"RESULT figure={fig} value={value:.6f} backend={os.environ.get('ARCADEDB_BACKEND', 'jpype')} {extra_s}", flush=True)
    os._exit(0)  # no JVM/isolate teardown in the figure


if fig == "cold_open_first_query":
    db = a.open_database(dbdir)
    n = db.query("sql", "SELECT count(*) AS c FROM Item").first().get("c")
    emit(time.perf_counter() - T0, rows=n)

db = a.open_database(dbdir)
# warm the connection path once (untimed): the figures below are steady-state except cold_open_first_query
db.query("sql", "SELECT 1 AS x").to_list()

if fig == "point_lookup":
    ids = [(i * 7919) % 100_000 for i in range(N_LOOKUP)]
    t = time.perf_counter()
    for i in ids:
        db.query("sql", "SELECT FROM Item WHERE id = ?", i).first()
    emit(time.perf_counter() - t, n=N_LOOKUP)

elif fig == "batch_insert_100k":
    db.command("sql", "CREATE DOCUMENT TYPE Ins").close()
    db.command("sql", "CREATE PROPERTY Ins.id INTEGER").close()
    t = time.perf_counter()
    for start in range(0, N_INSERT, 10_000):
        with db.transaction():
            for i in range(start, min(start + 10_000, N_INSERT)):
                db.command("sql", "INSERT INTO Ins SET id = ?, name = ?, val = ?", i, "n%d" % i, i * 0.5).close()
    emit(time.perf_counter() - t, n=N_INSERT)

elif fig == "tpch_agg":
    q = (
        "SELECT flag, status, sum(qty) AS sq, sum(price) AS sp, sum(price * (1 - disc)) AS sdp, "
        "sum(price * (1 - disc) * (1 + tax)) AS sdt, avg(qty) AS aq, avg(price) AS ap, avg(disc) AS ad, count(*) AS c "
        "FROM Lineitem WHERE shipdate <= date('1998-09-02', 'yyyy-MM-dd') GROUP BY flag, status ORDER BY flag, status"
    )
    db.query("sql", q).to_list()  # untimed first run: plan cache
    t = time.perf_counter()
    for _ in range(TPCH_REPS):
        rows = db.query("sql", q).to_list()
    emit(time.perf_counter() - t, groups=len(rows), reps=TPCH_REPS)

elif fig == "vector_search":
    import numpy as np

    rng = np.random.default_rng(7)
    qs = rng.random((N_VEC_Q, 128), dtype=np.float32)
    sql = "SELECT vectorNeighbors('Vec[vec]', ?, 10) AS r"
    db.query("sql", sql, qs[0]).to_list()  # numpy float32: the engine wants float[]
    t = time.perf_counter()
    for q in qs:
        db.query("sql", sql, q).to_list()
    emit(time.perf_counter() - t, n=N_VEC_Q)

elif fig == "cypher_2hop":
    cy = "MATCH (a:Person {id: $id})-[:KNOWS]->()-[:KNOWS]->(c) RETURN count(DISTINCT c) AS n"
    db.query("opencypher", cy, {"id": 1}).to_list()
    ids = [(i * 104729) % 20_000 for i in range(N_HOP_Q)]
    t = time.perf_counter()
    for i in ids:
        db.query("opencypher", cy, {"id": i}).to_list()
    emit(time.perf_counter() - t, n=N_HOP_Q)

else:
    sys.exit(f"unknown figure {fig}")
