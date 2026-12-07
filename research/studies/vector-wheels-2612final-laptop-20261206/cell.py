#!/usr/bin/env python3
"""cell.py UNIT ARM: ONE fresh process that loads vectors into a fresh copy of the empty template database (CELL_DB), builds the vector
index, and searches it, with the wheel unzipped in CELL_TREE (study.py starts it, never by hand on a lane). The timed code is that of vec.py of
the study of 2026-10-26, with the same data (gen.py). Public API only; every setting is the wheel's default except dimensions,
id_property and distance_function.

UNIT  vec128 / vec768 / vec1536 (100,000 vectors), vec128m (1,000,000 x 128-d); sizes in gen.py.
1. vertex type Doc (id INTEGER, vec ARRAY_OF_FLOATS); db.insert_columns in slices of 10,000 -> vec_load_s.
2. build_s = wall of db.create_vector_index("Doc", "vec", D, id_property="id", distance_function=...) after the load (quantization INT8,
   add_hierarchy True, build_graph_now True: the call indexes the loaded rows and builds the graph); peak_rss_build_mib = VmHWM right after.
3. warm-up (untimed), then four timed blocks of NT queries (k = 10, one at a time, the same queries in every block): fn_def, fn_safe
   (ef_search=100), sql_def, sql_safe (the 4th argument of vectorNeighbors = 100): <mode>_p50_ms, <mode>_p99_ms, <mode>_qps; safe_cost_fn_p50
   and safe_cost_sql_p50 = safe p50 / default p50 inside the wheel.
4. peak_rss_mib = VmHWM after the last timed block. Untimed after it: count, the stored vector of id N/2, exact top-10 of the first 300
   queries by numpy, recall10_<mode> of the four modes.
Prints "CHECK ok UNIT" only when the backend is the arm's, the count and the stored vector are right, every query returned exactly 10 hits, and
recall10 of fn_safe and sql_safe is at least 0.30 (plumbing: unrelated answers give about 0)."""
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.abspath(os.environ["CELL_TREE"])
sys.path.insert(0, HERE)
sys.path.insert(0, TREE)
import numpy as np  # noqa: E402
import gen as S  # noqa: E402

T = time.perf_counter
UNIT, ARM = sys.argv[1], sys.argv[2]
WANT = os.environ["CELL_BACKEND"]
DBPATH = os.environ["CELL_DB"]
D = S.Data(UNIT)
N, DIM = D.n, D.dim
DIST = "euclidean" if D.kind == "sift" else "cosine"
K, NREC, EF_SAFE, NT, NW = S.K, S.NREC, S.EF_SAFE, S.NT, S.NW


def res(name, value, unit):
    print(f"\nRESULT {name} {value:.9g} {unit}", flush=True)


