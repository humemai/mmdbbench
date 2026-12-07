#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. COPY of ../vectorapi-native-ab-laptop-20261031/vec.py owned by THIS study: the workload, sizes, seed and CHECK rules are identical at the defaults (VEC_SEED unset = 0, OPT_TEARDOWN unset); additions: arms of this study (A C O P G Z Highway/native, Q Vector API/panama, I = the PGO-instrumented image), env VEC_SEED (PGO training: shifts the generator seed of vec768/vec1536 and moves vec128 to other SIFT train rows (VEC_SEED x 10,000 offset) and other query rows (x 100)), env OPT_TEARDOWN=1 (tear the isolate down before exit: the instrumented image writes default.iprof then). Original text: vec.py UNIT ARM: ONE fresh process, one vector unit, on the native wheel tree on PYTHONPATH with ARCADEDB_NATIVE_LIB = the arm's libarcadedb.so image and
ARCADEDB_VECTOR_PROVIDER = the arm's provider (run_one.sh). Copy of vector-wheels-ab-laptop-20261026/vec.py (same workload, same seed, same CHECK rules) with the arms of THIS study:
  A = H0 (shipped image, Highway provider)  B = P1 (GraalVM master, Vector API on, compatibility, Panama provider)  C = P3 (same, x86-64-v3)  D = H1 (master, Vector API off, Highway)  Z = H0 again (A/A).
Prints `RESULT <figure> <value> <unit>` lines, `INFO ...`, and `CHECK ok <UNIT>` only when every count / stored record / hit count is right AND the backend is native AND the library mapped into the process is the arm's file (INFO lib ... lib_ok=True, its sha256)
AND jvector selected the arm's provider class (A D Z: NativeVectorizationProvider; B C: PanamaVectorizationProvider). A run without the CHECK is left out of the score.
UNITS (N vectors, dimension, data; env SCALE divides N and the query counts, dry runs only):
  vec128    100,000 x 128-d, the first N rows of SIFT1M (sift_train.npy), EUCLIDEAN, queries = sift_test.npy rows 0..2299
  vec768    100,000 x 768-d,  seeded clustered generator (below), COSINE
  vec1536   100,000 x 1536-d, seeded clustered generator, COSINE
  vec128m   1,000,000 x 128-d, SIFT1M, EUCLIDEAN
