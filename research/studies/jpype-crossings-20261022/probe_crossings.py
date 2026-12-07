#!/usr/bin/env python3
"""REMOVE WHEN: the JPype-crossings study (README.md, FINDINGS.md in this folder) is finished and its figures are in the guide.
probe_crossings.py [N] [D]: UNTIMED micro-profile of the Python/Java crossings of the vector load and read paths (one process, one wheel, cores 12-13).
Every `UNTIMED` line is a single pass on a noisy laptop: it ranks paths and finds the crossing counts, it is NOT a speed claim (those come from ab.py)."""
import os, sys, time, json, tempfile, shutil, traceback
import numpy as np
import jpype
import arcadedb_embedded as adb
from arcadedb_embedded.type_conversion import json_bulk_dumps
from arcadedb_embedded.vector import to_java_float_array

N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
D = int(sys.argv[2]) if len(sys.argv) > 2 else 128
X = np.random.default_rng(1).standard_normal((N, D)).astype(np.float32)
print(f"INFO wheel={getattr(adb, '__version__', '?')} N={N} D={D}", flush=True)


def u(name, seconds, per, unit="us/row"):
    print(f"UNTIMED {name} {seconds / per * 1e6:.2f} {unit}   (total {seconds * 1000:.0f} ms for {per})", flush=True)


def T(label, fn, per=N):
    t = time.perf_counter()
    try:
        r = fn()
    except Exception as e:  # keep going: one failing probe must not hide the others
        print(f"UNTIMED {label} FAILED {type(e).__name__}: {str(e)[:200]}", flush=True)
        return None
    u(label, time.perf_counter() - t, per)
    return r


