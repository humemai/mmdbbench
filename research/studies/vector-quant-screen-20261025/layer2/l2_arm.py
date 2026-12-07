#!/usr/bin/env python3
# REMOVE WHEN: the layer-2 timed stage is decided in ../../../DECISIONS.md (README "Layer 2 rule" applied, or the stage cancelled). Built 2026-10-26.
"""l2_arm.py build|query ARM DATADIR DBDIR [--tag TAG]: one ArcadeDB LSM_VECTOR arm through SQL, on WHICHEVER wheel the interpreter has (layer 2 of the vector quantization study).
The same file runs on the NATIVE wheel (`arcadedb`, GraalVM native image, no JVM) and on the JVM wheel (`arcadedb-jvm`): both import as `arcadedb`, so each lives in its own uv project
(layer2/native, layer2/jvm) and run_l2.sh picks the project. UNTIMED: seconds are information only (the timed stage is l2_time.py under run_ab_l2.sh).

ARM  NONE | INT8 | BINARY | PQ<S> (quantization PRODUCT, pqSubspaces S, pqClusters 256; S from the cell: dim/16, dim/8, dim/4)
build  : documents (id LONG, embedding ARRAY_OF_FLOATS) -> CREATE INDEX ... LSM_VECTOR METADATA {dimensions, similarity, quantization[, pqSubspaces, pqClusters]} -> build_graph_now() when the wheel has it
         (else the first vectorNeighbors call builds the graph and its time is reported as graph_first_query_s). Every other setting is the engine default (the README's graph parameters).
         Phases (load, create_index, graph) each report the RSS at their end and the PEAK RSS inside the phase (VmHWM, reset between phases through /proc/self/clear_refs).
query  : FRESH process: open, one warm-up pass, then for each efSearch in EFS (0 = option omitted: the engine's default beam) run every query alone through
           SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10 [, { efSearch: E [, rerank: R] }])))
         with the query vector as a float32 numpy array (what both wheels send in one buffer copy), print one RESULT row per setting (recall@10 and recall@1 against gt.npy), a RESULT mem row (steady-state RSS,
         heap after GC on the JVM wheel), and a RESULT qvec row: the cost of passing the query vector as float32 ndarray / float64 ndarray / Python list (bytes the Python side hands over, measured on the wheel's own encoder).
         `rerank` is probed: the native 26.10.2 engine and the JVM 26.11.1 snapshot may differ; PQ arms sweep RERANKS (default 0,5,10) only where the probe says the option exists.
Env: BENCH_HEAP (JVM wheel only, -Xmx, default 2g), EFS (default 0,20,50,100,200,400), RERANKS (default 0,5,10), NQ (limit the queries, default all in q.npy)."""
import glob, importlib.metadata as md, json, os, re, shutil, sys, time
import numpy as np

mode, arm, data, dbdir = sys.argv[1:5]
tag = sys.argv[sys.argv.index("--tag") + 1] if "--tag" in sys.argv else arm
HEAP = os.environ.get("BENCH_HEAP", "2g")
EFS = [int(x) for x in os.environ.get("EFS", "0,20,50,100,200,400").split(",")]
RERANKS = [int(x) for x in os.environ.get("RERANKS", "0,5,10").split(",") if x != ""]
PQM = re.fullmatch(r"PQ(\d+)", arm)
meta = json.load(open(os.path.join(data, "meta.json"))); dim, N, sim = meta["dim"], meta["n"], meta["similarity"]
import arcadedb as adb

NATIVE = adb._native.enabled()
KIND = "native" if NATIVE else "jvm"
DIST = "arcadedb" if NATIVE else "arcadedb-jvm"
if NATIVE:
    from arcadedb import _build_info
    ENGINE = _build_info.ENGINE_VERSION
else:
    ENGINE = "+".join(sorted(os.path.basename(p)[len("arcadedb-engine-"):-4] for p in glob.glob(os.path.join(os.path.dirname(adb.__file__), "jars", "arcadedb-engine-*.jar"))))


def engine_id():
    """ENGINE, plus (JVM wheel, once the JVM runs) the engine's buildNumber: the 26.11.1-SNAPSHOT jar name alone does not say which commit it is (re-pinned 2026-10-29: must be e353330c5c)."""
    if NATIVE:
        return ENGINE
    import jpype
    if not jpype.isJVMStarted():
        return ENGINE
    return ENGINE + "@" + str(jpype.JClass("com.arcadedb.Constants").getBuildNumber())[:10]


def emit(**kw):
    kw.update(kind=KIND, wheel=md.version(DIST), engine=engine_id(), arm=arm, tag=tag, dataset=meta["dataset"], n=N, dim=dim)
    print("\nRESULT " + json.dumps(kw), flush=True)


