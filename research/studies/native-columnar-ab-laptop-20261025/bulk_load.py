#!/usr/bin/env python3
"""REMOVE WHEN: the native-columnar-ab-laptop study is finished. One timed bulk load, one process: 1M mixed documents (id, grp INTEGER; val DOUBLE; cat, txt STRING; vec ARRAY_OF_FLOATS 32 x float32, seed 7),
UNIQUE index on id (the realistic shape of ../native-json-transport-20261025). env: WL=rows|frame (rows: insert_many of dict rows built as dataframe.py builds them, 100,000-row slices; frame: insert_dataframe of a
pandas frame built before the clock), N (default 1000000), BENCH_WORK (database root). Prints `RESULT <wl>_mixed_i1_load_s <seconds> s` (the load only: data generation, the frame and the dict rows' construction
excluded for `frame`, included for `rows` as in the untimed study, whose `rows` stage is part of the cost) and `CHECK ok bulk` after the count and a stored-record check."""
import os, shutil, sys, time
import numpy as np
import arcadedb_embedded as a
WL = os.environ["WL"]; N = int(os.environ.get("N", 1_000_000)); DIM = 32; SLICE = 100_000
root = os.environ["BENCH_WORK"]; path = os.path.join(root, f"bulk_{WL}"); shutil.rmtree(path, ignore_errors=True); os.makedirs(root, exist_ok=True)
rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
data = {"id": ids, "grp": ids % 1000, "val": (ids * 37 % 10007) / 7.0, "cat": ["c%d" % (k % 20) for k in range(N)],
        "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)], "vec": rng.standard_normal((N, DIM), dtype=np.float32)}
names = list(data)
db = a.create_database(path)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
    db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
if WL == "frame":
    import pandas as pd
    frame = pd.DataFrame({**{k: v for k, v in data.items() if k != "vec"}, "vec": list(data["vec"])})
t = time.perf_counter()
if WL == "rows":
    for lo in range(0, N, SLICE):
        hi = min(N, lo + SLICE)
        lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
        db.insert_many("D", [dict(zip(names, r)) for r in zip(*lists)])
else:
    db.insert_dataframe("D", frame)
load = time.perf_counter() - t
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]
ok = cnt == N and r["cat"] == data["cat"][7] and r["txt"] == data["txt"][7] and np.array_equal(np.asarray(r["vec"], dtype=np.float32), data["vec"][7])
db.close(); shutil.rmtree(path, ignore_errors=True)
print(f"RESULT {WL}_mixed_i1_load_s {load:.3f} s", flush=True)
print("CHECK ok bulk" if ok else f"CHECK FAILED count={cnt}", flush=True)
