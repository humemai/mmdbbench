"""Untimed recall sweep of the e2 lane's ArcadeDB vector step over efSearch (the e2 generator, DDL and recall check copied from e2_hybrid.py).

usage: sweep_arcade.py SCALE(e2|e2_500k) REP OUT.jsonl
Build = the lane's (LSM_VECTOR EUCLIDEAN, beamWidth 100, storeVectorsInGraph false, maxConnections default 32), index created AFTER the load.
Vector step = `SELECT pid FROM (SELECT expand(vectorNeighbors(idx, q, 10 [, ef])))`, 200 queries (the lane's READ_OPS), recall@10 against the
exact top 10 over all vectors. Latencies are information only: this is an untimed probe, not a speed claim.
"""
import json, os, random, statistics, sys, time
import numpy as np

SCALE, REP, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
PRODUCTS = {"e2": 50_000, "e2_500k": 500_000}[SCALE]
DIM, K, OPS, WARMUP, SEED, READ_OPS = 64, 10, 300, 20, 20260721, 200
EFS = [None, 20, 50, 100, 150, 200, 300, 400, 600, 800, 1200, 1600, 2400, 3200]
if os.environ.get("SWEEP_EFS"):   # replicate runs: SWEEP_EFS=800,1200,1600
    EFS = [int(x) for x in os.environ["SWEEP_EFS"].split(",")]

rng = np.random.default_rng(SEED)
vecs = rng.standard_normal((PRODUCTS, DIM)).astype(np.float32)
vecs /= np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-12)
queries = [rng.standard_normal(DIM).astype(np.float32) for _ in range(OPS + WARMUP)]
queries = [q / max(float(np.linalg.norm(q)), 1e-12) for q in queries]

def brute(q):
    d = np.linalg.norm(vecs - q, axis=1)
    return set(int(i) for i in np.argsort(d, kind="stable")[:K])
want = [brute(queries[i % len(queries)]) for i in range(READ_OPS)]

import arcadedb_embedded as a
from importlib.metadata import version
path = f"/tmp/e2_recall_sweep_{SCALE}_{REP}"
import shutil; shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path, jvm_kwargs={"heap_size": "4g"})
db.command("sql", "CREATE VERTEX TYPE Product")
db.command("sql", "CREATE PROPERTY Product.pid INTEGER")
db.command("sql", "CREATE PROPERTY Product.embedding ARRAY_OF_FLOATS")
db.command("sql", "CREATE INDEX ON Product (pid) UNIQUE_HASH")
t0 = time.time()
with db.graph_batch(batch_size=5000, expected_edge_count=0, bidirectional=True, commit_every=5000, use_wal=True) as b:
    b.create_vertices("Product", [{"pid": i, "embedding": a.to_java_float_array(vecs[i])} for i in range(PRODUCTS)])
load_s = time.time() - t0
t0 = time.time()
db.command("sql", f'''CREATE INDEX ON Product (embedding) LSM_VECTOR METADATA {{ "dimensions": {DIM}, "similarity": "EUCLIDEAN", "beamWidth": 100, "storeVectorsInGraph": false }}''')
index_s = time.time() - t0
print(f"[{SCALE} rep {REP}] load {load_s:.1f}s index {index_s:.1f}s wheel {version('arcadedb-embedded')}", file=sys.stderr, flush=True)

def run(ef):
    lat, rec = [], []
    for i in range(READ_OPS):
        q = a.to_java_float_array(queries[i % len(queries)])
        t = time.perf_counter()
        if ef is None:
            rows = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors(?, ?, ?)))", "Product[embedding]", q, K).to_list()
        else:
            rows = db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?)))", "Product[embedding]", q, K, max(ef, K)).to_list()
        lat.append((time.perf_counter() - t) * 1000)
        rec.append(len(set(int(r["pid"]) for r in rows) & want[i]) / K)
    return statistics.mean(rec), statistics.median(lat)

run(100)  # warm pass: the first query builds the graph
with open(OUT, "a") as f:
    for ef in EFS:
        r, p50 = run(ef)
        row = {"scale": SCALE, "rep": REP, "ef": ef if ef is not None else "default(no 4th arg)", "recall10": round(r, 4), "p50_ms_info": round(p50, 3),
               "n_queries": READ_OPS, "load_s": round(load_s, 1), "index_s": round(index_s, 1), "wheel": version("arcadedb-embedded")}
        print(json.dumps(row), file=sys.stderr, flush=True)
        f.write(json.dumps(row) + "\n"); f.flush()
db.close()
shutil.rmtree(path, ignore_errors=True)
