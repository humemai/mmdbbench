#!/usr/bin/env python3
"""arcade_arm.py build|query ARM DATADIR DBDIR [--tag TAG]: one ArcadeDB LSM_VECTOR arm through SQL on the pinned embedded wheel. UNTIMED screen: seconds are information only.

ARM  NONE | INT8 | BINARY | PQ<S> | PQ<S>r<R> (quantization PRODUCT, pqSubspaces S, pqClusters 256, rerankOversample 10 = engine default or R as METADATA; PQ<S>r0 = PQ scores alone; S from the cell: dim/16, dim/8, dim/4)
build  : documents (id LONG, embedding ARRAY_OF_FLOATS) -> CREATE INDEX ... LSM_VECTOR METADATA {dimensions, similarity, quantization[, pqSubspaces]} -> build_graph_now().
         Every other setting is the engine default (maxConnections 32, beamWidth 100, neighborOverflowFactor 1.2, alphaDiversityRelaxation 1.2, addHierarchy false), so the
         jvector harness (JvScreen.java) can use the same values. Prints RESULT {json} with build_s and the files of the database by extension.
query  : FRESH process: open, one warm-up pass, then for each efSearch in EFS (0 = unset: the engine's default beam) run every query alone through
           SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10 [, { efSearch: E }])))
         and print one RESULT {json} per setting with recall@10 against gt.npy; then one RESULT mem row (heap after a forced GC, RSS, VmHWM, direct buffers).
Env: BENCH_HEAP (JVM -Xmx, default 2g), EFS (default 0,20,50,100,200,400), RERANKS (default 0,10)."""
import json, os, re, shutil, sys, time
import numpy as np

mode, arm, data, dbdir = sys.argv[1:5]
tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else arm
HEAP = os.environ.get("BENCH_HEAP", "2g")
EFS = [int(x) for x in os.environ.get("EFS", "0,20,50,100,200,400").split(",")]
PQM = re.fullmatch(r"PQ(\d+)(?:r(\d+))?", arm)   # PQ<S> or PQ<S>r<R>: the pinned wheel (26.10.2.post1) has NO per-query rerank option ('Unknown option rerank') and rejects METADATA rerankOversample
ARM_RERANK = None   # not settable on the pinned wheel (METADATA rerankOversample is rejected too): the wheel's fixed PRODUCT behaviour
meta = json.load(open(os.path.join(data, "meta.json"))); dim, N, sim = meta["dim"], meta["n"], meta["similarity"]
import arcadedb_embedded as adb
import jpype


def emit(**kw):
    kw.update(engine="arcadedb", wheel=adb.__version__, arm=arm, tag=tag, dataset=meta["dataset"], n=N, dim=dim)
    print("\nRESULT " + json.dumps(kw), flush=True)


def vmstat():
    out = {}
    for l in open("/proc/self/status"):
        if l.startswith(("VmRSS", "VmHWM")): out[l.split(":")[0].lower() + "_mb"] = int(l.split()[1]) // 1024
    return out


def files(d):
    by = {}
    for root, _, fs in os.walk(d):
        for f in fs:
            e = f.rsplit(".", 1)[-1] if "." in f else "other"
            by[e] = by.get(e, 0) + os.path.getsize(os.path.join(root, f))
    return by


if mode == "build":
    X = np.load(os.path.join(data, "base.npy"), mmap_mode="r")
    shutil.rmtree(dbdir, ignore_errors=True); os.makedirs(os.path.dirname(dbdir), exist_ok=True)
    quant = "NONE" if arm == "NONE" else "INT8" if arm == "INT8" else "BINARY" if arm == "BINARY" else "PRODUCT"
    md = {"dimensions": dim, "similarity": sim, "quantization": quant}
    if quant == "PRODUCT": md.update({"pqSubspaces": int(PQM.group(1)), "pqClusters": 256})
    db = adb.create_database(dbdir, jvm_kwargs={"heap_size": HEAP})
    try:
        db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id LONG"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        t = time.perf_counter()
        for s in range(0, N, 20000):
            blk = np.asarray(X[s:s + 20000], dtype=np.float32)
            db.insert_many("Doc", ({"id": s + i, "embedding": blk[i].tolist()} for i in range(len(blk))))
        load_s = time.perf_counter() - t
        t = time.perf_counter(); db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps(md)); create_s = time.perf_counter() - t
        t = time.perf_counter(); db.schema.get_vector_index("Doc", "embedding").build_graph_now(); graph_s = time.perf_counter() - t
        cnt = db.query("sql", "SELECT count(*) AS c FROM Doc").first().get("c"); assert cnt == N, cnt
    finally:
        db.close()
    f = files(dbdir)
    emit(phase="build", metadata=md, load_s=round(load_s, 2), create_index_s=round(create_s, 2), build_graph_now_s=round(graph_s, 2), db_bytes=sum(f.values()), files=f, **vmstat())
    print("\nBUILD ok", flush=True)
else:
    Q = np.load(os.path.join(data, "q.npy")); gt = np.load(os.path.join(data, "gt.npy")); nq = len(Q)
    db = adb.open_database(dbdir, jvm_kwargs={"heap_size": HEAP})
    f32 = adb.to_java_float_array
    is_pq = arm.startswith("PQ")
    try:
        def run(ef, rr):
            opts = f", {{ efSearch: {ef} }}" if ef else ""
            sql = f"SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10{opts})))"
            hit = rows = 0; t = time.perf_counter()
            for i in range(nq):
                ids = [int(r["id"]) for r in db.query("sql", sql, f32(Q[i].tolist())).to_list()]
                rows += len(ids); hit += len(set(ids) & set(gt[i].tolist()))
            return hit / (10.0 * nq), rows / nq, time.perf_counter() - t
        run(0, None)    # warm-up (first query builds / loads the graph)
        for ef in EFS:
            rec, avg_rows, s = run(ef, None)
            emit(phase="query", ef=ef, rerank=ARM_RERANK, recall10=round(rec, 5), avg_rows=round(avg_rows, 2), nq=nq, info_total_s=round(s, 2))
        sysc = jpype.JClass("java.lang.System"); sysc.gc(); time.sleep(0.3); sysc.gc()
        rt = jpype.JClass("java.lang.Runtime").getRuntime()
        direct = [int(b.getMemoryUsed()) // 1048576 for b in jpype.JClass("java.lang.management.ManagementFactory").getPlatformMXBeans(jpype.JClass("java.lang.management.BufferPoolMXBean")) if str(b.getName()) == "direct"]
        emit(phase="mem", heap_used_gc_mb=(int(rt.totalMemory()) - int(rt.freeMemory())) // 1048576, heap_max_mb=int(rt.maxMemory()) // 1048576, direct_mb=direct[0] if direct else -1, db_bytes=sum(files(dbdir).values()), files=files(dbdir), **vmstat())
    finally:
        db.close()
    print("\nQUERY ok", flush=True)