def vmstat():
    out = {}
    for l in open("/proc/self/status"):
        if l.startswith(("VmRSS", "VmHWM")): out[l.split(":")[0].lower() + "_mb"] = int(l.split()[1]) // 1024
    return out


def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError:
        return False


def files(d):
    by, buckets = {}, 0
    for root, _, fs in os.walk(d):
        for f in fs:
            e = f.rsplit(".", 1)[-1] if "." in f else "other"; sz = os.path.getsize(os.path.join(root, f))
            by[e] = by.get(e, 0) + sz
            if e == "bucket": buckets += sz
    return by, buckets


def open_kwargs():
    return {} if NATIVE else {"jvm_kwargs": {"heap_size": HEAP}}


def versions():
    return dict(python=sys.version.split()[0], numpy=np.__version__, hwm_reset=reset_hwm())


if mode == "build":
    X = np.load(os.path.join(data, "base.npy"), mmap_mode="r")
    shutil.rmtree(dbdir, ignore_errors=True); os.makedirs(os.path.dirname(dbdir), exist_ok=True)
    quant = "NONE" if arm == "NONE" else "INT8" if arm == "INT8" else "BINARY" if arm == "BINARY" else "PRODUCT"
    md_ = {"dimensions": dim, "similarity": sim, "quantization": quant}
    if quant == "PRODUCT": md_.update({"pqSubspaces": int(PQM.group(1)), "pqClusters": 256})
    ph = {}; reset_hwm(); v0 = vmstat()
    db = adb.create_database(dbdir, **open_kwargs())
    try:
        db.command("sql", "CREATE DOCUMENT TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id LONG"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        def mark(name):
            v = vmstat(); ph[name] = {"rss_end_mb": v["vmrss_mb"], "peak_mb": v["vmhwm_mb"]}; reset_hwm()
        mark("open")
        t = time.perf_counter()
        for s in range(0, N, 20000):
            blk = np.asarray(X[s:s + 20000], dtype=np.float32)
            db.insert_many("Doc", ({"id": s + i, "embedding": blk[i].tolist()} for i in range(len(blk))))
        load_s = time.perf_counter() - t; mark("load")
        t = time.perf_counter(); db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps(md_)); create_s = time.perf_counter() - t; mark("create_index")
        idx = db.schema.get_vector_index("Doc", "embedding"); bgn = getattr(idx, "build_graph_now", None); graph_s = graph_first_q = None
        if bgn is not None:
            t = time.perf_counter(); bgn(); graph_s = time.perf_counter() - t
        else:
            q = np.asarray(X[0], dtype=np.float32); t = time.perf_counter()
            db.query("sql", "SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10)))", q).to_list(); graph_first_q = time.perf_counter() - t
        mark("graph")
        cnt = db.query("sql", "SELECT count(*) AS c FROM Doc").first().get("c"); assert cnt == N, cnt
    finally:
        db.close()
    f, bk = files(dbdir)
    emit(phase="build", metadata=md_, load_s=round(load_s, 2), create_index_s=round(create_s, 2), build_graph_now_s=None if graph_s is None else round(graph_s, 2),
         graph_first_query_s=None if graph_first_q is None else round(graph_first_q, 2), has_build_graph_now=bgn is not None, phases=ph,
         peak_rss_mb=max(p["peak_mb"] for p in ph.values()), db_bytes=sum(f.values()), bucket_bytes=bk, index_bytes=sum(f.values()) - bk, files=f, **versions(), **vmstat())
    print("\nBUILD ok", flush=True)