def vm(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0
    return 0.0


def reset_hwm():
    """Writing 5 to clear_refs resets VmHWM to the current RSS (Linux 4.0 or later); the same rule for every arm."""
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


import arcadedb as a  # noqa: E402

why = []
if a.__backend__ != WANT:
    why.append(f"backend {a.__backend__} != {WANT}")
db = a.open_database(DBPATH)
hwm_reset = reset_hwm()


def cmd(sql, *args):
    r = db.command("sql", sql, *args)
    if r is not None:
        try:
            r.close()
        except Exception:
            pass


def rid_of(rec):
    try:
        return int(rec.get("id"))
    except Exception:
        return int(rec["id"])


cmd("CREATE VERTEX TYPE Doc")
cmd("CREATE PROPERTY Doc.id INTEGER")
cmd("CREATE PROPERTY Doc.vec ARRAY_OF_FLOATS")
loaded, ins = 0, 0.0
for lo in range(0, N, 10_000):
    hi = min(N, lo + 10_000)
    x = D.rows(lo, hi)
    t = T()
    loaded += db.insert_columns("Doc", {"id": np.arange(lo, hi, dtype=np.int64), "vec": x}, commit_every=10_000)
    ins += T() - t
res("vec_load_s", ins, "s")
if loaded != N:
    why.append(f"insert_columns reported {loaded} != {N}")
t = T()
idx = db.create_vector_index("Doc", "vec", DIM, id_property="id", distance_function=DIST)
build_s = T() - t
res("build_s", build_s, "s")
res("peak_rss_build_mib", vm("VmHWM"), "MiB")
Q = D.queries()
QR, QT = Q[:NREC], Q[NREC: NREC + NT]
SQLD = f"SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('Doc[vec]', ?, {K})))"
SQLS = f"SELECT record.id AS id, distance FROM (SELECT expand(vectorNeighbors('Doc[vec]', ?, {K}, {EF_SAFE})))"
MODES = [("fn_def", lambda q: idx.find_nearest(q, K)), ("fn_safe", lambda q: idx.find_nearest(q, K, ef_search=EF_SAFE)),
         ("sql_def", lambda q: db.query("sql", SQLD, q).to_list()), ("sql_safe", lambda q: db.query("sql", SQLS, q).to_list())]
for _, call in MODES:   # warm-up, untimed
    for q in Q[:NW]:
        call(q)
short, p50 = 0, {}
for name, call in MODES:   # timed blocks
    lat = np.empty(len(QT))
    for i, q in enumerate(QT):
        t = T()
        r = call(q)
        lat[i] = T() - t
        if len(r) != K:
            short += 1
    p50[name] = float(np.percentile(lat, 50)) * 1000
    res(f"{name}_p50_ms", p50[name], "ms")
    res(f"{name}_p99_ms", float(np.percentile(lat, 99)) * 1000, "ms")
    res(f"{name}_qps", len(QT) / float(lat.sum()), "1/s")
res("safe_cost_fn_p50", p50["fn_safe"] / p50["fn_def"], "ratio")
res("safe_cost_sql_p50", p50["sql_safe"] / p50["sql_def"], "ratio")
rss_end = vm("VmRSS")
peak = vm("VmHWM")
res("peak_rss_mib", peak, "MiB")
# ---- untimed from here: stored record, exact answers, recall ----
cnt = int(db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"])
if cnt != N:
    why.append(f"count {cnt} != {N}")
mid = N // 2
got = db.query("sql", f"SELECT vec FROM Doc WHERE id = {mid}").to_list()
if len(got) != 1 or not np.allclose(np.asarray(got[0]["vec"], dtype=np.float32), D.rows(mid, mid + 1)[0], atol=1e-6):
    why.append("stored vector differs")
gt = D.exact_topk(QR)
rec = {}
for name, call in MODES:
    tot = 0.0
    for qi, q in enumerate(QR):
        r = call(q)
        ids = [rid_of(x[0]) for x in r] if name.startswith("fn") else [int(x["id"]) for x in r]
        if len(ids) != K:
            short += 1
        tot += len(set(ids) & gt[qi]) / K
    rec[name] = tot / len(QR)
    res(f"recall10_{name}", rec[name], "frac")
if short:
    why.append(f"{short} queries without exactly {K} hits")
for n in ("fn_safe", "sql_safe"):
    if rec[n] < 0.30:
        why.append(f"recall10_{n} {rec[n]:.3f} < 0.30")
engine = str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"])
try:
    quant = idx.get_quantization()
except Exception as e:
    quant = f"na({type(e).__name__})"
try:
    isz = idx.get_size()
except Exception as e:
    isz = f"na({type(e).__name__})"
db.close()
try:
    from arcadedb._build_info import SOURCE_COMMIT
except ImportError:
    SOURCE_COMMIT = ""
identity = {"backend": a.__backend__, "version": a.__version__, "engine": engine, "source_commit": SOURCE_COMMIT,
            "from_tree": os.path.abspath(a.__file__).startswith(TREE + os.sep)}
print("\nINFO identity " + json.dumps(identity, sort_keys=True), flush=True)


def heap_mib():
    """The maximum heap of the run: asked of the JVM after the close, or the native flag as passed."""
    if a.__backend__ == "jvm":
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    m = re.search(r"-Xmx(\d+)([mMgG])", os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""))
    return float(m.group(1)) * (1024 if m.group(2) in "gG" else 1) if m else 0.0


res("heap_max_mib", heap_mib(), "MiB")
print(f"\nINFO unit={UNIT} arm={ARM} n={N} d={DIM} dist={DIST} quant={quant} index_size={isz} nt={NT} nw={NW} hwm_reset={int(hwm_reset)} "
      f"rss_end_mib={rss_end:.0f}", flush=True)
shutil.rmtree(DBPATH, ignore_errors=True)
if not why:
    print(f"\nCHECK ok {UNIT}", flush=True)
else:
    print("\nINFO problem " + "; ".join(why), flush=True)
sys.stdout.flush()
