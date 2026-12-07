#!/usr/bin/env python3
"""REMOVE WHEN: the openj9-ab-laptop study is finished. vec.py: the vc7 workload (../native-spike-20261021/vc7.py, row load: 100k x 128-d random vectors, one INSERT per vector, CREATE INDEX LSM_VECTOR EUCLIDEAN,
1,000 vectorNeighbors searches, k=10) for the JVM wheel, printing `RESULT <figure> <value> <unit> vm=<java.vm.name+version read in the process>` like probe.py, and `CHECK ok vec` after the clock: the first
neighbour distance of 50 queries must be within 20% of the numpy brute-force minimum (squared or plain Euclidean, decided on query 0) and never below it, for >= 90% of them. Figures: vec_load_ms, vec_build_ms (index build), vec_search_ms (1000 searches),
peak_rss_vec_mib. One fresh process per call. Gives the Vector API gap (OpenJ9 on x86_64 is thought to run the Java fallback) a figure."""
import os, shutil, sys, tempfile, time
import numpy as np
import arcadedb_embedded as a
import jpype
T = time.perf_counter
N, DIM, Q, K = 100_000, 128, 1_000, 10
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/openj9-ab/work")); os.makedirs(WORK, exist_ok=True)
d = tempfile.mkdtemp(prefix="vec-", dir=WORK)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
LABEL = "unset"
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit} vm={LABEL}", flush=True)
db = None
try:
    rng = np.random.default_rng(42)
    data = rng.random((N, DIM), dtype=np.float32); queries = rng.random((Q, DIM), dtype=np.float32)
    db = a.create_database(os.path.join(d, "db"))   # starts the JVM (JPype is lazy)
    S = jpype.JClass("java.lang.System"); MX = jpype.JClass("java.lang.management.ManagementFactory")
    LABEL = (str(S.getProperty("java.vm.name")) + "_" + str(S.getProperty("java.vm.version"))).replace(" ", "_")   # read inside the process, before any timing
    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id INTEGER"); db.command("sql", "CREATE PROPERTY V.vec ARRAY_OF_FLOATS")
    t = T()
    for start in range(0, N, 10_000):
        with db.transaction():
            for i in range(start, start + 10_000): db.command("sql", "INSERT INTO V SET id = ?, vec = ?", i, data[i]).close()
    load_s = T() - t
    assert db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"] == N
    t = T(); db.command("sql", f'CREATE INDEX ON V (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}').close(); build_s = T() - t
    db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", queries[0]).to_list()   # untimed first call, as vc7.py
    t = T(); hits = 0
    for q in queries: hits += len(db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", q).to_list())
    search_s = T() - t
    # untimed sanity check against numpy: HNSW is approximate, so the first neighbour distance must not beat the exact minimum and must be within 20% of it for >= 90% of 50 queries
    ok = 0; mode = None
    for qi in range(50):
        r = db.query("sql", f"SELECT vectorNeighbors('V[vec]', ?, {K}) AS r", queries[qi]).to_list()[0]["r"][0]
        got = float(r["distance"] if isinstance(r, dict) else r.get("distance"))
        d2 = float(((data - queries[qi]) ** 2).sum(axis=1).min()); d1 = float(np.sqrt(d2))
        if mode is None: mode = "squared" if abs(got - d2) < abs(got - d1) else "plain"
        want = d2 if mode == "squared" else d1
        ok += (want * (1 - 1e-4) <= got <= want * 1.2)
        if qi == 0: print(f"\nCHK vec_dist0 {got} want_exact {want} ({mode})", flush=True)
    print(f"\nINFO vec rows={hits} top1_distance_within_20pct={ok}/50 mode={mode}", flush=True)
    assert hits == Q and ok >= 45, (hits, ok)
    print("\nINFO jvm_args " + " ".join(str(x) for x in MX.getRuntimeMXBean().getInputArguments()) + " | gc " + ",".join(str(g.getName()) for g in MX.getGarbageCollectorMXBeans()) + " | home " + str(S.getProperty("java.home")), flush=True)
    print("\nCHECK ok vec", flush=True)
    res("vec_load_ms", load_s * 1000, "ms"); res("vec_build_ms", build_s * 1000, "ms"); res("vec_search_ms", search_s * 1000, "ms"); res("peak_rss_vec_mib", vm("VmHWM"), "MiB")
finally:
    try:
        if db is not None: db.close()
    except Exception: pass
    shutil.rmtree(d, ignore_errors=True); sys.stdout.flush()
os._exit(0)
