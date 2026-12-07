#!/usr/bin/env python3
"""Phase 7: split the cost of load, build and search by the image's exec step timers (direction only). usage: ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=... python prof7_search.py WORKDIR [N]"""
import os, shutil, sys, time
import numpy as np
import arcadedb_embedded as a
from arcadedb_embedded._native import lib

root = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
DIM, Q, K = 128, 1000, 10
rng = np.random.default_rng(42)
data = rng.random((n, DIM), dtype=np.float32); queries = rng.random((Q, DIM), dtype=np.float32)
path = os.path.join(root, "prof7"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE PROPERTY V.id INTEGER").close()
db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS").close()
def timers():
    t = lib.diag().get("exec_timers_ns"); return t
def show(label, t0, t1, wall):
    d = {k: (t1[k] - t0[k]) for k in t1}
    c = max(d["calls"], 1)
    print(f"{label:10s} wall {wall:7.3f} s calls {d['calls']:7d} per call us: args {d['args']/c/1e3:6.1f} json {d['json']/c/1e3:6.1f} engine {d['engine']/c/1e3:7.1f} reply {d['reply']/c/1e3:6.1f} | wall/call {wall/c*1e6:7.1f} us", flush=True)
t0 = timers(); w = time.perf_counter()
for s in range(0, n, 10000):
    with db.transaction():
        for i in range(s, min(s + 10000, n)):
            db.command("sql", "INSERT INTO V SET id = ?, vec = ?", i, data[i]).close()
t1 = timers(); show("load", t0, t1, time.perf_counter() - w)
db.command("sql", f'CREATE INDEX ON V (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}').close()
sql = f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r"
db.query("sql", sql, queries[0]).to_list()
t0 = timers(); w = time.perf_counter()
for q in queries:
    db.query("sql", sql, q).to_list()
t1 = timers(); show("search", t0, t1, time.perf_counter() - w)
rows = db.query("sql", sql, queries[0]).to_list(); print("ROW0", str(rows)[:600], flush=True)
import cProfile, pstats
pr = cProfile.Profile(); pr.enable()
for q in queries[:300]:
    db.query("sql", sql, q).to_list()
pr.disable(); pstats.Stats(pr).sort_stats("tottime").print_stats(8)
db.close(); shutil.rmtree(path, ignore_errors=True); os._exit(0)
