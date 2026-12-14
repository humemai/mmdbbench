#!/usr/bin/env python3
"""py_arm.py build|query ARM DATADIR DBDIR --rep a|b: one ArcadeDB LSM_VECTOR arm through Python and SQL, on whichever released wheel the interpreter has
(the Python layer of the quantization screen, humemai/mmdbbench#106). Recall and counters in CI; the seconds in the rows (build, open, warm-up, query_s) are read only by timing_report.py on the benchmark host.

The two released builds both import as `arcadedb`: `arcadedb` (native, no JVM) and `arcadedb-jvm` (JVM); they cannot share one environment, so run_cell.sh starts this
file under `uv run --with arcadedb==V` or `--with arcadedb-jvm==V`. The same file runs on both.

ARM    NONE | INT8 | BINARY | PQ<S> (quantization PRODUCT, pqSubspaces S, pqClusters 256). NVQ and BQ have no SQL surface (the engine takes NONE, INT8, BINARY, PRODUCT): they exist only in the Java layer.
build  : documents (id LONG, embedding ARRAY_OF_FLOATS) -> CREATE INDEX ... LSM_VECTOR METADATA {...} -> build_graph_now(). Every other setting is the engine default.
query  : a FRESH process (reopen): one warm-up pass, then every (efSearch, rerank) setting, each query alone through
           SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, 10 [, { efSearch: E, rerank: R }])))
         and one RESULT row per setting with the per-query hit counts, then a RESULT mem row.
Env: BENCH_HEAP (JVM wheel -Xmx, default 4g), QS_EFS (default 0,20,50,100,200,400; 0 = option omitted), QS_RERANKS (default d,0,5,10; d = option omitted),
QS_FAULT=aa (replica b answers the NEXT query's question: a deliberate fault, the A/A arm must then say INVALID)."""

import argparse
import glob
import importlib.metadata as md
import json
import os
import re
import shutil
import sys
import time

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["build", "query"])
ap.add_argument("arm")
ap.add_argument("data")
ap.add_argument("db")
ap.add_argument("--rep", default="a", choices=["a", "b"])
args = ap.parse_args()
arm, data, dbdir, rep = args.arm, args.data, args.db, args.rep
HEAP = os.environ.get("BENCH_HEAP", "4g")
EFS = [int(x) for x in os.environ.get("QS_EFS", "0,20,50,100,200,400").split(",")]
RERANKS = [-1 if x == "d" else int(x) for x in os.environ.get("QS_RERANKS", "d,0,5,10").split(",")]
K = 10
meta = json.load(open(os.path.join(data, "meta.json")))
dim, N, sim = meta["dim"], meta["n"], meta["similarity"]
import arcadedb as adb  # noqa: E402

NATIVE = adb._native.enabled()
KIND = "native" if NATIVE else "jvm"
DIST = "arcadedb" if NATIVE else "arcadedb-jvm"


def engine_version():
    if NATIVE:
        from arcadedb import _build_info

        return str(_build_info.ENGINE_VERSION)
    jars = glob.glob(os.path.join(os.path.dirname(adb.__file__), "jars", "arcadedb-engine-*.jar"))
    return "+".join(sorted(os.path.basename(p)[len("arcadedb-engine-") : -4] for p in jars))


def emit(phase, **kw):
    row = dict(
        layer="python",
        kind=KIND,
        wheel=md.version(DIST),
        engine=engine_version(),
        arm=arm,
        rep=rep,
        phase=phase,
        dataset=meta["dataset"],
        n=N,
        dim=dim,
    )
    row.update(kw)
    print("\nRESULT " + json.dumps(row), flush=True)


def vmstat():
    out = {}
    for line in open("/proc/self/status"):
        if line.startswith(("VmRSS", "VmHWM")):
            out[line.split(":")[0].lower() + "_mb"] = int(line.split()[1]) // 1024
    return out


def files(d):
    by = {}
    for root, _, fs in os.walk(d):
        for f in fs:
            e = f.rsplit(".", 1)[-1] if "." in f else "other"
            by[e] = by.get(e, 0) + os.path.getsize(os.path.join(root, f))
    return by


def metadata():
    if arm in ("NONE", "INT8", "BINARY"):
        return {"dimensions": dim, "similarity": sim, "quantization": arm}
    m = re.fullmatch(r"PQ(\d+)", arm)
    if not m:
        sys.exit(f"unknown arm {arm}")
    return {
        "dimensions": dim,
        "similarity": sim,
        "quantization": "PRODUCT",
        "pqSubspaces": int(m.group(1)),
        "pqClusters": 256,
    }