d = tempfile.mkdtemp(prefix="jc-", dir=os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jpype-crossings-work")) if os.path.isdir(os.path.expanduser("~/build-scratch")) else None)
db = adb.create_database(os.path.join(d, "db"), jvm_kwargs={"heap_size": "2g"})
try:
    seq = [0]

    def fresh(kind="DOCUMENT", embed="ARRAY_OF_FLOATS"):
        seq[0] += 1
        t = f"T{seq[0]}"
        db.command("sql", f"CREATE {kind} TYPE {t}")
        db.command("sql", f"CREATE PROPERTY {t}.id LONG")
        if embed:
            db.command("sql", f"CREATE PROPERTY {t}.embedding {embed}")
        return t

    rows_l = [{"id": i, "embedding": X[i].tolist()} for i in range(N)]
    rows_np = [{"id": i, "embedding": X[i]} for i in range(N)]
    rows_noemb = [{"id": i} for i in range(N)]

    # ---- pure-Python halves of the JSON path
    T("py json_bulk_dumps (check + dumps), list embedding", lambda: json_bulk_dumps(rows_l[:10000]), 10000)
    T("py json.dumps only, list embedding", lambda: json.dumps(rows_l[:10000], allow_nan=False), 10000)
    T("py float32 matrix from list rows (np.array dtype float32)", lambda: np.array([r["embedding"] for r in rows_l[:10000]], dtype=np.float32), 10000)
    T("py float32 matrix from list rows (np.fromiter chain)", lambda: np.fromiter((x for r in rows_l[:10000] for x in r["embedding"]), dtype=np.float32, count=10000 * D), 10000)
    T("py json_bulk_dumps, no embedding", lambda: json_bulk_dumps(rows_noemb[:10000]), 10000)

    # ---- load paths (each into a fresh type; includes begin/commit)
    t_nb = fresh(embed=None)
    T("insert_many, dict rows without embedding (engine floor)", lambda: db.insert_many(t_nb, rows_noemb))
    t_ml = fresh()
    T("insert_many, dict rows, embedding = list[float]  (JSON path)", lambda: db.insert_many(t_ml, rows_l))
    t_mn = fresh()
    T("insert_many, dict rows, embedding = np.float32 row (JSON TypeError -> per-row fallback)", lambda: db.insert_many(t_mn, rows_np[:N // 4]), N // 4)
    t_cj = fresh()
    ids = np.arange(N, dtype=np.int64)
    JF = jpype.JArray(jpype.JFloat)
    T("insert_columns, id column + embedding = [JArray(JFloat)(row)] (1 crossing per row)", lambda: db.insert_columns(t_cj, {"id": ids, "embedding": [JF(X[i]) for i in range(N)]}))
    t_c2 = fresh()
    T("insert_columns, 2-D float32 matrix column (today)", lambda: db.insert_columns(t_c2, {"id": ids, "embedding": X}))
    t_cl = fresh()
    T("insert_columns, embedding = list of np rows (per element, JPype-converted)", lambda: db.insert_columns(t_cl, {"id": ids[:N // 4], "embedding": [X[i] for i in range(N // 4)]}), N // 4)
    t_cll = fresh()
    T("insert_columns, embedding = list of list[float] (per element)", lambda: db.insert_columns(t_cll, {"id": ids[:N // 4], "embedding": [rows_l[i]["embedding"] for i in range(N // 4)]}), N // 4)

    def per_record(t, mk):
        def go():
            with db.transaction():
                for i in range(N // 4):
                    doc = db.new_document(t)
                    doc.set("id", i)
                    doc.set("embedding", mk(i))
                    doc.save()
        return go

    t_p1 = fresh()
    T("new_document + set(list[float]) + save, per record", per_record(t_p1, lambda i: rows_l[i]["embedding"]), N // 4)
    t_p2 = fresh()
    T("new_document + set(JArray(JFloat)(np row)) + save, per record", per_record(t_p2, lambda i: to_java_float_array(X[i])), N // 4)
    t_p3 = fresh()
    T("new_document + set(np.float32 row) + save, per record", per_record(t_p3, lambda i: X[i]), N // 4)

    # ---- graph load
    tv_l = fresh("VERTEX")
    def gv(t, rws):
        def go():
            with db.graph_batch(batch_size=100_000, use_wal=False) as gb:
                return gb.create_vertices(t, rws)
        return go
    T("graph_batch.create_vertices, props with list embedding (property-matrix path)", gv(tv_l, rows_l[:N // 2]), N // 2)
    tv_n = fresh("VERTEX")
    T("graph_batch.create_vertices, props with np.float32 row embedding", gv(tv_n, rows_np[:N // 2]), N // 2)
    tv_0 = fresh("VERTEX", embed=None)
    T("graph_batch.create_vertices, props without embedding (JSON bulk path)", gv(tv_0, rows_noemb[:N // 2]), N // 2)

    # ---- what each path stored (untimed correctness: same values?)
    def stored(t, i):
        return np.array(db.query("sql", f"SELECT embedding FROM {t} WHERE id = {i}").first().get("embedding"), dtype=np.float64)
    for name, t in [("insert_many list", t_ml), ("insert_many np", t_mn), ("insert_columns JArray rows", t_cj), ("insert_columns list of np", t_cl), ("insert_columns list of list", t_cll),
                    ("per-record list", t_p1), ("per-record JArray", t_p2), ("per-record np", t_p3), ("create_vertices list", tv_l), ("create_vertices np", tv_n)]:
        try:
            got = stored(t, 3)
            print(f"INFO stored[{name}] equals float32 source: {bool(np.array_equal(got, X[3].astype(np.float64)))}  max|d|={np.abs(got - X[3]).max():.3g}", flush=True)
        except Exception as e:
            print(f"INFO stored[{name}] FAILED {type(e).__name__}: {str(e)[:120]}", flush=True)

    # ---- read paths
    sel = f"SELECT id, embedding FROM {t_ml}"
    rs_n = T("read: query.to_list()  (TypedRows JSON + float[] side array)", lambda: db.query("sql", sel).to_list())
    T("read: iterate Result, r.get('embedding') (hasNext/next + propertyOrNull per row)", lambda: [r.get("embedding") for r in db.query("sql", sel)])
    T("read: iter_dicts()", lambda: list(db.query("sql", sel).iter_dicts()))
    T("read: to_columns()", lambda: db.query("sql", sel).to_columns())
    try:
        T("read: to_arrow()", lambda: db.query("sql", sel).to_arrow())
    except Exception as e:
        print("INFO to_arrow skipped", type(e).__name__, flush=True)
    T("read: to_json_list()", lambda: db.query("sql", sel).to_json_list())

    # ---- per-element vs one-buffer pieces
    q = X[0]
    ql = X[0].tolist()
    K = 20000
    def rep(f):
        def go():
            for _ in range(K):
                f()
        return go
    T("to_java_float_array(np.float32)", rep(lambda: to_java_float_array(q)), K)
    T("to_java_float_array(list[float])", rep(lambda: to_java_float_array(ql)), K)
    big = jpype.JClass("java.lang.System")
    T("one trivial JPype static call (System.nanoTime())", rep(lambda: big.nanoTime()), K)
    jarr = JF(q)
    T("float[] -> Python list via memoryview.tolist() (Result.get on a float[])", rep(lambda: memoryview(jarr).tolist()), K)
    T("float[] -> np.frombuffer(memoryview(jarr)) (no per-element Python float)", rep(lambda: np.frombuffer(memoryview(jarr), dtype=np.float32)), K)
    T("float[] -> convert_java_to_python()", rep(lambda: adb.type_conversion.convert_java_to_python(jarr)), K)

    # ---- vector search (small index)
    M = 5000
    tv = fresh("VERTEX")
    with db.graph_batch(batch_size=100_000, use_wal=False) as gb:
        gb.create_vertices(tv, [{"id": i, "embedding": X[i].tolist()} for i in range(M)])
    db.command("sql", f"CREATE INDEX ON {tv} (embedding) LSM_VECTOR METADATA " + json.dumps({"dimensions": D, "similarity": "EUCLIDEAN"}))
    idx = db.schema.get_vector_index(tv, "embedding")
    idx.build_graph_now()
    Q = X[:300]
    T("vector search: idx.find_nearest(np row, k=10) (per query)", lambda: [idx.find_nearest(Q[i], k=10) for i in range(300)], 300)
    jidx = idx._java_index if idx._get_primary_lsm_index() is None else idx._get_primary_lsm_index()
    T("vector search: raw findNeighborsFromVector only (no hits crossing)", lambda: [jidx.findNeighborsFromVector(to_java_float_array(Q[i]), 10) for i in range(300)], 300)
    res = idx.find_nearest(Q[0], k=10)
    rids = [str(getattr(r, "get_identity", lambda: r)()) for r, _ in idx.find_nearest(Q[0], k=10)]
    allowed = [f"#{db.schema.get_type(tv).get_id() if hasattr(db.schema.get_type(tv), 'get_id') else 0}:{i}" for i in range(2000)] if False else None
    big_rids = [str(r["@rid"]) if isinstance(r, dict) else None for r in []]
    ids_rids = [row.get("rid") for row in db.query("sql", f"SELECT @rid AS rid FROM {tv} LIMIT 5000").to_list()]
    ids_rids = [str(x) for x in ids_rids]
    def filt(n):
        return lambda: idx.find_nearest(Q[0], k=10, allowed_rids=ids_rids[:n])
    T("vector search with allowed_rids (2000 rids): one call", filt(2000), 1)
    T("vector search with allowed_rids (5000 rids): one call", filt(5000), 1)
    T("vector search with allowed_rids (10 rids): one call", filt(10), 1)
    print("DONE", flush=True)
finally:
    db.close()
    shutil.rmtree(d, ignore_errors=True)
