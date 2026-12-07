#!/usr/bin/env python3
"""probe.py CASE (2026-10-31): which jvector provider a native-image process runs when ARCADEDB_VECTOR_PROVIDER is unset and no
libjvector sits next to the engine (the macOS and Windows wheels). CASE diag-first: lib.diag() before any database, then a database
with a vector index, then diag() again. CASE db-first: the database and index first, then diag(). Run by run.sh on an extracted wheel."""
import json, os, sys, tempfile, time

case = sys.argv[1]
assert "ARCADEDB_VECTOR_PROVIDER" not in os.environ
import arcadedb
import numpy as np
from arcadedb._native import lib


def work():
    # the public calls of vector-wheels-ab-laptop-20261026/vec.py: insert_columns with a 2-D float32 column, create_vector_index, find_nearest
    with tempfile.TemporaryDirectory(dir=os.environ.get("BENCH_WORK")) as d:
        db = arcadedb.create_database(os.path.join(d, "db"))
        for s in ("CREATE VERTEX TYPE Doc", "CREATE PROPERTY Doc.id INTEGER", "CREATE PROPERTY Doc.vec ARRAY_OF_FLOATS"):
            db.command("sql", s)
        X = np.random.default_rng(1).standard_normal((2000, 32), dtype=np.float32)
        db.insert_columns("Doc", {"id": np.arange(2000, dtype=np.int64), "vec": X}, commit_every=1000)
        t = time.perf_counter(); idx = db.create_vector_index("Doc", "vec", 32, id_property="id"); build_s = time.perf_counter() - t
        n = len(idx.find_nearest(X[0], 5))
        db.close()
        return n, round(build_s, 3)


out = {"case": case, "env_provider": os.environ.get("ARCADEDB_VECTOR_PROVIDER")}
if case == "diag-first":
    out["diag_before_db"] = lib.diag()["provider"].rsplit(".", 1)[-1]
    out["hits"], out["build_s_untimed"] = work()
    out["diag_after_db"] = lib.diag()["provider"].rsplit(".", 1)[-1]
elif case == "db-first":
    out["hits"], out["build_s_untimed"] = work()
    out["diag_after_db"] = lib.diag()["provider"].rsplit(".", 1)[-1]
else:
    sys.exit("case: diag-first | db-first")
print("PROBE " + json.dumps(out), flush=True)
