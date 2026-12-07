#!/usr/bin/env python3
"""REMOVE WHEN: the vecparam-107-ab-laptop study is finished. build_db.py KIND DIM OUTDIR (untimed, through quiet_build): the first 100,000 rows of dbpedia-openai3-<DIM>-100000/base.npy as document type Doc (id INTEGER, embedding ARRAY_OF_FLOATS),
loaded with db.insert_columns in slices of 10,000, then db.create_vector_index("Doc", "embedding", DIM, id_property="id", distance_function="cosine") with every other argument at the public default (INT8, hierarchy, build now);
run on the BASE wheel of KIND. The timed runs open this directory read-only. Prints `BUILD ok KIND DIM seconds`."""
import os, shutil, sys, time
import numpy as np
KIND, DIM, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
N = 100_000
base = np.load(os.path.join(os.environ["VP_DATA"], f"dbpedia-openai3-{DIM}-100000", "base.npy"), mmap_mode="r"); assert base.shape == (N, DIM), base.shape
import arcadedb as a
assert a.__backend__ == KIND, (a.__backend__, KIND)
shutil.rmtree(OUT, ignore_errors=True); T = time.perf_counter; t0 = T()
db = a.create_database(OUT)
def cmd(sql):
    r = db.command("sql", sql)
    if r is not None:
        try: r.close()
        except Exception: pass
cmd("CREATE DOCUMENT TYPE Doc"); cmd("CREATE PROPERTY Doc.id INTEGER"); cmd("CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
loaded = 0
for lo in range(0, N, 10_000):
    loaded += db.insert_columns("Doc", {"id": np.arange(lo, lo + 10_000, dtype=np.int64), "embedding": np.ascontiguousarray(base[lo:lo + 10_000], dtype=np.float32)}, commit_every=10_000)
assert loaded == N, loaded
t1 = T(); db.create_vector_index("Doc", "embedding", DIM, id_property="id", distance_function="cosine"); t2 = T()
q = np.ascontiguousarray(np.load(os.path.join(os.environ["VP_DATA"], f"dbpedia-openai3-{DIM}-100000", "q.npy"), mmap_mode="r")[:20], dtype=np.float32)
sql = "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10, { efSearch: 100 })))"
for v in q:
    got = db.query("sql", sql, v).to_list(); assert len(got) == 10, got
cnt = int(db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"]); assert cnt == N, cnt
db.close()
print(f"BUILD ok {KIND} {DIM} load {t1 - t0:.1f}s index {t2 - t1:.1f}s total {T() - t0:.1f}s", flush=True)