else:
    Q = np.load(os.path.join(data, "q.npy")); gt = np.load(os.path.join(data, "gt.npy")); nq = min(len(Q), int(os.environ.get("NQ", len(Q))))
    Q32 = np.ascontiguousarray(Q[:nq], dtype=np.float32); Q64 = np.ascontiguousarray(Q[:nq], dtype=np.float64); QL = Q32.tolist()
    gt10 = [set(gt[i, :10].tolist()) for i in range(nq)]; gt1 = [int(gt[i, 0]) for i in range(nq)]
    reset_hwm(); rss0 = vmstat()
    db = adb.open_database(dbdir, **open_kwargs())
    is_pq = arm.startswith("PQ")
    try:
        def sql_for(ef, rr):
            o = []
            if ef: o.append(f"efSearch: {ef}")
            if rr is not None and rr >= 0: o.append(f"rerank: {rr}")
            return f"SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10{', { ' + ', '.join(o) + ' }' if o else ''})))"

        def run(ef, rr=None, form="f32", n=nq):
            sql = sql_for(ef, rr); hit = h1 = rows = 0; t = time.perf_counter()
            for i in range(n):
                arg = Q32[i] if form == "f32" else Q64[i] if form == "f64" else [QL[i]]   # a lone Python list is the POSITIONAL LIST (one value per ?): wrap it to bind it as one parameter
                ids = [int(r["id"]) for r in db.query("sql", sql, arg).to_list()]
                rows += len(ids); hit += len(set(ids) & gt10[i]); h1 += gt1[i] in ids
            return hit / (10.0 * n), h1 / n, rows / n, time.perf_counter() - t

        t = time.perf_counter(); run(0, None, n=min(nq, 50)); warm_s = time.perf_counter() - t; rss_warm = vmstat()   # the first query loads (or builds) the graph
        rr_ok = None
        if is_pq:
            try: db.query("sql", sql_for(100, 10), Q32[0]).to_list(); rr_ok = True
            except Exception as e: rr_ok = False; rr_err = str(e)[:200]
            emit(phase="probe", rerank_option_supported=rr_ok, **({} if rr_ok else {"error": rr_err}))
        run(0, None)    # full warm-up pass
        for ef in EFS:
            for rr in ([None] + (RERANKS if rr_ok else [])):
                rec, r1, avg_rows, s = run(ef, rr)
                emit(phase="query", ef=ef, rerank=-1 if rr is None else rr, recall10=round(rec, 5), recall1=round(r1, 5), avg_rows=round(avg_rows, 2), nq=nq, info_total_s=round(s, 2))
        v = vmstat(); mem = dict(rss_open_mb=rss0["vmrss_mb"], rss_after_first_query_mb=rss_warm["vmrss_mb"], first_query_info_s=round(warm_s, 2), rss_steady_mb=v["vmrss_mb"], peak_after_open_mb=v["vmhwm_mb"])
        if not NATIVE:
            import jpype
            sysc = jpype.JClass("java.lang.System"); sysc.gc(); time.sleep(0.3); sysc.gc(); rt = jpype.JClass("java.lang.Runtime").getRuntime()
            direct = [int(b.getMemoryUsed()) // 1048576 for b in jpype.JClass("java.lang.management.ManagementFactory").getPlatformMXBeans(jpype.JClass("java.lang.management.BufferPoolMXBean")) if str(b.getName()) == "direct"]
            mem.update(heap_used_gc_mb=(int(rt.totalMemory()) - int(rt.freeMemory())) // 1048576, heap_max_mb=int(rt.maxMemory()) // 1048576, direct_mb=direct[0] if direct else -1)
            mem["rss_after_gc_mb"] = vmstat()["vmrss_mb"]
        f, bk = files(dbdir)
        emit(phase="mem", db_bytes=sum(f.values()), bucket_bytes=bk, index_bytes=sum(f.values()) - bk, files=f, **mem)
        # the cost of passing the query vector: the bytes the Python side hands to the engine per call, measured on the wheel's own encoder, and the Python-side conversion time (information)
        qv = {}
        for form in ("f32", "f64", "list"):
            try:
                v0 = {"f32": Q32[0], "f64": Q64[0], "list": [QL[0]]}[form]; rec, r1, avg_rows, s = run(100, None, form, n=min(nq, 200))
                row = dict(recall10=round(rec, 5), recall1=round(r1, 5), loop_info_us_per_query=round(s / min(nq, 200) * 1e6, 1))
                reps = 2000
                if NATIVE:
                    from arcadedb._native.codec import encode_params
                    text, buf, cnt = encode_params((v0,), binary=True); t = time.perf_counter()
                    for _ in range(reps): encode_params((v0,), binary=True)
                    row.update(path="json stub + float32 side buffer" if buf is not None else "JSON number text", json_bytes=len(text.encode()) if isinstance(text, str) else len(text),
                               side_buffer_bytes=0 if buf is None else len(buf), bytes_total=(len(text.encode()) if isinstance(text, str) else len(text)) + (0 if buf is None else len(buf)),
                               encode_info_us=round((time.perf_counter() - t) / reps * 1e6, 2))
                else:
                    from arcadedb.type_conversion import convert_python_to_java
                    a = v0[0] if form == "list" else v0
                    j = convert_python_to_java(a); t = time.perf_counter()
                    for _ in range(reps): convert_python_to_java(a)
                    jc = str(j.getClass().getName()) if hasattr(j, "getClass") else type(j).__name__
                    isf = "[F" in jc or type(j).__name__.startswith("float") or "JFloat" in repr(type(j))
                    row.update(path="java float[] (one buffer copy)" if isf else f"{jc} of boxed numbers ({len(a)} objects)", java_class=jc,
                               bytes_total=4 * dim if isf else 8 * dim, boxed_objects=0 if isf else dim, encode_info_us=round((time.perf_counter() - t) / reps * 1e6, 2))
                qv[form] = row
            except Exception as e:
                qv[form] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
        emit(phase="qvec", ef=100, forms=qv, float32_payload_bytes=4 * dim)
    finally:
        db.close()
    print("\nQUERY ok", flush=True)
