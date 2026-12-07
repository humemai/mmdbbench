#!/usr/bin/env python3
"""REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. fnk.py CELL ARM: ONE fresh process, one cell, on the arcadedb-jvm wheel tree on PYTHONPATH (ARM A|Z = main at the merge-base of ArcadeData/arcadedb-python#51, B = #51 head; the script is the
same for all and cannot tell them apart except through the wrap counts it checks). Prints `RESULT <figure> <value> <unit>`, `INFO ...`, `DIGEST <type> k<K> <sha256>` and `CHECK ok <CELL>` only when every count, hit count, reference comparison and wrap count is right.
CELLS (the vector-quant screen's own cells, same files: ~/build-scratch/vector-quant-screen/data/<cell>/base.npy, q.npy; env SCALE divides N and the timed query count, dry runs only):
  sift128   sift128-100000: 100,000 x 128-d SIFT, EUCLIDEAN; types D1 (BUCKETS 1, the control: nothing to skip), D4 (BUCKETS 4, the PR's test shape), DD (no BUCKETS clause: the bindings' default bucket count)
  dbp1536   dbpedia-openai3-1536-100000: 100,000 x 1536-d real OpenAI embeddings, COSINE; type DD only
WORKLOAD (public API only; per type the vectors are loaded with db.insert_columns in slices of 10,000 and the index is created AFTER the load with the defaults of db.create_vector_index except dimensions / id_property / distance_function, i.e. INT8, hierarchy, build now):
  per type, per mode, after NW = 100 untimed warm-up calls, NT = 800 timed calls (one query at a time, queries rows 200..999 of q.npy, the same in every block):
    fn_k10   idx.find_nearest(q, 10)      <- the headline (what #51 changes: B * k hits loaded and wrapped before, k now)
    fn_k100  idx.find_nearest(q, 100)
    sql_k10  SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('<type>[vec]', ?, 10))).to_list()   <- untreated control: #51 does not touch the SQL path
  figures per block: <type>_<mode>_p50_ms, _p99_ms, _qps (per-call wall incl. building the Python result). Also peak_rss_mib and phase seconds (phase_build_s, phase_timed_s, phase_check_s: reported, used by dry_report.py).
UNTIMED after the timed blocks (first 100 query rows, per type, k = 10 and 100): find_nearest must equal the OLD algorithm computed on the SAME index in the SAME process (a stable merge by score of the raw per-bucket hit lists from idx._find_neighbor_pairs: same
RIDs, same order, same scores); one query's record wraps are counted (A/Z must wrap every hit of every bucket, B only the final k) which proves the arm runs the code it is named for. DIGEST = sha256 of all hits of the type and k (rid, repr(score)) for score.py's cross-build comparison."""
import hashlib, os, shutil, sys, time
import numpy as np
T = time.perf_counter
CELL, ARM = sys.argv[1], sys.argv[2]
SCALE = max(1, int(os.environ.get("SCALE", "1")))
SPEC = {"sift128": ("sift128-100000", 100_000, 128, "euclidean", (("D1", 1), ("D4", 4), ("DD", 0))),
        "dbp1536": ("dbpedia-openai3-1536-100000", 100_000, 1536, "cosine", (("DD", 0),))}
