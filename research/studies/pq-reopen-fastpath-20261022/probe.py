"""probe.py PHASE ARM DB: untimed check of two PQ oddities (build_graph_now after CREATE INDEX; 'Deleted vectors detected' on reopen).
PHASE build: create, insert 20k SIFT, CREATE INDEX, recall, build_graph_now, recall, close. PHASE reopen: open, first query, recall."""
import json, os, shutil, sys, time
import numpy as np
import arcadedb_embedded as adb
from arcadedb_embedded import to_java_float_array
phase, arm, path = sys.argv[1:4]; N, NQ, K = int(os.environ.get("N", 20000)), 100, 10
D = os.path.expanduser("~/bench-data/dense1m")
X = np.asarray(np.load(os.path.join(D, "sift_train.npy"), mmap_mode="r")[:N], dtype=np.float32)
Q = np.asarray(np.load(os.path.join(D, "sift_test.npy"), mmap_mode="r")[:NQ], dtype=np.float32)
gt = np.stack([np.argsort(((X - q) ** 2).sum(1))[:K] for q in Q])
SQL = f"SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, {K}, {{ efSearch: 100 }})))"
def recall(db):
    t = time.perf_counter(); first = None; hit = 0
    for i, q in enumerate(Q):
        ids = [r.get("id") for r in db.query("sql", SQL, to_java_float_array(q)).to_list()]
        if first is None: first = time.perf_counter() - t
        hit += len(set(ids) & set(gt[i].tolist()))
    return hit / (NQ * K), first
def out(**kw): print("\nPROBE " + json.dumps({"phase": phase, "arm": arm, **kw}), flush=True)
if phase == "build":
    shutil.rmtree(path, ignore_errors=True)
    db = adb.create_database(path, jvm_kwargs={"heap_size": "4g"})
    db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id LONG"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
    db.insert_many("Doc", ({"id": i, "embedding": X[i].tolist()} for i in range(N)))
    meta = {"dimensions": 128, "similarity": "EUCLIDEAN", "quantization": arm}
    if arm == "PRODUCT": meta.update({"pqSubspaces": 32, "pqClusters": 256})
    t = time.perf_counter(); db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps(meta)); c = time.perf_counter() - t
    r0, f0 = recall(db)
    t = time.perf_counter()
    if not os.environ.get("NOBGN"): db.schema.get_vector_index("Doc", "embedding").build_graph_now()
    g = time.perf_counter() - t
    r1, f1 = recall(db)
    out(create_s=round(c, 2), recall_after_create=round(r0, 3), first_q_after_create_s=round(f0, 2), build_graph_now_s=round(g, 2), recall_after_bgn=round(r1, 3), first_q_after_bgn_s=round(f1, 2))
    db.close()
else:
    t = time.perf_counter(); db = adb.open_database(path, jvm_kwargs={"heap_size": "4g"}); o = time.perf_counter() - t
    r, f = recall(db); out(open_s=round(o, 2), recall=round(r, 3), first_q_s=round(f, 2)); db.close()
