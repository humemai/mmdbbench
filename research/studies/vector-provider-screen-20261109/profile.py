#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its verdict is folded into research/native-vs-jvm-ingest-index-split-20261109.txt's follow-up note (DECISIONS #300).
profile.py: ONE fresh process = ONE cell of the vector-provider screen. UNTIMED SCREEN: the seconds it prints are inputs of a decision rule, not a speed claim.
usage: python -I profile.py --tree DIR --wheel native|jvm --arm ARM --dim D --n N --rep R --gt FILE.npz --db NEWDIR --out FILE.json [--smoke]
       python -I profile.py --make-gt --dim D --n N --out FILE.npz       (the exact top-10 answer of the 200 queries, computed once per (dim, n); no wheel is loaded)
       python -I profile.py --selfcheck                                  (pure functions of the data generator and of the scorer helpers; no wheel is loaded)
Arms (the ARCADEDB_VECTOR_PROVIDER / ARCADEDB_JVM_ARGS values are set by run.sh; this script only checks and records them):
  N-dflt    native wheel, ARCADEDB_VECTOR_PROVIDER unset: the wheel's own default (jvector Highway kernels through libjvector-<arch>.so when it sits next to the engine library)
  N-scalar  native wheel, ARCADEDB_VECTOR_PROVIDER=default (jvector's scalar provider)
  N-panama  native wheel, ARCADEDB_VECTOR_PROVIDER=panama (jvector's Panama Vector API provider); only when diag() reports the jdk.incubator.vector module
  J-dflt    JVM wheel, no provider setting (jvector's own lookup: Panama when jdk.incubator.vector is readable)
  J-scalar  JVM wheel, ARCADEDB_JVM_ARGS carries -Djvector.vectorization_provider=default (control)
The data are pure functions of the row number (blocks of 10,000 rows, one RNG stream per block); the shape and the calls are those of benchmarks/experiments/l3d_dense.py ArcadeEmbedded.build():
vertex type Article (vid INTEGER, embedding ARRAY_OF_FLOATS), CREATE INDEX ON Article (vid) UNIQUE_HASH, one graph_batch(batch_size=10000, commit_every=10000, use_wal=True) with 10,000 rows per create_vertices call,
then CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA {dimensions, similarity EUCLIDEAN, maxConnections 32, beamWidth 100, storeVectorsInGraph false, addHierarchy true}, no quantization key, no graphBuildCacheSize
(the engine's own default). Then the 200 queries of the lane's search statement (k 10, ef 100) and the recall against the exact answer."""
import argparse
import json
import os
import sys
import time

sys.dont_write_bytecode = True   # the wheel trees are pinned inputs of other studies: never write .pyc into them
import numpy as np  # noqa: E402

PC = time.perf_counter
SEED = 20261109
NQ = 200
K = 10
EF_SEARCH = 100
EF_CONSTRUCTION = 100
M = 32
BATCH = 10_000
NCENT = 256
ARMS = {
    "N-dflt": ("native", None),
    "N-scalar": ("native", "default"),
    "N-panama": ("native", "panama"),
    "J-dflt": ("jvm", None),
    "J-scalar": ("jvm", "default"),
}
# the class name (substring) jvector's provider has to have for the arm to count as what its name says
EXPECT_CLASS = {"N-dflt": "NativeVectorizationProvider", "N-scalar": "DefaultVectorizationProvider", "N-panama": "PanamaVectorizationProvider",
                "J-dflt": "PanamaVectorizationProvider", "J-scalar": "DefaultVectorizationProvider"}
SEARCH_SQL = "SELECT vid FROM (SELECT expand(vectorNeighbors(?, ?, ?, ?))) ORDER BY distance"


# ---------------------------------------------------------------- data: pure functions of the row number
_CENT = {}


def centers(dim):
    c = _CENT.get(dim)
    if c is None:
        rng = np.random.default_rng([SEED, dim, 1])
        c = _CENT[dim] = (rng.standard_normal((NCENT, dim)) * 3.0).astype(np.float32)
    return c


def block(dim, b):
    rng = np.random.default_rng([SEED, dim, 2, b])
    assign = rng.integers(0, NCENT, size=BATCH)
    noise = rng.standard_normal((BATCH, dim), dtype=np.float32)
    return centers(dim)[assign] + noise


def rows(dim, start, count):
    out = np.empty((count, dim), np.float32)
    pos = 0
    while pos < count:
        b, off = divmod(start + pos, BATCH)
        take = min(count - pos, BATCH - off)
        out[pos:pos + take] = block(dim, b)[off:off + take]
        pos += take
    return out


def queries(dim):
    rng = np.random.default_rng([SEED, dim, 3])
    assign = rng.integers(0, NCENT, size=NQ)
    return centers(dim)[assign] + rng.standard_normal((NQ, dim), dtype=np.float32)


def exact_gt(dim, n):
    """Exact top-K ids (and squared distances) of the NQ queries over rows 0..n-1, float64, block by block."""
    q = queries(dim).astype(np.float64)
    qn = (q * q).sum(1)
    best_d = np.full((NQ, K), np.inf)
    best_i = np.full((NQ, K), -1, np.int64)
    for s in range(0, n, BATCH):
        c = min(BATCH, n - s)
        x = rows(dim, s, c).astype(np.float64)
        d = (x * x).sum(1)[None, :] - 2.0 * (q @ x.T) + qn[:, None]
        ids = np.broadcast_to(np.arange(s, s + c, dtype=np.int64), (NQ, c))
        cand_d = np.concatenate([best_d, d], axis=1)
        cand_i = np.concatenate([best_i, ids], axis=1)
        sel = np.argpartition(cand_d, K - 1, axis=1)[:, :K]
        best_d = np.take_along_axis(cand_d, sel, 1)
        best_i = np.take_along_axis(cand_i, sel, 1)
    order = np.argsort(best_d, axis=1, kind="stable")
    return np.take_along_axis(best_i, order, 1), np.take_along_axis(best_d, order, 1)


def recall_at_k(found, gt_ids):
    """Mean over the queries of |found ∩ exact| / K; found is a list of id lists."""
    if len(found) != len(gt_ids):
        raise ValueError("found and exact answers differ in length")
    return sum(len(set(int(v) for v in f) & set(int(v) for v in g)) / float(K) for f, g in zip(found, gt_ids)) / len(gt_ids)


def make_gt(dim, n, out):
    ids, dists = exact_gt(dim, n)
    meta = json.dumps({"seed": SEED, "dim": dim, "n": n, "nq": NQ, "k": K, "batch": BATCH, "ncent": NCENT})
    tmp = out + ".tmp.npz"
    np.savez(tmp, ids=ids, dists=dists, queries=queries(dim), meta=np.array(meta))
    os.replace(tmp, out)
    print(f"gt written: {out} dim {dim} n {n}")


def selfcheck():
    # 1. rows are a pure function of the row number, whatever the slicing (inside a block, across a block boundary, from a later block)
    a = rows(8, 0, 25_000)
    assert np.array_equal(a[5:8], rows(8, 5, 3))
    assert np.array_equal(a[9_998:10_003], rows(8, 9_998, 5))
    assert np.array_equal(a[19_990:20_010], rows(8, 19_990, 20))
    assert a.dtype == np.float32 and a.shape == (25_000, 8)
    assert np.array_equal(queries(8), queries(8)) and queries(8).shape == (NQ, 8)
    assert not np.array_equal(rows(8, 0, 10), rows(9, 0, 10)[:, :8])
    # 2. the exact answer equals a naive full sort over all distances (dim 8, n 25,000: three blocks, the last one partial)
    ids, dists = exact_gt(8, 25_000)
    x = a.astype(np.float64)
    q = queries(8).astype(np.float64)
    full = ((q[:, None, :] - x[None, :, :]) ** 2).sum(2)
    naive = np.argsort(full, axis=1, kind="stable")[:, :K]
    assert np.array_equal(np.sort(ids, axis=1), np.sort(naive, axis=1)), "exact_gt differs from the naive answer"
    assert np.all(np.diff(dists, axis=1) >= -1e-9)
    # 3. recall helper
    assert recall_at_k([list(range(10))], [list(range(10))]) == 1.0
    assert abs(recall_at_k([[0, 1, 2, 3, 4, 5, 6, 7, 8, 99]], [list(range(10))]) - 0.9) < 1e-12
    assert recall_at_k([[]], [list(range(10))]) == 0.0
    # 4. the arm tables agree
    assert set(ARMS) == set(EXPECT_CLASS)
    for arm, (wheel, prov) in ARMS.items():
        assert wheel in ("native", "jvm") and prov in (None, "default", "panama")
    print("selfcheck ok")


# ---------------------------------------------------------------- cell
def vm(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0
    return None


def write_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def native_facts(L):
    d = L.diag()
    if not d.get("ok", False):
        raise RuntimeError(f"diag() failed: {d}")
    return {"vector_module": d.get("vector_module"), "provider": d.get("provider"), "util_support": d.get("util_support"), "isa": d.get("isa"),
            "runtime_cpus": d.get("cpus"), "max_heap": d.get("max_heap"), "java": d.get("java")}


def jvm_facts():
    import jpype
    jc = jpype.JClass
    out = {"java": str(jc("java.lang.Runtime").version().toString()), "runtime_cpus": int(jc("java.lang.Runtime").getRuntime().availableProcessors()),
           "max_heap": int(jc("java.lang.Runtime").getRuntime().maxMemory()),
           "vector_module": bool(jc("java.lang.ModuleLayer").boot().findModule("jdk.incubator.vector").isPresent()),
           "sysprop_provider": None}
    sp = jc("java.lang.System").getProperty("jvector.vectorization_provider")
    out["sysprop_provider"] = None if sp is None else str(sp)
    # through the engine, as the image's diag() does: jvector picks its provider once per process
    vp = jc("com.arcadedb.utility.VectorApiSupport").jvectorProvider()
    out["provider"] = str(vp.getClass().getName())
    out["util_support"] = str(vp.getVectorUtilSupport().getClass().getName())
    out["isa"] = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree")
    ap.add_argument("--wheel", choices=("native", "jvm"))
    ap.add_argument("--arm", choices=sorted(ARMS))
    ap.add_argument("--dim", type=int)
    ap.add_argument("--n", type=int)
    ap.add_argument("--rep", type=int, default=1)
    ap.add_argument("--gt")
    ap.add_argument("--db")
    ap.add_argument("--out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--make-gt", action="store_true")
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args()
    if args.selfcheck:
        selfcheck()
        return
    if args.make_gt:
        if not (args.dim and args.n and args.out):
            sys.exit("profile.py: --make-gt needs --dim, --n, --out")
        make_gt(args.dim, args.n, args.out)
        return
    for k in ("tree", "wheel", "arm", "dim", "n", "gt", "db", "out"):
        if getattr(args, k) is None:
            sys.exit(f"profile.py: --{k} is required for a cell")
    wheel, want = ARMS[args.arm]
    if wheel != args.wheel:
        sys.exit(f"profile.py: arm {args.arm} is a {wheel} arm, not {args.wheel}")
    dim, n = args.dim, args.n
    info = {"status": "RUNNING", "arm": args.arm, "wheel": wheel, "dim": dim, "n": n, "rep": args.rep, "smoke": bool(args.smoke), "provider_requested": want,
            "env_vector_provider_at_start": os.environ.get("ARCADEDB_VECTOR_PROVIDER"), "env_jvm_args": os.environ.get("ARCADEDB_JVM_ARGS"),
            "env_isolate_args": os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS"), "python": sys.version.split()[0], "numpy": np.__version__,
            "cpus": len(os.sched_getaffinity(0)), "problems": [], "nq": NQ, "k": K}
    write_json(args.out, info)   # a cell that the wrapper's timeout kills leaves this RUNNING record, which score.py reads as CENSORED
    sys.path.insert(0, os.path.abspath(args.tree))
    import arcadedb as a
    tree = os.path.abspath(args.tree)
    info["tree_ok"] = os.path.abspath(a.__file__).startswith(tree + os.sep)
    info["backend"] = a.__backend__
    info["version"] = a.__version__
    if a.__backend__ != wheel or not info["tree_ok"]:
        info["status"] = "FAILED"
        info["problems"].append(f"wrong wheel: backend {a.__backend__}, file {a.__file__}")
        write_json(args.out, info)
        os._exit(3)
    # the exact answer, made once per (dim, n) by run.sh; the queries are regenerated here and must be the stored ones
    z = np.load(args.gt)
    meta = json.loads(str(z["meta"]))
    if (meta["dim"], meta["n"], meta["seed"], meta["nq"], meta["k"]) != (dim, n, SEED, NQ, K) or not np.array_equal(z["queries"], queries(dim)):
        info["status"] = "FAILED"
        info["problems"].append(f"the stored exact answer {args.gt} does not belong to this cell: {meta}")
        write_json(args.out, info)
        os._exit(3)
    gt_ids = z["ids"]
    qs = queries(dim)

    L = None
    facts0 = None
    try:
        if wheel == "native":
            from arcadedb._native import lib as L
            facts0 = native_facts(L)          # before any database: also proves that jvector accepts the requested provider
            info["facts_before"] = facts0
            if args.arm == "N-panama" and not facts0.get("vector_module"):
                info["status"] = "SKIPPED_NO_MODULE"
                write_json(args.out, info)
                os._exit(0)
    except BaseException as e:   # the provider refused (jvector throws for a provider it cannot load), or the library did not load
        info["status"] = "PROVIDER_REFUSED"
        info["problems"].append(f"{type(e).__name__}: {e}")
        write_json(args.out, info)
        os._exit(0 if args.arm == "N-panama" else 3)
    info["env_vector_provider_effective"] = os.environ.get("ARCADEDB_VECTOR_PROVIDER")   # the glue sets it on os.environ when it loads the library
    failed = None
    db = None
    try:
        db = a.create_database(args.db)
        db.command("sql", "CREATE VERTEX TYPE Article")
        db.command("sql", "CREATE PROPERTY Article.vid INTEGER")
        db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
        t0 = PC()
        db.command("sql", "CREATE INDEX ON Article (vid) UNIQUE_HASH")
        with db.graph_batch(batch_size=BATCH, commit_every=BATCH, use_wal=True) as gb:
            for s0 in range(0, n, BATCH):
                c = min(BATCH, n - s0)
                mat = rows(dim, s0, c)
                gb.create_vertices("Article", [{"vid": s0 + j, "embedding": a.to_java_float_array(mat[j])} for j in range(c)])
        info["ingest_s"] = round(PC() - t0, 2)
        t1 = PC()
        db.command("sql", f'''CREATE INDEX ON Article (embedding) LSM_VECTOR
                   METADATA {{ "dimensions": {dim}, "similarity": "EUCLIDEAN",
                   "maxConnections": {M}, "beamWidth": {EF_CONSTRUCTION},
                   "storeVectorsInGraph": false, "addHierarchy": true }}''')
        info["index_s"] = round(PC() - t1, 2)
        info["rss_hwm_after_build_mib"] = vm("VmHWM")
        facts = native_facts(L) if wheel == "native" else jvm_facts()
        info["facts_after"] = facts
        found = []
        t2 = PC()
        for q in qs:
            rs = db.query("sql", SEARCH_SQL, "Article[embedding]", a.to_java_float_array(q), K, EF_SEARCH).to_list()
            found.append([int(r["vid"]) for r in rs])
        info["query_s"] = round(PC() - t2, 2)
        info["recall"] = round(recall_at_k(found, gt_ids), 5)
        info["short_answers"] = sum(1 for f in found if len(f) < K)
        info["provider_class"] = facts.get("provider")
        info["util_support"] = facts.get("util_support")
        info["isa"] = facts.get("isa")
        info["vector_module"] = facts.get("vector_module")
        info["runtime_cpus"] = facts.get("runtime_cpus")
        info["java"] = facts.get("java")
        info["sysprop_provider"] = facts.get("sysprop_provider")
        mh = facts.get("max_heap")
        corpus = n * dim * 4
        info["graph_cache"] = {"configured": "unset: the engine default graphBuildCacheSize=0 (auto)", "max_heap_percent": "unset: the engine default 25",
                               "corpus_bytes": corpus, "max_heap_bytes": mh, "whole_corpus_fits_25pct_of_heap": (corpus <= 0.25 * mh) if mh else None,
                               "note": "derived from the engine's documented auto policy (l3d_dense.effective_build_cache); the engine does not report the value it chose"}
        want_cls = EXPECT_CLASS[args.arm]
        if not facts.get("provider") or want_cls not in facts["provider"]:
            info["problems"].append(f"provider {facts.get('provider')} is not the {want_cls} that arm {args.arm} stands for")
            info["wrong_provider"] = True
        if wheel == "native" and facts0 and facts0.get("provider") != facts.get("provider"):
            info["problems"].append(f"the provider changed during the cell: {facts0.get('provider')} then {facts.get('provider')}")
            info["wrong_provider"] = True
    except BaseException as e:
        failed = f"{type(e).__name__}: {e}"
        info["problems"].append("cell failed: " + failed)
    info["rss_hwm_end_mib"] = vm("VmHWM")
    info["rss_end_mib"] = vm("VmRSS")
    info["status"] = "FAILED" if failed else ("WRONG_PROVIDER" if info.get("wrong_provider") else "OK")
    write_json(args.out, info)
    sys.stdout.flush()
    if db is not None:
        try:
            db.close()
        except BaseException as e:  # nosec B110 - the result file is written
            print("close failed:", e)
    os._exit(0 if info["status"] == "OK" else 3)


main()
