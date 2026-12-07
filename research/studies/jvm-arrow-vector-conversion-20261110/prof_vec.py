"""UNTIMED profile of insert_arrow with a vector column on the JVM wheel (REMOVE WHEN: the vector-conversion fix is merged).

usage: python -I prof_vec.py TREE OUT.json SHAPE MODE
  SHAPE l3d: Article(vid INTEGER, embedding ARRAY_OF_FLOATS 96), 2 warm-up + 10 calls x 10,000 rows (vertex type)
  SHAPE e2:  Product(pid INTEGER, views INTEGER, embedding ARRAY_OF_FLOATS 64), 1 warm-up + 2 calls x 50,000 rows
  SHAPE sc:  Reading (scalars only), 2 warm-up + 10 calls x 10,000 rows (control: no vector column)
  MODE wall:       perf_counter wrappers around dataframe._column_values, core._column_to_java and Database.insert_columns,
                   convert_python_to_java call counts, JVM heap (Runtime) and RssAnon between calls, then count + digest check
  MODE cprofile:   the measured calls under cProfile, top functions by tottime (a different regime from wall: only the ranking is used)
  MODE tracemalloc: the Python heap peak of ONE column conversion (_column_values then _column_to_java) of one batch
The data are the study's (arrow-vertex-durability-matched-20261110/glue_dur.py vec_matrix), the same rows in every mode. Nothing here is a timing claim:
the figures are for attribution and before/after of ONE tree against another, the parent runs the timed A/B.
"""

import cProfile
import gc
import hashlib
import json
import os
import pstats
import sys
import time
import tracemalloc

sys.dont_write_bytecode = True
PC = time.perf_counter
tree, out_path, shape, mode = sys.argv[1:5]
tree = os.path.abspath(tree)
sys.path.insert(0, tree)
import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402

import arcadedb as a  # noqa: E402
from arcadedb import core, dataframe  # noqa: E402

assert os.path.abspath(a.__file__).startswith(tree + os.sep), a.__file__
import jpype  # noqa: E402

SPEC = {
    "l3d": dict(type="Article", rows=10_000, calls=10, warm=2, dim=96, mul=257),
    "e2": dict(type="Product", rows=50_000, calls=2, warm=1, dim=64, mul=131),
    "sc": dict(type="Reading", rows=10_000, calls=10, warm=2, dim=0, mul=0),
}[shape]
T, ROWS, CALLS, WARM, DIM, MUL = (SPEC[k] for k in ("type", "rows", "calls", "warm", "dim", "mul"))


def vec_matrix(start, n, dim, mul):
    r = np.arange(start, start + n, dtype=np.int64)
    j = np.arange(dim, dtype=np.int64)
    return (((r[:, None] * mul + j[None, :] * 17) % 1000).astype(np.float32)) / np.float32(1000.0)


def table(start, n):
    r = np.arange(start, start + n, dtype=np.int64)
    if shape == "sc":
        return pa.table({"sid": r, "grp": r % 100, "val": (r % 1000) / 10.0, "flag": r % 7})
    d = {"pid": r, "views": r % 7} if shape == "e2" else {"vid": r}
    mat = vec_matrix(start, n, DIM, MUL)
    d = {k: pa.array(v) for k, v in d.items()}
    d["embedding"] = pa.FixedSizeListArray.from_arrays(pa.array(mat.reshape(-1), type=pa.float32()), DIM)
    return pa.table(d)


def rss_anon_kib():
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith("RssAnon:"):
                return int(line.split()[1])
    return -1




def heap():
    return int(RT.totalMemory() - RT.freeMemory()), int(RT.totalMemory())


db = a.create_database(os.environ["GLUE_DB"])
RT = jpype.JClass("java.lang.Runtime").getRuntime()
if os.environ.get("PROF_DISABLE_MATRIX") == "1":
    dataframe._float32_matrix = lambda pa, chunk: None  # the matrix route off in the SAME tree: the old to_pylist route, for a paired before/after
_mgmt = jpype.JClass("java.lang.management.ManagementFactory")
_tbean = jpype.JObject(_mgmt.getThreadMXBean(), jpype.JClass("com.sun.management.ThreadMXBean"))
_gcs = list(_mgmt.getGarbageCollectorMXBeans())


def alloc():
    return int(_tbean.getCurrentThreadAllocatedBytes())  # bytes the loading (calling) thread allocated on the Java heap


def gcstat():
    return sum(int(g.getCollectionCount()) for g in _gcs), sum(int(g.getCollectionTime()) for g in _gcs)


for t in (T, T + "W"):
    if shape == "l3d":
        stmts = [f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.vid INTEGER", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS"]
    elif shape == "e2":
        stmts = [f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.pid INTEGER", f"CREATE PROPERTY {t}.views INTEGER", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS"]
    else:
        stmts = [f"CREATE VERTEX TYPE {t}", f"CREATE PROPERTY {t}.sid LONG", f"CREATE PROPERTY {t}.grp INTEGER", f"CREATE PROPERTY {t}.val DOUBLE", f"CREATE PROPERTY {t}.flag INTEGER"]
    for s in stmts:
        db.command("sql", s)

# ---- wrappers (installed in every mode; they only count and read the clock)
acc = {"values": 0.0, "to_java": 0.0, "insert_columns": 0.0, "convert_calls": 0, "convert_s": 0.0}
orig_values, orig_to_java, orig_ic, orig_conv = dataframe._column_values, core._column_to_java, core.Database.insert_columns, core.convert_python_to_java


def w_values(*x, **k):
    t0 = PC()
    try:
        return orig_values(*x, **k)
    finally:
        acc["values"] += PC() - t0


