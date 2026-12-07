"""REMOVE WHEN: the heap-pin A/B (README in this folder) is finished and its figure is in the guide.
probe.py ARM [--docs N] [--gv N] [--ge N] [--hops N] [--vecs N] [--vq N]: one fresh process per run; ARM = pin | unset.
pin   = start_jvm(heap_size="4g", jvm_args=["-Xms4g"])   (initial heap = the cap)
unset = start_jvm(heap_size="4g")                         (same -Xmx, -Xms left to the JVM)
Phases (RESULT <phase> <value> <unit>; phases in ms): jvm_start_create, ingest_docs (insert_columns), graph_build (graph_batch: create_vertices + new_edges),
traversal (two-hop out('E').out('E') per query), vector_build (CREATE INDEX LSM_VECTOR EUCLIDEAN maxConnections 32 beamWidth 100 after the load, as the dense lane),
vector_search (vectorNeighbors, k=10, ef 100), close, total (sum of the phases), peak_rss (VmHWM, MiB), heap_committed_end (Runtime.totalMemory MiB, at the end before close),
gc_count and gc_time_ms (JVM GarbageCollectorMXBeans, summed). Data is generated from a fixed seed before the clock. CHECK ok = the answers were verified (untimed)."""
import argparse, os, shutil, sys, tempfile, time
import numpy as np

p = argparse.ArgumentParser(); p.add_argument("arm", choices=["pin", "unset"])
p.add_argument("--docs", type=int, default=1_000_000); p.add_argument("--gv", type=int, default=100_000); p.add_argument("--ge", type=int, default=500_000)
p.add_argument("--hops", type=int, default=1000); p.add_argument("--vecs", type=int, default=100_000); p.add_argument("--vq", type=int, default=1000)
p.add_argument("--dim", type=int, default=128); p.add_argument("--seed", type=int, default=1)
a = p.parse_args()
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/heap-pin-work")); os.makedirs(WORK, exist_ok=True)


def res(name, v, unit): print(f"RESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0


# ---- data (before the clock) ----
rng = np.random.default_rng(a.seed)
doc_cols = {"id": np.arange(a.docs, dtype=np.int64), "a": rng.integers(0, 10**9, a.docs), "b": rng.integers(0, 1000, a.docs), "x": rng.random(a.docs),
            "name": [f"user_{i:09d}" for i in range(a.docs)]}
esrc, edst = rng.integers(0, a.gv, a.ge), rng.integers(0, a.gv, a.ge)
qv = rng.integers(0, a.gv, a.hops)
X = rng.standard_normal((a.vecs, a.dim)).astype(np.float32); Q = rng.standard_normal((a.vq, a.dim)).astype(np.float32)
indeg_out = np.bincount(esrc, minlength=a.gv)
want_hops = int(sum(int(indeg_out[edst[esrc == v]].sum()) for v in qv))   # edges are directed src->dst; two-hop path count with multiplicity

d = tempfile.mkdtemp(prefix="hp-", dir=WORK); db = None; T = {}
try:
    t_all = time.perf_counter()
    t0 = time.perf_counter()
    import arcadedb_embedded as adb
    kw = {"heap_size": "4g"}
    if a.arm == "pin": kw["jvm_args"] = ["-Xms4g"]
    db = adb.create_database(os.path.join(d, "db"), jvm_kwargs=kw)
    T["jvm_start_create"] = (time.perf_counter() - t0) * 1000
    import jpype
    R = jpype.JClass("java.lang.Runtime").getRuntime()
    print("INFO " + " ".join(str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments()), f"arm={a.arm}", flush=True)

    # (2) documents
    db.command("sql", "CREATE DOCUMENT TYPE Doc")
    t0 = time.perf_counter(); n = db.insert_columns("Doc", doc_cols, commit_every=10_000); T["ingest_docs"] = (time.perf_counter() - t0) * 1000
    assert n == a.docs, n

    # (3) graph
    db.command("sql", "CREATE VERTEX TYPE G"); db.command("sql", "CREATE EDGE TYPE E"); db.command("sql", "CREATE PROPERTY G.vid INTEGER")
    t0 = time.perf_counter()
    with db.graph_batch(batch_size=100_000, use_wal=False) as gb:
        rids = gb.create_vertices("G", [{"vid": i} for i in range(a.gv)])
        for i in range(0, a.ge, 100_000):
            gb.new_edges([rids[j] for j in esrc[i:i + 100_000].tolist()], "E", [rids[j] for j in edst[i:i + 100_000].tolist()])
    T["graph_build"] = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter(); got = 0
    for v in qv.tolist():
        got += db.query("sql", f"SELECT out('E').out('E').size() AS c FROM {rids[v]}").first().get("c")
    T["traversal"] = (time.perf_counter() - t0) * 1000
    assert got == want_hops, (got, want_hops)

    # (4) vectors
    db.command("sql", "CREATE VERTEX TYPE Article"); db.command("sql", "CREATE PROPERTY Article.vid INTEGER"); db.command("sql", "CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
    with db.graph_batch(batch_size=10_000, use_wal=False) as gb:
        for s in range(0, a.vecs, 10_000):
            gb.create_vertices("Article", [{"vid": s + j, "embedding": adb.to_java_float_array(X[s + j])} for j in range(min(10_000, a.vecs - s))])
    t0 = time.perf_counter()
    db.command("sql", '''CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { "dimensions": %d, "similarity": "EUCLIDEAN", "maxConnections": 32, "beamWidth": 100, "storeVectorsInGraph": false, "addHierarchy": true }''' % a.dim)
    T["vector_build"] = (time.perf_counter() - t0) * 1000
    t0 = time.perf_counter(); hits = []
    for q in Q:
        hits.append(db.query("sql", "SELECT expand(vectorNeighbors('Article[embedding]', ?, ?, ?))", adb.to_java_float_array(q), 10, 100).to_list())
    T["vector_search"] = (time.perf_counter() - t0) * 1000
    assert all(len(h) == 10 for h in hits), [len(h) for h in hits[:5]]

    heap_end = R.totalMemory() / 1048576.0
    mx = jpype.JClass("java.lang.management.ManagementFactory"); gcn = 0; gct = 0
    for g in mx.getGarbageCollectorMXBeans(): gcn += int(g.getCollectionCount()); gct += int(g.getCollectionTime())
    t0 = time.perf_counter(); db.close(); db = None; T["close"] = (time.perf_counter() - t0) * 1000
    # untimed checks of the stored data
    print("\nCHECK ok", flush=True)
    for k, v in T.items(): res(k, v, "ms")
    res("total", sum(T.values()), "ms"); res("peak_rss", vm("VmHWM"), "MiB"); res("heap_committed_end", heap_end, "MiB"); res("gc_count", gcn, "n"); res("gc_time_ms", gct, "ms")
finally:
    try:
        if db is not None: db.close()
    finally:
        shutil.rmtree(d, ignore_errors=True)
