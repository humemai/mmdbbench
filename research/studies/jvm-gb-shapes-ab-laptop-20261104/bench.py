#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-gb-shapes-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 244 (issue 243).
bench.py UNIT: ONE fresh process on the JVM wheel (JPype). UNIT is one property shape of `GraphBatch.create_vertices` and `GraphBatch.new_edges` (the same value goes on every vertex and every edge, built per row):
  list_floats   128 doubles, undeclared (n 20,000)      list_strings  8 strings (n 20,000)      dict  {a: int, b: str, c: [3 ints], d: {x: float}} (n 20,000)      datetime  naive, microseconds (n 20,000)
  scalar        one int (n 100,000): the CONTROL, engine bound, on the bulk path on both arms
Per pass (a fresh database, schema `V(id INTEGER)`, `E` undeclared, graph_batch(batch_size=5000, commit_every=5000, use_wal=True, parallel_flush=False)): n vertices in chunks of 5,000 rows (one create_vertices call per chunk), then n edges (rid i to rid i+1, wrapping), one new_edges call per 5,000 edges, then close.
One untimed warm-up pass, then BV_REPS (5) timed passes; every figure is the median of the timed passes, microseconds per row (lower is better):
  vertices_us  the create_vertices calls (row build excluded)          edges_us  the new_edges calls (row build excluded; the buffer's own flushes inside the calls are included, the final flush at close is not)
  wall_us      create_vertices + new_edges + close, row build excluded, per vertex (the graph_batch wall; the CONTROL on `scalar`, INFO on the shapes)
  rows_us      the row builds (INFO)
Every RESULT row ends with cfg=<new|main>, read inside the process: `new` when arcadedb.type_conversion has json_bulk_tagged_ok (the PR), else `main`. `CHECK ok <unit>` is printed only when (untimed): the package and the bridge jar were loaded from the arm's tree; every pass stored n vertices and n edges and a sample
(every 97th id plus the last) reads back equal to the source by Python type and value, from both types; and the PATH proof holds (spies on GraphBatch._to_java_property_matrix and GraphBatch.new_edge): `scalar` takes the bulk path on both arms; list_floats takes the property matrix in every chunk and new_edge for every edge on BOTH arms (a list of only numbers keeps main's path in the PR); the other shapes take the property matrix and new_edge on `main`, and neither on `new`.
Env: BV_SCALE (multiplies n; dry runs use 0.05), BV_REPS, BENCH_WORK, EXPECT_TREE (set by py.sh)."""
import datetime as dt
import gc
import os
import shutil
import statistics
import sys
import tempfile
import time

import numpy as np

import arcadedb as a
from arcadedb import graph_batch as gbm
from arcadedb import type_conversion as tc

T = time.perf_counter
SCALE = float(os.environ.get("BV_SCALE", "1"))
REPS = int(os.environ.get("BV_REPS", "5"))
CHUNK_BASE = 5_000
N_BASE = {"list_floats": 20_000, "list_strings": 20_000, "dict": 20_000, "datetime": 20_000, "scalar": 100_000}
UNIT = sys.argv[1] if len(sys.argv) > 1 else ""
if UNIT not in N_BASE:
    raise SystemExit(f"bench.py: unit {UNIT!r} is not one of {sorted(N_BASE)}")
N = max(200, int(N_BASE[UNIT] * SCALE))
CHUNK = CHUNK_BASE if SCALE >= 1 else max(100, int(CHUNK_BASE * SCALE))
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-gb-shapes-ab-laptop-20261104/work/db"))
os.makedirs(WORK, exist_ok=True)
EPOCH = dt.datetime(2026, 1, 1)
ok = True
CFG = "unset"
ST = {"pm": 0, "ne": 0}
VECS = np.random.default_rng(7).random((N, 128)) * 1000.0 + 1e-3 if UNIT == "list_floats" else None


def value(i):
    if UNIT == "list_floats":
        return VECS[i].tolist()
    if UNIT == "list_strings":
        return [f"w{i}-{k}" for k in range(8)]
    if UNIT == "dict":
        return {"a": i, "b": f"s{i}", "c": [i, i + 1, i + 2], "d": {"x": i * 0.5}}
    if UNIT == "datetime":
        return EPOCH + dt.timedelta(microseconds=i * 1_000_003 + 17)
    return i


def check(cond, what):
    global ok
    if not cond:
        ok = False
        print(f"\nCHECK FAIL {what}", flush=True)


def install_spies():
    real_pm, real_ne = gbm.GraphBatch._to_java_property_matrix, gbm.GraphBatch.new_edge

    def pm(self, rows):
        ST["pm"] += 1
        return real_pm(self, rows)

    def ne(self, *args, **kwargs):
        ST["ne"] += 1
        return real_ne(self, *args, **kwargs)

    gbm.GraphBatch._to_java_property_matrix, gbm.GraphBatch.new_edge = pm, ne


def make_db(path):
    db = a.create_database(path)  # starts the JVM on the first call
    db.command("sql", "CREATE VERTEX TYPE V")
    db.command("sql", "CREATE PROPERTY V.id INTEGER")
    db.command("sql", "CREATE EDGE TYPE E")
    return db


def load(db):
    vt = et = rt = 0.0
    rids = []
    t_all = T()
    with db.graph_batch(batch_size=CHUNK, commit_every=CHUNK, use_wal=True, parallel_flush=False) as gb:
        for s0 in range(0, N, CHUNK):
            idx = range(s0, min(N, s0 + CHUNK))
            t = T()
            rows = [{"id": i, "p": value(i)} for i in idx]
            rt += T() - t
            t = T()
            rids.extend(gb.create_vertices("V", rows))
            vt += T() - t
        for s0 in range(0, N, CHUNK):
            idx = range(s0, min(N, s0 + CHUNK))
            t = T()
            props = [{"id": i, "p": value(i)} for i in idx]
            srcs = [rids[i] for i in idx]
            dsts = [rids[(i + 1) % N] for i in idx]
            rt += T() - t
            t = T()
            gb.new_edges(srcs, "E", dsts, props)
            et += T() - t
    return T() - t_all, vt, et, rt


def readback(db):
    """Untimed: both counts, then a sample of ids (every 97th plus the last) read back from V and E and compared with the source by Python type and value."""
    nv = int(db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"])
    ne_ = int(db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"])
    ids = sorted(set(range(0, N, 97)) | {N - 1})
    bad = 0
    for sql in ("SELECT id, p FROM V WHERE id IN :ids", "SELECT id, p FROM E WHERE id IN :ids"):
        got = {int(r["id"]): r["p"] for r in db.query("sql", sql, {"ids": ids}).to_list()}
        for i in ids:
            want = value(i)
            if i not in got or type(got[i]) is not type(want) or got[i] != want:
                bad += 1
    return nv == N and ne_ == N and bad == 0, f"vertices={nv}/{N} edges={ne_}/{N} sampled={len(ids)}x2 mismatches={bad}"


def one_pass(tag):
    d = tempfile.mkdtemp(prefix=f"gbs-{tag}-", dir=WORK)
    db = None
    try:
        db = make_db(os.path.join(d, "db"))
        ST["pm"] = ST["ne"] = 0
        gc.collect()
        wall, vt, et, rt = load(db)
        st = dict(ST)
        good, what = readback(db)
        return wall, vt, et, rt, st, good, what
    finally:
        if db is not None:
            try:
                db.close()
            except Exception as e:  # noqa: BLE001
                print(f"\nINFO close failed: {type(e).__name__}: {e}", flush=True)
        shutil.rmtree(d, ignore_errors=True)


def main():
    global CFG
    install_spies()
    tree = os.path.dirname(a.__file__)
    want = os.environ.get("EXPECT_TREE", "")
    pd = tempfile.mkdtemp(prefix="gbs-cfg-", dir=WORK)
    probe = make_db(os.path.join(pd, "db"))  # the JVM must run before the bridge class can be located
    import jpype

    cls = jpype.JClass("com.arcadedb.python.VertexBatcher")
    jar = str(cls.class_.getProtectionDomain().getCodeSource().getLocation().getPath())
    probe.close()
    shutil.rmtree(pd, ignore_errors=True)
    CFG = "new" if hasattr(tc, "json_bulk_tagged_ok") else "main"
    print(f"\nINFO arm tree={tree} backend={getattr(a, '__backend__', '?')} cfg={CFG} unit={UNIT} n={N} chunk={CHUNK} reps={REPS} file={a.__file__} bridge={jar}", flush=True)
    check(bool(want) and os.path.realpath(tree) == os.path.realpath(want + "/arcadedb"), f"package imported from {tree}, not from the arm's tree {want}")
    check(bool(want) and os.path.realpath(jar) == os.path.realpath(want + "/arcadedb/jars/arcadedb-python-bridge.jar"), f"bridge jar loaded from {jar}, not from the arm's tree {want}")
    check(getattr(a, "__backend__", "jvm") == "jvm", "not the JVM backend")
    calls = -(-N // CHUNK)
    figs = {k: [] for k in ("vertices", "edges", "wall", "rows")}
    for p in range(REPS + 1):
        wall, vt, et, rt, st, good, what = one_pass(str(p))
        check(good, f"pass {p}: stored values differ from the source: {what}")
        if UNIT == "scalar" or (CFG == "new" and UNIT != "list_floats"):  # list_floats keeps main's matrix path in the PR
            path_ok = st["pm"] == 0 and st["ne"] == 0
        else:
            path_ok = st["pm"] == calls and st["ne"] == N
        check(path_ok, f"pass {p}: PATH chunks={calls} property_matrix_calls={st['pm']} new_edge_calls={st['ne']} edges={N} cfg={CFG}")
        if p == 0:
            vp = "json-bulk" if st["pm"] == 0 else ("matrix" if st["pm"] == calls else "mixed")
            ep = "json-bulk" if st["ne"] == 0 else ("per-edge" if st["ne"] == N else "mixed")
            print(f"\nPATH {UNIT} cfg={CFG} vertices={vp} new_edges={ep} chunks={calls} property_matrix_calls={st['pm']} new_edge_calls={st['ne']} readback: {what}", flush=True)
            continue  # warm-up pass: not a figure
        figs["vertices"].append(vt / N * 1e6)
        figs["edges"].append(et / N * 1e6)
        figs["wall"].append((wall - rt) / N * 1e6)
        figs["rows"].append(rt / (2 * N) * 1e6)
    for kind in ("vertices", "edges", "wall", "rows"):
        print(f"\nRESULT {kind}_us {statistics.median(figs[kind]):.9g} us cfg={CFG}", flush=True)
    for kind in ("vertices", "edges"):
        print(f"\nINFO {kind}_us passes: " + " ".join(f"{v:.2f}" for v in figs[kind]), flush=True)
    if ok:
        print(f"\nCHECK ok {UNIT}", flush=True)


try:
    main()
except BaseException as e:  # noqa: BLE001
    import traceback

    traceback.print_exc()
    print(f"\nCHECK FAIL exception {type(e).__name__}: {e}", flush=True)
    sys.exit(1)