Generator (768/1536): 256 unit cluster centres + a 12-dimensional latent subspace per dimension (orthonormal basis, shared by all clusters) + tiny isotropic noise, rows normalised to unit length; x = c_k + 0.12 z W + 0.004 e. Block b of 1000 rows has its own
seed ([SEED, d, tag, b]), so rows are generated block by block (never the whole matrix at once while timing) and identically on every arm; queries are drawn from the same mixture with another tag. The parameters were chosen for structure (neighbours are
separable inside a cluster), not tuned against a result.
WORKLOAD (public API only; the index is created AFTER the load, with the defaults of db.create_vector_index except dimensions / id_property / distance_function, i.e. quantization INT8, add_hierarchy True, build_graph_now True):
  1. type Doc (vertex) with id INTEGER and vec ARRAY_OF_FLOATS; db.insert_columns in slices of 10,000 rows (a 2-D float32 array is a column of vectors) -> vec_load_s (insert calls only).
  2. build_s = wall seconds of db.create_vector_index("Doc", "vec", D, ...) (it indexes the loaded rows and builds the graph now: the A-06 'index build' figure); peak_rss_build_mib = VmHWM right after it (VmHWM is reset after create_database).
  3. warm-up: NW queries of each of the four modes below (untimed). Then four timed blocks of NT queries (full shape: NT = 2000) k = 10, one query at a time, queries = rows 300.. of the query set, the SAME queries in every block:
       fn_def   idx.find_nearest(q, 10)                    default beam (the engine picks max(2k, 20) from 10,000 vectors, max(k, 100) below)
       fn_safe  idx.find_nearest(q, 10, ef_search=100)     the public parameter; native turns it into the statement option {efSearch: 100}, the JVM wrapper into findNeighborsFromVector(q, k, 100)
       sql_def  SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('Doc[vec]', ?, 10)))              .to_list()
       sql_safe the same with the 4th argument 100 (the positional efSearch form; the map form {efSearch: 100} is what native's find_nearest sends)
     per block: <mode>_p50_ms, <mode>_p99_ms (per-query wall of the call incl. building the Python result), <mode>_qps = NT / sum of the per-query times (serial throughput of the call; result inspection is outside the timer).
     derived: safe_cost_fn_p50 = fn_safe_p50 / fn_def_p50, safe_cost_sql_p50 likewise (the cost of the recall-safe beam inside ONE wheel).
  4. peak_rss_mib = VmHWM read right after the last timed block (the whole process: load + build + search). Untimed after that: stored-record check (SELECT vec WHERE id = N/2 equals the generated row), exact top-10 of the first 300 query rows by numpy
     (float32 brute force in chunks), recall10_<mode> for the four modes on those 300 queries (reported, not timed), `recall_*` are RESULT lines of this run.
CHECK ok needs: backend native; the mapped libarcadedb.so is the arm's image (lib_ok); jvector's provider class is the arm's (A D Z Native, B C Panama); count(Doc) == N; insert_columns reported N; stored vector equals; every query of the timed blocks and the 4 x 300 recall queries returned exactly 10 hits; recall10_fn_safe and recall10_sql_safe >= 0.30 (plumbing:
a run whose answers are unrelated to the data has ~0)."""
import hashlib, os, shutil, sys, time
import numpy as np
T = time.perf_counter
UNIT, ARM = sys.argv[1], sys.argv[2]
WANT = "native"
PROV = {"A": "NativeVectorizationProvider", "C": "NativeVectorizationProvider", "O": "NativeVectorizationProvider", "P": "NativeVectorizationProvider", "G": "NativeVectorizationProvider", "I": "NativeVectorizationProvider", "R": "NativeVectorizationProvider", "Q": "PanamaVectorizationProvider", "Z": "NativeVectorizationProvider"}[ARM]
SCALE = max(1, int(os.environ.get("SCALE", "1")))
SPEC = {"vec128": (100_000, 128, "sift"), "vec768": (100_000, 768, "mix"), "vec1536": (100_000, 1536, "mix"), "vec128m": (1_000_000, 128, "sift")}
N0, D, KIND = SPEC[UNIT]
N = max(2000, N0 // SCALE)
K, NREC, EF_SAFE = 10, 300, 100
NT = max(200, 2000 // SCALE)          # timed queries per block (full shape 2000)
NW = max(50, 250 // SCALE)            # warm-up queries per mode (full shape 250 x 4 = 1000)
VSEED = int(os.environ.get("VEC_SEED", "0")); ROFF, QOFF = 10_000 * VSEED, 100 * VSEED   # 0 = the timed workload (identical to the vectorapi study)
SEED, TX, C, MLAT = 20261026 + VSEED, 1000, 256, 12
SIFT = os.environ.get("SIFT_DIR", "~/bench-data/dense1m")
DIST = "euclidean" if KIND == "sift" else "cosine"
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets VmHWM to the current RSS; if it fails the peak covers the whole process (still the same rule for every arm)
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False

# ---- data (identical on every arm) ----
if KIND == "sift":
    TRAIN = np.load(os.path.join(SIFT, "sift_train.npy"), mmap_mode="r"); TEST = np.load(os.path.join(SIFT, "sift_test.npy"), mmap_mode="r")
    assert N + ROFF <= len(TRAIN) and QOFF + NREC + 2000 <= len(TEST), 'VEC_SEED offsets run past the SIFT files'
    def rows(lo, hi): return np.ascontiguousarray(TRAIN[lo + ROFF:hi + ROFF], dtype=np.float32)
    def query_set(): return np.ascontiguousarray(TEST[QOFF: QOFF + NREC + 2000], dtype=np.float32)
else:
    _p = np.random.default_rng([SEED, D, 1]); CEN = _p.standard_normal((C, D), dtype=np.float32); CEN /= np.linalg.norm(CEN, axis=1, keepdims=True)
    _q, _ = np.linalg.qr(_p.standard_normal((D, MLAT))); WB = np.ascontiguousarray(_q.T, dtype=np.float32)   # MLAT x D, orthonormal rows
    def blk(tag, b):
        r = np.random.default_rng([SEED, D, tag, b]); k = r.integers(0, C, TX)
        z = r.standard_normal((TX, MLAT), dtype=np.float32); e = r.standard_normal((TX, D), dtype=np.float32)
        x = CEN[k] + np.float32(0.12) * (z @ WB) + np.float32(0.004) * e
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        return x.astype(np.float32, copy=False)
    def rows(lo, hi):
        b0, b1 = lo // TX, (hi + TX - 1) // TX
        return np.concatenate([blk(0, b) for b in range(b0, b1)])[lo - b0 * TX: hi - b0 * TX]
    def query_set(): return np.concatenate([blk(2, b) for b in range(3)])[: NREC + 2000]
def exact_topk(Q):  # exact top-K ids per query row (L2 for SIFT, dot = cosine on unit vectors for the mixture), chunks of 50,000 rows
    nq = len(Q); bs = np.full((nq, K), np.inf, np.float32); bi = np.zeros((nq, K), np.int64)
    for lo in range(0, N, 50_000):
        X = rows(lo, min(N, lo + 50_000))
        S = ((X * X).sum(1)[None, :] - 2 * (Q @ X.T)) if KIND == "sift" else -(Q @ X.T)
        ci = np.argpartition(S, K - 1, axis=1)[:, :K]; cs = np.take_along_axis(S, ci, axis=1)
        aS = np.concatenate([bs, cs], axis=1); aI = np.concatenate([bi, ci + lo], axis=1); sel = np.argpartition(aS, K - 1, axis=1)[:, :K]
        bs = np.take_along_axis(aS, sel, axis=1); bi = np.take_along_axis(aI, sel, axis=1)
    return [set(int(i) for i in r) for r in bi]

import arcadedb as a
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"vec_{UNIT}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
reset_hwm()
def cmd(sql, *args):
    r = db.command("sql", sql, *args)
    if r is not None:
        try: r.close()
        except Exception: pass
def facts():  # (max heap MiB, GC names) of the runtime the wheel started
    try:
        if a.__backend__ == "jvm":
            import jpype
            mx = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
            return mx, "+".join(str(g.getName()) for g in jpype.JClass("java.lang.management.ManagementFactory").getGarbageCollectorMXBeans())
        from arcadedb._native import lib as L
        d = L.diag(); mx = 0.0
        for k, v in d.items():
            if "heap" in k.lower() and "max" in k.lower() and isinstance(v, (int, float)): mx = v / 1048576.0 if v > 1e6 else float(v)
        return mx, "native-isolate"
    except Exception as e: return 0.0, "?" + type(e).__name__
def provider_facts():  # (provider class, util support class, isa) jvector actually selected in this process; "?..." when it cannot be read
    try:
        if a.__backend__ == "jvm":
            import jpype
            vp = jpype.JClass("io.github.jbellis.jvector.vector.VectorizationProvider").getInstance()
            return str(vp.getClass().getName()), str(vp.getVectorUtilSupport().getClass().getName()), "jvm"
        from arcadedb._native import lib as L
        d = L.diag()
        return str(d.get("provider")), str(d.get("util_support")), str(d.get("isa"))
    except Exception as e: return "?" + type(e).__name__, "?", "?"
def rid_of(rec):
    try: return int(rec.get("id"))
    except Exception: return int(rec["id"])

why = []
if a.__backend__ != WANT: why.append(f"backend {a.__backend__} != {WANT}")
heap, gcs = facts()
prov, util, isa = provider_facts()
print(f"\nINFO provider arm={ARM} provider={prov} util={util} isa={isa} env_vector_provider={os.environ.get('ARCADEDB_VECTOR_PROVIDER', 'unset')}", flush=True)
# the provider is part of the arm: it must be the arm's class, else two arms are the same arm (or an arm silently fell back to the scalar default)
if not prov.endswith("." + PROV): why.append(f"arm {ARM} wanted {PROV}, got {prov} (util {util}, isa {isa}, env_vector_provider={os.environ.get('ARCADEDB_VECTOR_PROVIDER', 'unset')})")
# the library mapped into this process must be the arm's file (a silent fall-back to the shipped image would void an arm); its sha256 is recorded for the release check and score.py
want_lib = os.environ.get("ARCADEDB_NATIVE_LIB")
mapped = sorted({l.split()[-1] for l in open("/proc/self/maps") if "libarcadedb" in l})
lib_ok = bool(want_lib) and len(mapped) == 1 and os.path.realpath(mapped[0]) == os.path.realpath(want_lib)
lib_sha = hashlib.sha256(open(mapped[0], "rb").read()).hexdigest() if len(mapped) == 1 else "none"
try:
    from arcadedb._native import lib as _L
    vmod = _L.diag().get("vector_module")
except Exception: vmod = "?"
print(f"\nINFO lib arm={ARM} lib_mapped={','.join(mapped)} lib_wanted={want_lib} lib_ok={lib_ok} lib_sha256={lib_sha} vector_module={vmod}", flush=True)
if not lib_ok: why.append(f"mapped library {mapped} is not the arm's image {want_lib}")
cmd("CREATE VERTEX TYPE Doc"); cmd("CREATE PROPERTY Doc.id INTEGER"); cmd("CREATE PROPERTY Doc.vec ARRAY_OF_FLOATS")
loaded = 0; ins = 0.0
for lo in range(0, N, 10_000):
    hi = min(N, lo + 10_000); X = rows(lo, hi)
    t = T(); loaded += db.insert_columns("Doc", {"id": np.arange(lo, hi, dtype=np.int64), "vec": X}, commit_every=10_000); ins += T() - t
res("vec_load_s", ins, "s")
if loaded != N: why.append(f"insert_columns reported {loaded} != {N}")
t = T(); idx = db.create_vector_index("Doc", "vec", D, id_property="id", distance_function=DIST); build_s = T() - t
res("build_s", build_s, "s"); res("peak_rss_build_mib", vm("VmHWM"), "MiB")
Q = query_set(); QR, QT = Q[:NREC], Q[NREC: NREC + NT]
SQLD = f"SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('Doc[vec]', ?, {K})))"
SQLS = f"SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('Doc[vec]', ?, {K}, {EF_SAFE})))"
MODES = [("fn_def", lambda q: idx.find_nearest(q, K)), ("fn_safe", lambda q: idx.find_nearest(q, K, ef_search=EF_SAFE)),
         ("sql_def", lambda q: db.query("sql", SQLD, q).to_list()), ("sql_safe", lambda q: db.query("sql", SQLS, q).to_list())]
for name, call in MODES:   # warm-up, untimed
    for q in Q[:NW]: call(q)
short = 0; p50 = {}
for name, call in MODES:   # timed blocks
    lat = np.empty(len(QT))
    for i, q in enumerate(QT):
        t = T(); r = call(q); lat[i] = T() - t
        if len(r) != K: short += 1
    p50[name] = float(np.percentile(lat, 50)) * 1000
    res(f"{name}_p50_ms", p50[name], "ms"); res(f"{name}_p99_ms", float(np.percentile(lat, 99)) * 1000, "ms"); res(f"{name}_qps", len(QT) / float(lat.sum()), "1/s")
res("safe_cost_fn_p50", p50["fn_safe"] / p50["fn_def"], "ratio"); res("safe_cost_sql_p50", p50["sql_safe"] / p50["sql_def"], "ratio")
res("peak_rss_mib", vm("VmHWM"), "MiB")
# ---- untimed from here: stored record, exact answers, recall ----
cnt = int(db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"])
if cnt != N: why.append(f"count {cnt} != {N}")
mid = N // 2
got = db.query("sql", f"SELECT vec FROM Doc WHERE id = {mid}").to_list()
if len(got) != 1 or not np.allclose(np.asarray(got[0]["vec"], dtype=np.float32), rows(mid, mid + 1)[0], atol=1e-6): why.append("stored vector differs")
gt = exact_topk(QR); rec = {}
for name, call in MODES:
    tot = 0.0
    for qi, q in enumerate(QR):
        r = call(q)
        ids = [rid_of(x[0]) for x in r] if name.startswith("fn") else [int(x["id"]) for x in r]
        if len(ids) != K: short += 1
        tot += len(set(ids) & gt[qi]) / K
    rec[name] = tot / len(QR); res(f"recall10_{name}", rec[name], "frac")
if short: why.append(f"{short} queries without exactly {K} hits")
for n in ("fn_safe", "sql_safe"):
    if rec[n] < 0.30: why.append(f"recall10_{n} {rec[n]:.3f} < 0.30")
try: isz = idx.get_size()
except Exception as e: isz = f"na({type(e).__name__})"
try: qz = idx.get_quantization()
except Exception as e: qz = f"na({type(e).__name__})"
print(f"\nINFO {UNIT} arm={ARM} backend={a.__backend__} want={WANT} version={a.__version__} heap_max_mib={heap:.0f} gc={gcs} scale={SCALE} n={N} d={D} dist={DIST} quant={qz} index_size={isz} nt={NT} nw={NW} vseed={VSEED}", flush=True)
try: db.close()
except Exception as e: print(f"INFO close failed {type(e).__name__}", flush=True)
shutil.rmtree(path, ignore_errors=True)
print(f"\nCHECK ok {UNIT}" if not why else f"\nCHECK FAILED {UNIT} " + "; ".join(why), flush=True)
if os.environ.get("OPT_TEARDOWN") == "1":   # PGO training only: an instrumented image writes default.iprof (in the working directory) when its isolate is torn down; a plain exit would lose the profile
    try:
        from arcadedb._native import lib as nl
        cancel = getattr(nl._lib, "arcadedb_n_cancel_global_timer", None)   # 2026-11-02 teardown fix (README amendment): image I only
        print(f"\nINFO cancel_global_timer rc={cancel(nl._thread_handle()) if cancel is not None else 'absent'}", flush=True)
        pexit = getattr(nl._lib, "arcadedb_n_exit", None)   # 2026-11-02 09:xx: System.exit runs the shutdown hooks that write the profile
        if pexit is not None:
            print("\nINFO pgo_exit via System.exit (the profile is written at exit)", flush=True)
            pexit(nl._thread_handle(), 0)
        print(f"\nINFO teardown rc={nl._lib.graal_detach_all_threads_and_tear_down_isolate(nl._thread_handle())}", flush=True)
    except Exception as e: print(f"\nINFO teardown failed {e!r}", flush=True)
    sys.stdout.flush(); os._exit(0 if not why else 1)
