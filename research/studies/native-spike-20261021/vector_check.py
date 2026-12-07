#!/usr/bin/env python3
"""Untimed-for-claims vector check (direction only): 100k x 128-d random vectors, LSM_VECTOR index, 1,000 searches.

Run once per backend (same code, DSL only):
  ARCADEDB_BACKEND=jpype  taskset -c 12,13 python vector_check.py /path/to/scratch 2>&1 | tee jpype.log
  ARCADEDB_BACKEND=native taskset -c 12,13 python vector_check.py /path/to/scratch 2>&1 | tee native.log
Prints BUILD_S (index build), LOAD_S (insert), SEARCH_S (1,000 searches), per-search ms, and the lines the engine logs about
jvector's VectorizationProvider (grep them from the log: they go to stderr).
"""
import os
import shutil
import sys
import time

import numpy as np

import arcadedb_embedded as a

N, DIM, Q, K = 100_000, 128, 1_000, 10
root = sys.argv[1]
n = int(os.environ.get("VC_N", N))
path = os.path.join(root, f"vec_{os.environ.get('ARCADEDB_BACKEND', 'jpype')}")
shutil.rmtree(path, ignore_errors=True)
rng = np.random.default_rng(42)
data = rng.random((n, DIM), dtype=np.float32)
queries = rng.random((Q, DIM), dtype=np.float32)

db = a.create_database(path)
db.command("sql", "CREATE VERTEX TYPE V")
db.command("sql", "CREATE PROPERTY V.id INTEGER")
db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS")
t = time.perf_counter()
for start in range(0, n, 10_000):
    with db.transaction():
        for i in range(start, min(start + 10_000, n)):
            db.command("sql", "INSERT INTO V SET id = ?, vec = ?", i, data[i]).close()
load_s = time.perf_counter() - t
t = time.perf_counter()
db.command("sql", f'CREATE INDEX ON V (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}').close()
build_s = time.perf_counter() - t
# warm one query, then time the loop
db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", queries[0]).to_list()
t = time.perf_counter()
hits = 0
for q in queries:
    rows = db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", q).to_list()
    hits += len(rows)
search_s = time.perf_counter() - t
print(f"BACKEND={os.environ.get('ARCADEDB_BACKEND', 'jpype')} N={n} DIM={DIM}", flush=True)
print(f"LOAD_S={load_s:.2f} BUILD_S={build_s:.2f} SEARCH_S={search_s:.3f} PER_SEARCH_MS={search_s / Q * 1e3:.3f} ROWS={hits}", flush=True)
db.close()
shutil.rmtree(path, ignore_errors=True)
os._exit(0)
