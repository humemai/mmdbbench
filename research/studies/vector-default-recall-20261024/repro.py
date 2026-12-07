# repro.py PHASE VARIANT N DBDIR [DATASET]   (PHASE: load | query; DATASET: random (default, unit 1024-d, COSINE) | sift (first N rows of sift_train, 128-d, EUCLIDEAN))
# Self-hit and recall@10 of ArcadeDB's LSM_VECTOR index at default settings on random unit 1024-d float32 vectors (seeded).
# No filter, no hop: the query vector is the stored vector of a probe record, k=10, plain vectorNeighbors / vector.neighbors.
# load  : create the DB, create the index (variant), load N vectors, run the first default query pass IN THE SAME PROCESS (graph built by it), close.
# query : FRESH process: open, default pass 1 (first after reopen), default pass 2, then an efSearch sweep and vector.neighbors. Ground truth = numpy.
# Prints one "RESULT {json}" line. Untimed: any seconds in the output are information, not a speed claim.
import json, os, sys, time
import numpy as np
PHASE, VARIANT, N, DB = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
DATASET = sys.argv[5] if len(sys.argv) > 5 else 'random'
D, K, NQ, SEED, TX = (128 if DATASET == 'sift' else 1024), 10, 300, 20261024, 1000
SIM = 'EUCLIDEAN' if DATASET == 'sift' else 'COSINE'
SIFT = '~/bench-data/dense1m/'
VARIANTS = {  # CREATE INDEX METADATA beyond dimensions/similarity
    "default": {}, "hier": {"addHierarchy": True}, "big": {"maxConnections": 64, "beamWidth": 200},
    "efmeta": {"efSearch": 200}, "afterload": {},
}
R = {"dataset": DATASET, "similarity": SIM, "phase": PHASE, "variant": VARIANT, "n": N, "status": "ok", "d": D, "k": K, "nq": NQ}
def log(m): print(f"[{time.strftime('%H:%M:%S')}] {m}", file=sys.stderr, flush=True)
_SB = None
def block(b):  # 1000 vectors: seeded unit gaussians (random) or rows of sift_train (sift)
    global _SB
    if DATASET == 'sift':
        if _SB is None: _SB = np.ascontiguousarray(np.load(SIFT + 'sift_train.npy', mmap_mode='r')[:N], dtype=np.float32)
        return _SB[b * TX:(b + 1) * TX]
    x = np.random.default_rng([SEED, b]).standard_normal((TX, D)).astype(np.float32)
    return x / np.linalg.norm(x, axis=1, keepdims=True)
def allvec():
    return np.concatenate([block(b) for b in range((N + TX - 1) // TX)])[:N]
PROBES = [int(p) for p in np.random.default_rng([SEED, 999]).integers(0, N, NQ)]
import arcadedb_embedded as a
R["wheel"] = a.__version__
f32 = a.to_java_float_array
db = (a.create_database if PHASE == "load" else a.open_database)(DB)
import jpype
R["runtime"] = str(jpype.JClass("java.lang.System").getProperty("java.vm.name")); R["max_heap_mib"] = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) // 2**20
def topk(Q, X):  # exact top-K ids per query row: L2 for sift, dot (= cosine on unit vectors) for random
    if DATASET == 'sift': S = (X * X).sum(1)[None, :] - 2 * (Q @ X.T)
    else: S = -(Q @ X.T)
    return [set(np.argpartition(S[i], K)[:K].tolist()) for i in range(len(Q))]
def truth():
    X = allvec(); P = X[PROBES]; sets = {"self": (P, topk(P, X))}
    if DATASET == 'sift':
        T = np.ascontiguousarray(np.load(SIFT + 'sift_test.npy', mmap_mode='r')[:NQ], dtype=np.float32); sets["test"] = (T, topk(T, X))
        R["probes_with_duplicate_vector"] = int(sum(1 for p in PROBES if ((X == X[p]).all(1)).sum() > 1))
    return sets, X
def run(sets, X, ef=None, fn="vectorNeighbors"):
    out = []
    for kind in sets: out.append(run1(kind, sets[kind], X, ef, fn))
    return out
def run1(kind, qs, X, ef, fn):
    Q, gt = qs
    arg = "" if ef is None else f", {ef}"
    sql = f"SELECT record.key AS key, distance FROM (SELECT expand({fn}('Doc[embedding]', ?, {K}{arg})))"
    hit1 = in10 = rec = full = ordered = 0; t0 = time.time()
    for qi, p in enumerate(PROBES):
        rows = db.query("sql", sql, f32(Q[qi].tolist())).to_list()
        ids = [int(r["key"]) for r in rows]
        full += len(ids) == K; hit1 += kind == "self" and bool(ids) and ids[0] == p; in10 += kind == "self" and p in ids
        rec += len(set(ids) & gt[qi]) / K
        ds = [float(r["distance"]) for r in rows]; ordered += ds == sorted(ds)
    return {"kind": kind, "ef": ef if ef is not None else "default", "fn": fn, "self_top1": hit1, "self_in_top10": in10, "recall10": round(rec / NQ, 4),
            "rows_eq_10": full, "dist_sorted": ordered, "info_s": round(time.time() - t0, 1)}
def L(label, gt, X, ef=None, fn="vectorNeighbors"): return [dict(p, label=label) for p in run(gt, X, ef, fn)]
try:
    if PHASE == "load":
        db.command("sql", "CREATE VERTEX TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.key STRING"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
        db.command("sql", "CREATE INDEX ON Doc (key) UNIQUE")
        meta = json.dumps({"dimensions": D, "similarity": SIM, **VARIANTS[VARIANT]})
        idx = f"CREATE INDEX ON Doc (embedding) LSM_VECTOR METADATA {meta}"
        if VARIANT != "afterload": db.command("sql", idx)
        R["index_sql"] = idx; t0 = time.time()
        for b in range((N + TX - 1) // TX):
            vb = block(b)
            with db.transaction():
                for j in range(min(TX, N - b * TX)):
                    db.command("sql", "CREATE VERTEX Doc SET key=?, embedding=?", str(b * TX + j), f32(vb[j].tolist()))
            if b % max(1, ((N + TX - 1) // TX) // 5) == 0: log(f"loaded {(b + 1) * TX}")
        if VARIANT == "afterload": db.command("sql", idx)
        R["load_s_info"] = round(time.time() - t0, 1)
        gt, X = truth(); R["passes"] = L("first query after load, same process", gt, X) + L("second default pass", gt, X)
    else:
        gt, X = truth()
        R["passes"] = L("first query after reopen (fresh process)", gt, X) + L("second default pass", gt, X)
        for ef in (20, 40, 80, 100, 200, 400): R["passes"] += L(f"explicit efSearch {ef}", gt, X, ef)
        R["passes"] += L("vector.neighbors, default", gt, X, None, "vector.neighbors")
        R["passes"] += L("vector.neighbors, efSearch 100", gt, X, 100, "vector.neighbors")
        try:
            idx = next(i for i in db.schema.get_indexes() if "embedding" in str(i)) if hasattr(db, "schema") else None
        except Exception: idx = None
    for p in R["passes"]: log(json.dumps(p))
except Exception as e:
    R["status"] = f"error {type(e).__name__}: {str(e)[:300]}"; log(R["status"])
finally:
    db.close()
print("RESULT " + json.dumps(R), flush=True)