SUB, N0, D, DIST, TYPES = SPEC[CELL]
N = max(2000, N0 // SCALE)
NREC, NW = 100, 100
NT = max(200, 800 // SCALE)
KS = (10, 100)
DATA = os.path.join(os.environ.get("FNK_DATA_DIR", os.path.expanduser("~/build-scratch/vector-quant-screen/data")), SUB)
BASEV = np.load(os.path.join(DATA, "base.npy"), mmap_mode="r"); QALL = np.ascontiguousarray(np.load(os.path.join(DATA, "q.npy"), mmap_mode="r"), dtype=np.float32)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def info(s): print(f"\nINFO {s}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def rows(lo, hi): return np.ascontiguousarray(BASEV[lo:hi], dtype=np.float32)

import arcadedb as a
import arcadedb.core as core
from arcadedb import to_java_float_array
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"fnk_{CELL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
reset_hwm()
why = []
backend = getattr(a, "__backend__", "jvm")
if backend != "jvm": why.append(f"backend {backend} != jvm")
def cmd(sql, *args):
    r = db.command("sql", sql, *args)
    if r is not None:
        try: r.close()
        except Exception: pass
try:
    import jpype
    heap = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    gcs = "+".join(str(g.getName()) for g in jpype.JClass("java.lang.management.ManagementFactory").getGarbageCollectorMXBeans())
except Exception as e: heap, gcs = 0.0, "?" + type(e).__name__
info(f"heap_max_mib {heap:.0f} gc {gcs} backend {backend} arm {ARM} cell {CELL} n {N} dim {D} nt {NT}")
res("heap_max_mib", heap, "MiB")

# ---- load and build, per type ----
idx, nbk = {}, {}
t_build = T()
for tname, nb in TYPES:
    cmd(f"CREATE DOCUMENT TYPE {tname}" + (f" BUCKETS {nb}" if nb else "")); cmd(f"CREATE PROPERTY {tname}.id INTEGER"); cmd(f"CREATE PROPERTY {tname}.vec ARRAY_OF_FLOATS")
    loaded = 0
    for lo in range(0, N, 10_000):
        hi = min(N, lo + 10_000)
        loaded += db.insert_columns(tname, {"id": np.arange(lo, hi, dtype=np.int64), "vec": rows(lo, hi)}, commit_every=10_000)
    if loaded != N: why.append(f"{tname}: insert_columns reported {loaded} != {N}")
    t = T(); idx[tname] = db.create_vector_index(tname, "vec", D, id_property="id", distance_function=DIST); res(f"build_s_{tname}", T() - t, "s")
    nbk[tname] = len(list(idx[tname]._iter_lsm_indexes())); info(f"type {tname} requested_buckets {nb or 'default'} bucket_indexes {nbk[tname]}")
    if nb and nbk[tname] != nb: why.append(f"{tname}: {nbk[tname]} bucket indexes != {nb}")
phase_build = T() - t_build; res("phase_build_s", phase_build, "s")

# ---- timed blocks ----
Q = QALL; QR, QW, QT = Q[:NREC], Q[NREC: NREC + NW], Q[NREC + NW: NREC + NW + NT]
if len(QT) != NT: why.append(f"only {len(QT)} timed queries available")
def modes_of(t):
    ix = idx[t]; sql = f"SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('{t}[vec]', ?, 10)))"
    return [("fn_k10", lambda q: ix.find_nearest(q, 10), 10), ("fn_k100", lambda q: ix.find_nearest(q, 100), 100), ("sql_k10", lambda q: db.query("sql", sql, q).to_list(), 10)]
short = 0; t_timed = T()
for tname, _ in TYPES:
    for name, call, want in modes_of(tname):
        for q in QW: call(q)
        lat = np.empty(len(QT))
        for i, q in enumerate(QT):
            t = T(); r = call(q); lat[i] = T() - t
            if len(r) != want: short += 1
        res(f"{tname}_{name}_p50_ms", float(np.percentile(lat, 50)) * 1000, "ms"); res(f"{tname}_{name}_p99_ms", float(np.percentile(lat, 99)) * 1000, "ms"); res(f"{tname}_{name}_qps", len(QT) / float(lat.sum()), "1/s")
res("phase_timed_s", T() - t_timed, "s"); res("peak_rss_mib", vm("VmHWM"), "MiB")
if short: why.append(f"{short} timed calls without the wanted hit count")

# ---- untimed: the old algorithm on the same index, wrap counts, digests ----
t_check = T()
def reference(ix, q, k):
    """The old result: stable merge by score of the raw per-bucket hit lists, cut to k. Returns (top k [(score, rid)], total raw hits)."""
    jv = to_java_float_array(q); cands = []
    for bi in ix._iter_lsm_indexes():
        for p in ix._find_neighbor_pairs(bi, java_vector=jv, k=k, allowed_rids_set=None, approximate=False, ef_search=None):
            cands.append((float(p.getSecond()), str(p.getFirst())))
    cands.sort(key=lambda x: x[0])
    return cands[:k], len(cands)
wrapped = []; orig = core._wrap_java_record
def counting(record, database): wrapped.append(1); return orig(record, database)
mismatch = 0; wrapbad = 0
for tname, _ in TYPES:
    ix = idx[tname]
    for k in KS:
        h = hashlib.sha256(); mm = 0
        for qi, q in enumerate(QR):
            got = [(float(s) + 0.0, rec.get_rid()) for rec, s in ix.find_nearest(q, k)]
            ref, total = reference(ix, q, k)
            if got != [(s + 0.0, rid) for s, rid in ref]: mm += 1
            h.update((f"{qi}|" + "|".join(f"{rid}:{s!r}" for s, rid in got) + "\n").encode())
            if qi == 0:
                wrapped.clear(); core._wrap_java_record = counting
                try: ix.find_nearest(q, k)
                finally: core._wrap_java_record = orig
                want_wraps = min(k, total) if ARM == "B" else total
                if len(wrapped) != want_wraps: wrapbad += 1; why.append(f"WRAPS {tname} k={k}: {len(wrapped)} records wrapped, arm {ARM} should wrap {want_wraps} (raw hits {total})")
        print(f"\nDIGEST {tname} k{k} {h.hexdigest()}", flush=True); mismatch += mm
        info(f"reference {tname} k={k}: {mm} of {len(QR)} queries differ from the old algorithm")
        if mm: why.append(f"MISMATCH {tname} k={k}: {mm} of {len(QR)} queries differ from the old algorithm")
res("phase_check_s", T() - t_check, "s")
cnt = int(db.query("sql", "SELECT count(*) AS c FROM DD").to_list()[0]["c"])
if cnt != N: why.append(f"count {cnt} != {N}")
mid = N // 2; got = db.query("sql", f"SELECT vec FROM DD WHERE id = {mid}").to_list()
if len(got) != 1 or not np.allclose(np.asarray(got[0]["vec"], dtype=np.float32), rows(mid, mid + 1)[0], atol=1e-6): why.append("stored vector differs")
print(f"\nCHECK {'FAIL' if why else 'ok'} {CELL}" + (": " + "; ".join(why)[:900] if why else ""), flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True)
