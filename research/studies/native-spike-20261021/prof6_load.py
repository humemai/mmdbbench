#!/usr/bin/env python3
"""Phase 6: break the 100k-vector LOAD loop into steps on the native backend (untimed-for-claims, direction only).
usage: ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB=... python prof6_load.py WORKDIR [N]
Steps per insert (N inserts each, one transaction per 10k as in vector_check.py): python encode, bare crossing (arcadedb_n_tx mark),
insert id only, insert id+vec (full path), full path with pre-encoded params (no Python encode)."""
import os, shutil, sys, time
import numpy as np
import arcadedb_embedded as a
from arcadedb_embedded._native import lib
from arcadedb_embedded._native.codec import encode_params, loads

root = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
DIM = 128
rng = np.random.default_rng(42)
data = rng.random((n, DIM), dtype=np.float32)
path = os.path.join(root, "prof6"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
db.command("sql", "CREATE VERTEX TYPE V").close()
db.command("sql", "CREATE PROPERTY V.id INTEGER").close()
db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS").close()
db.command("sql", "CREATE VERTEX TYPE W").close()
db.command("sql", "CREATE PROPERTY W.id INTEGER").close()
pc = time.perf_counter

def timeit(label, fn):
    t = pc(); fn(); dt = pc() - t
    print(f"{label:46s} {dt:8.3f} s  {dt / n * 1e6:8.1f} us/op", flush=True)

timeit("python encode_params(id, vec)", lambda: [encode_params((i, data[i])) for i in range(n)])
timeit("python encode_params(id)", lambda: [encode_params((i,)) for i in range(n)])
h = db._h
timeit("bare crossing (n_tx mark + decode)", lambda: [lib.call("arcadedb_n_tx", h, 3) for i in range(n)])
pre = [lib.b(encode_params((i, data[i]))) for i in range(n)]
sql = lib.b("INSERT INTO V SET id = ?, vec = ?")
sqlw = lib.b("INSERT INTO W SET id = ?")
def loop(fn):
    for s in range(0, n, 10000):
        with db.transaction():
            for i in range(s, min(s + 10000, n)):
                fn(i)
timeit("select 1 (no tx)", lambda: [db.query("sql", "SELECT 1").close() for i in range(n)])
timeit("insert W id only, full path", lambda: loop(lambda i: db.command("sql", "INSERT INTO W SET id = ?", i).close()))
timeit("insert V id+vec, full path", lambda: loop(lambda i: db.command("sql", "INSERT INTO V SET id = ?, vec = ?", i, data[i]).close()))
def raw(i):
    lib.call("arcadedb_n_exec", h, 1, b"sql", sql, pre[i], 1000)
timeit("insert V id+vec, pre-encoded, raw call+decode", lambda: loop(raw))
if os.environ.get("PROF6_BIN"):
    def binins(i):
        buf = data[i].tobytes()
        lib.call("arcadedb_n_exec_bin", h, 1, b"sql", b"INSERT INTO V SET id = ?, vec = ?", ('{"pos":[%d,{"\\u0001":["B",0]}]}' % i).encode(), 1000, buf, len(buf))
    timeit("insert V id+vec, binary buffer", lambda: loop(binins))
db.close(); shutil.rmtree(path, ignore_errors=True)
os._exit(0)
