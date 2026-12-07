#!/usr/bin/env python3
"""build_index.py --arm NONE|PRODUCT|FUSED --n N --data DIR --out DBDIR: build one database (untimed, host, no memory cap). Documents are loaded first (Doc: id LONG, embedding
ARRAY_OF_FLOATS), then CREATE INDEX ... LSM_VECTOR (DSL-first, every setting a METADATA key), then build_graph_now(). EUCLIDEAN, 128 d. PRODUCT: 32 subspaces, 256 clusters, rerankOversample 10 (default),
fusedPQ false; FUSED is the same with fusedPQ true. Engine defaults for everything else (META_EXTRA='{"key": value}' overrides). Prints FILES (every file of the database with its size)."""
import argparse, json, os, shutil, sys, time
import numpy as np
HEAP = os.environ.get("BENCH_HEAP", "4g")
p = argparse.ArgumentParser(); p.add_argument("--arm", required=True, choices=["NONE", "INT8", "BINARY", "PRODUCT", "FUSED", "ENC8"]); p.add_argument("--n", type=int, required=True)
p.add_argument("--data", required=True); p.add_argument("--out", required=True); p.add_argument("--subspaces", type=int, default=32); p.add_argument("--chunk", type=int, default=20000); p.add_argument("--bench", action="store_true", help="print RESULT lines (build-time A/B)"); p.add_argument("--q", default=None, help="query dir of prep_data.py: runs the fusedPQ gate sweep before the close (phase=build)")
a = p.parse_args()
import arcadedb_embedded as adb
def phase(name):   # PHASE name epoch jvm_uptime_ms: the windows of the build-memory summary (score_buildmem.py); harmless elsewhere
    up = 0
    try: from jpype import JClass; up = int(JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getUptime())
    except Exception: pass
    print(f"\nPHASE {name} {time.time():.3f} {up}", flush=True)
X = np.load(os.path.join(a.data, "sift_train.npy"), mmap_mode="r")[: a.n]; dim = int(X.shape[1])
shutil.rmtree(a.out, ignore_errors=True); os.makedirs(os.path.dirname(a.out), exist_ok=True)
print(f"\nINFO build arm={a.arm} n={a.n} dim={dim} heap={HEAP} arcadedb_embedded={getattr(adb, '__version__', '?')}", flush=True)
db = adb.create_database(a.out, jvm_kwargs={"heap_size": HEAP})
try:
    db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id LONG"); db.command("sql", "CREATE PROPERTY Doc.embedding " + ("BINARY" if a.arm == "ENC8" else "ARRAY_OF_FLOATS"))   # ENC8: encoding=INT8, the property is one signed byte per dimension (SIFT is uint8: value - 128 is exact)
    phase("load_start"); t = time.perf_counter()
    for s in range(0, a.n, a.chunk):
        blk = np.asarray(X[s: s + a.chunk], dtype=np.float32)
        if a.arm == "ENC8":
            q8 = (blk.astype(np.int16) - 128).astype(np.int8)
            db.insert_many("Doc", ({"id": s + i, "embedding": q8[i].tobytes()} for i in range(len(blk))))
        else:
            db.insert_many("Doc", ({"id": s + i, "embedding": blk[i].tolist()} for i in range(len(blk))))   # JSON path of insert_many: chunked, so the Python lists stay small
    load_s = time.perf_counter() - t; phase("load_end")
    meta = {"dimensions": dim, "similarity": "EUCLIDEAN", "quantization": {"NONE": "NONE", "ENC8": "NONE", "INT8": "INT8", "BINARY": "BINARY"}.get(a.arm, "PRODUCT")}
    if a.arm == "ENC8": meta["encoding"] = "INT8"
    if a.arm in ("PRODUCT", "FUSED"):
        meta.update({"pqSubspaces": a.subspaces, "pqClusters": 256, "rerankOversample": 10, "fusedPQ": a.arm == "FUSED"})
    meta.update(json.loads(os.environ.get("META_EXTRA", "{}")))
    phase("index_start"); t = time.perf_counter(); db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps(meta)); create_s = time.perf_counter() - t
    t = time.perf_counter(); db.schema.get_vector_index("Doc", "embedding").build_graph_now(); graph_s = time.perf_counter() - t; phase("index_end")
    if os.environ.get("BUILD_MEM"):   # build-memory phase only: heap in use after a forced GC, with the index built and the database open
        from jpype import JClass
        for _ in range(2): JClass("java.lang.System").gc()
        rt = JClass("java.lang.Runtime").getRuntime(); print(f"\nINFO heap_after_gc_mb {(int(rt.totalMemory()) - int(rt.freeMemory())) / 1048576.0:.1f}", flush=True)
    cnt = db.query("sql", "SELECT count(*) AS c FROM Doc").first().get("c"); assert cnt == a.n, cnt
    if a.q and a.arm in ("PRODUCT", "FUSED"):
        import run_search
        from arcadedb_embedded import to_java_float_array
        run_search.gate_sweep(db, to_java_float_array, np.load(os.path.join(a.q, "q_timed.npy")), np.load(os.path.join(a.q, "gt.npy")), "build", a.arm)
    print(f"\nINFO built meta={json.dumps(meta)} load_s={load_s:.1f} create_index_s={create_s:.1f} build_graph_now_s={graph_s:.1f} count={cnt}", flush=True)
finally:
    db.close()
tot = 0
for root, _, fs in os.walk(a.out):
    for f in sorted(fs):
        sz = os.path.getsize(os.path.join(root, f)); tot += sz; print(f"\nFILES {f} {sz}")
print(f"\nFILES TOTAL {tot}"); print("\nBUILD ok")
if a.bench:
    for k, v in (("create_index_s", create_s), ("build_graph_now_s", graph_s), ("total_index_s", create_s + graph_s), ("load_s", load_s)): print(f"\nRESULT {k} {v:.9g} s")
    print(f"\nRESULT db_bytes {tot} B"); print("\nCHECK ok")
