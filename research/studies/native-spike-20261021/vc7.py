#!/usr/bin/env python3
"""Phase 7 vector check (direction only): 100k x 128-d random vectors, LSM_VECTOR index, 1,000 searches, as vector_check.py, plus
VC_LOAD=row (default: one INSERT statement per vector) | bulk (insert_columns of id + vec, on a DOCUMENT type: the same call on both backends)
VC_PTRACE=1 lets gdb attach (prctl PR_SET_PTRACER ANY) and writes the pid to $VC_PIDFILE. Prints the image's exec timers when native."""
import ctypes, json, os, shutil, sys, time
import numpy as np
import arcadedb_embedded as a

if os.environ.get("VC_PTRACE"):
    ctypes.CDLL(None).prctl(0x59616D61, ctypes.c_ulong(-1).value)
    open(os.environ.get("VC_PIDFILE", "/tmp/vc7.pid"), "w").write(str(os.getpid()))
N, DIM, Q, K = 100_000, 128, 1_000, 10
root = sys.argv[1]
n = int(os.environ.get("VC_N", N))
mode = os.environ.get("VC_LOAD", "row")
backend = os.environ.get("ARCADEDB_BACKEND", "jpype")
path = os.path.join(root, f"vec7_{backend}_{mode}")
shutil.rmtree(path, ignore_errors=True)
rng = np.random.default_rng(42)
data = rng.random((n, DIM), dtype=np.float32)
queries = rng.random((Q, DIM), dtype=np.float32)
db = a.create_database(path)
db.command("sql", "CREATE VERTEX TYPE V" if mode == "row" else "CREATE DOCUMENT TYPE V")
db.command("sql", "CREATE PROPERTY V.id INTEGER")
db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS")
t = time.perf_counter()
if mode == "row":
    for start in range(0, n, 10_000):
        with db.transaction():
            for i in range(start, min(start + 10_000, n)):
                db.command("sql", "INSERT INTO V SET id = ?, vec = ?", i, data[i]).close()
else:
    got = db.insert_columns("V", {"id": np.arange(n, dtype=np.int64), "vec": (data.tolist() if os.environ.get("VC_TOLIST") else list(data))}, commit_every=10_000)
    assert got == n, got
load_s = time.perf_counter() - t
cnt = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]
assert cnt == n, cnt
t = time.perf_counter()
db.command("sql", f'CREATE INDEX ON V (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}').close()
build_s = time.perf_counter() - t
db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", queries[0]).to_list()
t = time.perf_counter()
hits = 0
for q in queries:
    rows = db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", q).to_list()
    hits += len(rows)
search_s = time.perf_counter() - t
first = db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", queries[0]).to_list()[0]["r"][0]
print(f"BACKEND={backend} MODE={mode} N={n} DIM={DIM} DIST0={first['distance'] if isinstance(first, dict) else first.get('distance')}", flush=True)
print(f"LOAD_S={load_s:.2f} BUILD_S={build_s:.2f} SEARCH_S={search_s:.3f} PER_SEARCH_MS={search_s / Q * 1e3:.3f} ROWS={hits}", flush=True)
try:
    from arcadedb_embedded._native import lib
    if lib.loaded():
        print("DIAG_TIMERS", json.dumps(lib.diag().get("exec_timers_ns")), flush=True)
except Exception as e:
    print("DIAG_ERR", e, flush=True)
db.close()
shutil.rmtree(path, ignore_errors=True)
os._exit(0)
