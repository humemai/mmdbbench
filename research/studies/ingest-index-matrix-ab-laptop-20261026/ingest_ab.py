#!/usr/bin/env python3
"""REMOVE WHEN: the ingest-index-matrix-ab-laptop study is finished. ingest_ab.py WL ARM: ONE fresh process, one bulk load with one INDEX STRATEGY, on the wheel the caller put on PYTHONPATH (jvm or native; WANT_BACKEND says which).
WL narrow: N docs of type T: id INTEGER (the UNIQUE key), grp INTEGER, val DOUBLE, cat STRING, txt STRING (5 scalars).
WL shuf  : as narrow, but the key id is a seeded permutation (numpy seed 11) of 0..N-1, i.e. a SHUFFLED-key load (LSM's best case is ascending keys; DECISIONS #158 addendum measured hash faster on shuffled, slower on ascending keys).
WL wide  : N docs: id INTEGER + i0..i19 INTEGER + d0..d19 DOUBLE + s0..s18 STRING (60 props, 19 strings of 8..60 chars).
WL vec   : N docs: the 5 narrow scalars + vec ARRAY_OF_FLOATS (128-d float32, numpy rows). NO vector index (vector index builds are another study).
WL graph : NV vertices V(id INTEGER) + NE seeded random edges E in one GraphBatch(expected_edge_count=NE, parallel_flush=True), one client thread, create_vertices in one call (the commit-size studies' default pattern).
ARM A = UNIQUE (LSM tree) created BEFORE the load (the default pattern), B = no index during the load, UNIQUE created AFTER (timed; the engine's default build for >= 10,000 records is the sorted build),
    C = UNIQUE_HASH BEFORE, D = UNIQUE_HASH AFTER, Z = A again (the A/A control). The index is on `id` (vertex key `id` for graph). All DDL except the timed CREATE INDEX happens before the timed phase.
Rows are generated per 100,000-row slice from a seed-free closed form (numpy for the vectors, seed 7 + slice start), so no run holds more than one slice; the generation and dict building are part of load_s (equal for all arms) and reported
apart as insert_s (time inside insert_many only). Figures: load_s (generation + insert_many; graph: the whole GraphBatch phase), insert_s (docs), index_s (CREATE INDEX statements, before or after), total_s = load_s + index_s (GATING),
peak_rss_mib (VmHWM reset to the current RSS just before the timed phase, read right after it), db_bytes (sum of file sizes of the database directory after db.close(); deterministic).
CHECK ok <WL> only when: the backend is WANT_BACKEND, the counts are right, stored records (first, id 7, last) equal the generator, lookup_by_key(id) finds them, EXPLAIN of `id = ?` uses the index, and a duplicate id is refused.
Env: BENCH_WORK (required), NARROW_N / WIDE_N / VEC_N (default 1,000,000), GRAPH_NV / GRAPH_NE (default 200,000 / 500,000), WANT_BACKEND (jvm|native)."""
import os, random, shutil, sys, time
import numpy as np
import arcadedb as a
WL, ARM = sys.argv[1], sys.argv[2]
ITYPE, WHEN = {"A": ("UNIQUE", "before"), "B": ("UNIQUE", "after"), "C": ("UNIQUE_HASH", "before"), "D": ("UNIQUE_HASH", "after"), "Z": ("UNIQUE", "before")}[ARM]
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"ix_{WL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def heap_mib():
    if a.__backend__ != "jvm": return 0.0
    try:
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    except Exception: return -1.0
SLICE = 100_000; DIM = 128; PERM = None
IPROPS = [f"i{j}" for j in range(20)]; DPROPS = [f"d{j}" for j in range(20)]; SPROPS = [f"s{j}" for j in range(19)]
def slice_rows(lo, hi):
    """rows lo..hi-1 as a list of dicts (deterministic closed form; vectors from numpy seed 7 + lo)"""
    ids = PERM[lo:hi] if WL == "shuf" else np.arange(lo, hi, dtype=np.int64); idl = ids.tolist()
    if WL == "wide":
        cols = {"id": ids.tolist()}
        for j, p in enumerate(IPROPS): cols[p] = ((ids * (j + 3) + j) % 1000003).tolist()
        for j, p in enumerate(DPROPS): cols[p] = (((ids * (31 + j)) % 10007) / 7.0 + j).tolist()
        for j, p in enumerate(SPROPS): cols[p] = ["w%d-%d-%s" % (j, k, "y" * (8 + (k + j * 7) % 44)) for k in idl]
    else:
        cols = {"id": ids.tolist(), "grp": (ids % 1000).tolist(), "val": ((ids * 37 % 10007) / 7.0).tolist(), "cat": ["c%d" % (k % 20) for k in idl],
                "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in idl]}
        if WL == "vec":
            m = np.random.default_rng(7 + lo).standard_normal((hi - lo, DIM), dtype=np.float32); cols["vec"] = list(m)
    names = list(cols)
    return [dict(zip(names, r)) for r in zip(*(cols[n] for n in names))]
def same(x, y):
    if isinstance(y, np.ndarray): return np.array_equal(np.asarray(x, dtype=np.float32), y)
    if isinstance(y, float): return abs(float(x) - y) <= 1e-9 * max(1.0, abs(y))
    return x == y
def rec_ok(r, exp): return r is not None and all(same(r[k], v) for k, v in exp.items())
ok_hwm = False
db = a.create_database(path)
TY = "V" if WL == "graph" else "T"
if WL == "graph":
    NV = int(os.environ.get("GRAPH_NV", 200_000)); NE = int(os.environ.get("GRAPH_NE", 500_000)); N = NV
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE EDGE TYPE E"): cmd(s)
    rng = random.Random(100); idx = 0.0
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ta = pc()
    if WHEN == "before": t = pc(); cmd(f"CREATE INDEX ON V (id) {ITYPE}"); idx += pc() - t
    t0 = pc()
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rows = [{"id": k} for k in range(NV)]; rids = gb.create_vertices("V", rows); del rows
        t1 = pc()
        for s in range(0, NE, 100_000):
            m = min(100_000, NE - s)
            gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
        del rids
    load = pc() - t0
    if WHEN == "after": t = pc(); cmd(f"CREATE INDEX ON V (id) {ITYPE}"); idx += pc() - t
    total = pc() - ta; peak = vm("VmHWM"); ins = t1 - t0
    ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]; cnt_ok = ne == NE
    exp = lambda k: {"id": k}