def w_to_java(*x, **k):
    t0 = PC()
    try:
        return orig_to_java(*x, **k)
    finally:
        acc["to_java"] += PC() - t0


def w_ic(self, *x, **k):
    t0 = PC()
    try:
        return orig_ic(self, *x, **k)
    finally:
        acc["insert_columns"] += PC() - t0


def w_conv(v):
    acc["convert_calls"] += 1
    return orig_conv(v)


dataframe._column_values, core._column_to_java, core.Database.insert_columns, core.convert_python_to_java = w_values, w_to_java, w_ic, w_conv


result = {"shape": shape, "mode": mode, "tree": tree, "rows_per_call": ROWS, "calls": CALLS, "arm_version": getattr(a, "__version__", "?")}

if mode == "tracemalloc":
    # the Python heap peak of ONE insert_arrow batch (tracemalloc sees Python and numpy allocations, not the Java heap and not Arrow's pool)
    for k in range(WARM):
        db.insert_arrow(T + "W", table(10**9 + k * ROWS, ROWS))
    tb = table(0, ROWS)
    gc.collect()
    tracemalloc.start()
    tracemalloc.reset_peak()
    base = tracemalloc.get_traced_memory()[0]
    n = db.insert_arrow(T, tb)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert n == ROWS, n
    result.update(python_peak_mib=(peak - base) / 1048576, python_retained_mib=(cur - base) / 1048576, flat_buffer_mib=ROWS * DIM * 4 / 1048576)
else:
    prof = cProfile.Profile() if mode == "cprofile" else None
    # warm-up into the twin type, as the study does
    for k in range(WARM):
        db.insert_arrow(T + "W", table(10**9 + k * ROWS, ROWS))
    gc.collect()
    for key in acc:
        acc[key] = 0 if key == "convert_calls" else 0.0
    anon0 = rss_anon_kib()
    al0, gc0 = alloc(), gcstat()
    h0, c0 = heap()
    per = []
    total = 0.0
    for k in range(CALLS):
        tb = table(k * ROWS, ROWS)
        ha, _ = heap()
        v0, tj0, ic0 = acc["values"], acc["to_java"], acc["insert_columns"]
        if prof is not None:
            prof.enable()
        t0 = PC()
        n = db.insert_arrow(T, tb)
        dt = PC() - t0
        if prof is not None:
            prof.disable()
        assert n == ROWS, n
        hb, cb = heap()
        per.append(dict(wall_s=dt, values_s=acc["values"] - v0, to_java_s=acc["to_java"] - tj0, insert_columns_s=acc["insert_columns"] - ic0, heap_used_before_mib=ha / 1048576, heap_used_after_mib=hb / 1048576))
        total += dt
    anon1 = rss_anon_kib()
    al1, gc1 = alloc(), gcstat()
    h1, c1 = heap()
    RT.gc()
    hl, _ = heap()
    loaded = CALLS * ROWS
    result.update(
        wall_total_s=total,
        java_alloc_bytes_per_row=(al1 - al0) / (CALLS * ROWS), gc_count=gc1[0] - gc0[0], gc_ms=gc1[1] - gc0[1], matrix_disabled=os.environ.get('PROF_DISABLE_MATRIX') == '1',
        values_s=acc["values"], to_java_s=acc["to_java"], insert_columns_s=acc["insert_columns"], convert_calls=acc["convert_calls"],
        java_side_s=acc["insert_columns"] - acc["to_java"],
        other_python_s=total - acc["values"] - acc["insert_columns"],
        anon_growth_kib=anon1 - anon0, anon_bytes_per_row=(anon1 - anon0) * 1024 / loaded,
        heap_used_end_mib=h1 / 1048576, heap_committed_end_mib=c1 / 1048576, heap_live_after_gc_mib=hl / 1048576, heap_used_start_mib=h0 / 1048576,
        per_call=per,
    )
    if prof is not None:
        st = pstats.Stats(prof)
        rows = []
        for (fn, line, name), (cc, nc, tt, ct, _callers) in st.stats.items():
            rows.append(dict(func=f"{os.path.basename(fn)}:{line}:{name}", ncalls=nc, tottime_s=tt, cumtime_s=ct))
        rows.sort(key=lambda r: -r["tottime_s"])
        result["cprofile_top"] = rows[:14]
        result["cprofile_total_s"] = sum(r["tottime_s"] for r in rows)
    # count + digest through SQL, and through the Python API (a row's own vector bytes), before close and after reopen
    if mode == "wall" and shape != "sc":
        def digest(d):
            h, cnt = 0, 0
            for r in d.query("sql", f"SELECT {'vid' if shape == 'l3d' else 'pid'} AS k, embedding AS e FROM {T}").to_list():
                v = np.asarray(r["e"], dtype=np.float32)
                h ^= int.from_bytes(hashlib.sha256(int(r["k"]).to_bytes(8, "little") + v.tobytes()).digest()[:16], "little")
                cnt += 1
            return cnt, "%032x" % h
        result["digest_before_close"] = digest(db)
        db.close()
        db = a.open_database(os.environ["GLUE_DB"])
        result["digest_after_reopen"] = digest(db)
        # the expected digest from the generator, never from the database
        h = 0
        for k in range(CALLS):
            m = vec_matrix(k * ROWS, ROWS, DIM, MUL)
            for i in range(ROWS):
                h ^= int.from_bytes(hashlib.sha256(int(k * ROWS + i).to_bytes(8, "little") + m[i].tobytes()).digest()[:16], "little")
        result["digest_expected"] = (CALLS * ROWS, "%032x" % h)

with open(out_path, "w") as f:
    json.dump(result, f, indent=1)
print("prof_vec: wrote", out_path, "mode", mode, "shape", shape)
os._exit(0)