def open_kwargs():
    return {} if NATIVE else {"jvm_kwargs": {"heap_size": HEAP}}


if args.mode == "build":
    X = np.load(os.path.join(data, "base.npy"), mmap_mode="r")
    assert X.shape == (N, dim), (X.shape, N, dim)
    shutil.rmtree(dbdir, ignore_errors=True)
    os.makedirs(os.path.dirname(dbdir), exist_ok=True)
    md_ = metadata()
    db = adb.create_database(dbdir, **open_kwargs())
    try:
        db.command("sql", "CREATE DOCUMENT TYPE Doc")
        db.command("sql", "CREATE PROPERTY Doc.id LONG")
        db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        t = time.perf_counter()
        for s in range(0, N, 10000):
            blk = np.asarray(X[s : s + 10000], dtype=np.float32)
            db.insert_many("Doc", ({"id": s + i, "embedding": blk[i].tolist()} for i in range(len(blk))))
        load_s = time.perf_counter() - t
        t = time.perf_counter()
        db.command("sql", "CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA " + json.dumps(md_))
        create_s = time.perf_counter() - t
        t = time.perf_counter()
        db.schema.get_vector_index("Doc", "embedding").build_graph_now()
        graph_s = time.perf_counter() - t
        cnt = db.query("sql", "SELECT count(*) AS c FROM Doc").first().get("c")
        assert cnt == N, cnt
    finally:
        db.close()
    f = files(dbdir)
    emit(
        "build",
        metadata=json.dumps(md_),
        load_s=round(load_s, 2),
        create_index_s=round(create_s, 2),
        graph_s=round(graph_s, 2),
    )
    emit("buildfiles", db_bytes=sum(f.values()), files=f, **vmstat())
    print("BUILD ok", flush=True)
else:
    Q = np.load(os.path.join(data, "q.npy"))
    gt = np.load(os.path.join(data, "gt.npy"))
    nq = len(Q)
    fault = os.environ.get("QS_FAULT") == "aa" and rep == "b"
    t_open = time.perf_counter()
    db = adb.open_database(dbdir, **open_kwargs())
    open_s = time.perf_counter() - t_open
    to_vec = np.ascontiguousarray if NATIVE else (lambda v: adb.to_java_float_array(v.tolist()))
    quantized = arm != "NONE"

    def run(ef, rr):
        opts = []
        if ef:
            opts.append(f"efSearch: {ef}")
        if rr >= 0:
            opts.append(f"rerank: {rr}")
        o = (", { " + ", ".join(opts) + " }") if opts else ""
        sql = f"SELECT id FROM (SELECT expand(vectorNeighbors('Doc[embedding]', ?, {K}{o})))"
        hits = []
        for i in range(nq):
            w = (i + 1) % nq if fault else i
            ids = {int(r["id"]) for r in db.query("sql", sql, to_vec(Q[w])).to_list()}
            hits.append(len(ids & set(gt[i].tolist())))
        return hits

    try:
        emit("engine", pin=md.version(DIST))
        t_warm = time.perf_counter()
        run(0, -1)  # warm-up: the first query loads the graph
        emit(
            "reopen", open_s=round(open_s, 3), warmup_s=round(time.perf_counter() - t_warm, 3), nq=nq
        )  # timed kit (#106): seconds, never recall
        for ef in EFS:
            for rr in RERANKS if quantized else [-1]:
                t_q = time.perf_counter()
                hits = run(ef, rr)
                query_s = round(time.perf_counter() - t_q, 3)
                emit(
                    "query",
                    query_s=query_s,
                    ef=ef,
                    rerank="default" if rr < 0 else str(rr),
                    recall10=round(sum(hits) / (K * nq), 5),
                    nq=nq,
                    hits=hits,
                )
        extra = {}
        if not NATIVE:
            import jpype

            jsys = jpype.JClass("java.lang.System")
            jsys.gc()
            time.sleep(0.3)
            jsys.gc()
            rt = jpype.JClass("java.lang.Runtime").getRuntime()
            extra["heap_used_gc_mb"] = (int(rt.totalMemory()) - int(rt.freeMemory())) // 1048576
        f = files(dbdir)
        emit("mem", db_bytes=sum(f.values()), files=f, **extra, **vmstat())
    finally:
        db.close()
    print("QUERY ok", flush=True)