else:
    N = int(os.environ.get({"narrow": "NARROW_N", "shuf": "NARROW_N", "wide": "WIDE_N", "vec": "VEC_N"}[WL], 1_000_000)); idx = 0.0; ins = 0.0
    if WL == "shuf": PERM = np.random.default_rng(11).permutation(N).astype(np.int64)
    cmd("CREATE DOCUMENT TYPE T")
    props = [("id", "INTEGER")] + ([(p, "INTEGER") for p in IPROPS] + [(p, "DOUBLE") for p in DPROPS] + [(p, "STRING") for p in SPROPS] if WL == "wide"
             else [("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING")] + ([("vec", "ARRAY_OF_FLOATS")] if WL == "vec" else []))
    for p, ty in props: cmd(f"CREATE PROPERTY T.{p} {ty}")
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ta = pc()
    if WHEN == "before": t = pc(); cmd(f"CREATE INDEX ON T (id) {ITYPE}"); idx += pc() - t
    t0 = pc()
    for lo in range(0, N, SLICE):
        rows = slice_rows(lo, min(N, lo + SLICE)); t1 = pc(); db.insert_many("T", rows); ins += pc() - t1
    load = pc() - t0
    if WHEN == "after": t = pc(); cmd(f"CREATE INDEX ON T (id) {ITYPE}"); idx += pc() - t
    total = pc() - ta; peak = vm("VmHWM")
    cnt_ok = True
    def exp(k):   # the stored record of id k (shuf: the row at the position that holds id k)
        p = int(np.nonzero(PERM == k)[0][0]) if WL == "shuf" else k
        lo = (p // SLICE) * SLICE; return slice_rows(lo, min(N, lo + SLICE))[p - lo]
cnt = db.query("sql", f"SELECT count(*) AS c FROM {TY}").to_list()[0]["c"]; cnt_ok = cnt_ok and cnt == N
recs_ok = True; looks_ok = True
for k in (0, 7, N - 1):
    e = exp(k) if WL != "graph" else {"id": k}
    r = db.query("sql", f"SELECT FROM {TY} WHERE id = {k}").to_list(); recs_ok = recs_ok and len(r) == 1 and rec_ok(r[0], e)
    l = db.lookup_by_key(TY, ["id"], [k]); looks_ok = looks_ok and l is not None and l.get("id") == k
plan = str(db.query("sql", f"EXPLAIN SELECT FROM {TY} WHERE id = 7").to_list()[0].get("executionPlanAsString", "")); uses_index = "FETCH FROM INDEX" in plan
try:
    cmd(f"INSERT INTO {TY} SET id = 7") if WL != "graph" else cmd("CREATE VERTEX V SET id = 7"); dup_refused = False
except Exception: dup_refused = True
unindexed = "n/a"
if WL != "graph":   # reported only: the JVM wheel refuses an unindexed key (IllegalArgumentException), the native wheel answers by scan (probe 2026-10-26)
    try: db.lookup_by_key(TY, ["txt" if WL != "wide" else "s0"], ["x"]); unindexed = "scan"
    except Exception: unindexed = "refused"
if WL != "graph": cnt_after = db.query("sql", f"SELECT count(*) AS c FROM {TY}").to_list()[0]["c"]; cnt_ok = cnt_ok and cnt_after == N
hp = heap_mib(); backend_ok = a.__backend__ == os.environ.get("WANT_BACKEND", a.__backend__)
db.close()
nbytes = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(path) for f in fs)
res("load_s", load, "s"); res("insert_s", ins, "s"); res("index_s", idx, "s"); res("total_s", total, "s"); res("peak_rss_mib", peak, "MiB"); res("rss_pre_mib", rss_pre, "MiB"); res("db_bytes", nbytes, "B"); res("jvm_heap_max_mib", hp, "MiB")
ok = backend_ok and cnt_ok and recs_ok and looks_ok and uses_index and dup_refused and nbytes > 0 and (hp != -1.0)
info = (f"{WL} arm={ARM} index={ITYPE}/{WHEN} n={N} count={cnt} recs_ok={recs_ok} lookup_ok={looks_ok} uses_index={uses_index} dup_refused={dup_refused} unindexed_lookup={unindexed} hwm_reset={ok_hwm} "
        f"backend={a.__backend__} version={a.__version__} heap_max_mib={hp}")
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} {info} plan={plan!r}", flush=True)
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
