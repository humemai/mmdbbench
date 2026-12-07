#!/usr/bin/env python3
"""REMOVE WHEN: TA-6 (BACKLOG-bindings.md) is decided and the PR (ArcadeData/arcadedb-python issue 243, PR 244) is merged or dropped. PREPARED 2026-11-04, NOT RUN.
probe.py SHAPE: ONE fresh process on a JVM wheel tree (PYTHONPATH, EXPECT_TREE), UNTIMED orientation (no ab.py, no timed lock, one pass): what GraphBatch.create_vertices and GraphBatch.new_edges cost per row
for ONE property shape, 100,000 vertices and 100,000 edges (PR_N overrides n). SHAPE: list_floats (128 doubles, undeclared), list_strings (8 strings), dict (flat keys, a list, a nested map), datetime (naive, microseconds), scalar (an int: the control, engine bound).
Lines (stdout): INFO (tree, cfg), PATH (which path ran, from spies on GraphBatch._to_java_property_matrix and GraphBatch.new_edge), RESULT <shape>_create_vertices_us / <shape>_new_edges_us (us per row, row build excluded; the
call only; the edges flush at close, outside both figures), CHECK ok|FAIL (read-back: counts, and a sample of every 97th id plus the last compared with the source by Python type and value), cfg = `new` when type_conversion has json_bulk_tagged_ok (the PR), else `main`.
PATH reads `vertices=json-bulk` when no chunk used the property matrix and `vertices=matrix` when every chunk did; `new_edges=json-bulk` when no per-edge call ran, `per-edge` when every edge did."""
import datetime as dt
import os
import shutil
import sys
import tempfile
import time

import numpy as np

import arcadedb as a
from arcadedb import graph_batch as gbm
from arcadedb import type_conversion as tc

T = time.perf_counter
SHAPE = sys.argv[1] if len(sys.argv) > 1 else ""
N = int(os.environ.get("PR_N", "100000"))
CHUNK = 10_000
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-gb-shapes-probe-20261104/work/db"))
os.makedirs(WORK, exist_ok=True)
ST = {"pm": 0, "ne": 0}
EPOCH = dt.datetime(2026, 1, 1)


def value(shape, i, vecs):
    if shape == "list_floats":
        return vecs[i].tolist()
    if shape == "list_strings":
        return [f"w{i}-{k}" for k in range(8)]
    if shape == "dict":
        return {"a": i, "b": f"s{i}", "c": [i, i + 1, i + 2], "d": {"x": i * 0.5}}
    if shape == "datetime":
        return EPOCH + dt.timedelta(microseconds=i * 1_000_003 + 17)
    if shape == "scalar":
        return i
    raise SystemExit(f"probe.py: unknown shape {shape!r}")


def main():
    vecs = np.random.default_rng(7).random((N, 128)) * 1000.0 + 1e-3 if SHAPE == "list_floats" else None
    real_pm, real_ne = gbm.GraphBatch._to_java_property_matrix, gbm.GraphBatch.new_edge

    def pm(self, rows):
        ST["pm"] += 1
        return real_pm(self, rows)

    def ne(self, *args, **kwargs):
        ST["ne"] += 1
        return real_ne(self, *args, **kwargs)

    gbm.GraphBatch._to_java_property_matrix, gbm.GraphBatch.new_edge = pm, ne
    d = tempfile.mkdtemp(prefix="gbs-", dir=WORK)
    db = a.create_database(os.path.join(d, "db"))
    cfg = "new" if hasattr(tc, "json_bulk_tagged_ok") else "main"
    print(f"\nINFO tree={os.path.dirname(a.__file__)} backend={getattr(a, '__backend__', '?')} cfg={cfg} shape={SHAPE} n={N} chunk={CHUNK} expect={os.environ.get('EXPECT_TREE', '')}", flush=True)
    good = True
    try:
        db.command("sql", "CREATE VERTEX TYPE V")
        db.command("sql", "CREATE PROPERTY V.id INTEGER")
        db.command("sql", "CREATE EDGE TYPE E")
        vt = rt = 0.0
        rids = []
        with db.graph_batch(batch_size=CHUNK, commit_every=CHUNK, use_wal=True, parallel_flush=False) as gb:
            for s0 in range(0, N, CHUNK):
                t = T()
                rows = [{"id": i, "p": value(SHAPE, i, vecs)} for i in range(s0, min(N, s0 + CHUNK))]
                rt += T() - t
                t = T()
                rids.extend(gb.create_vertices("V", rows))
                vt += T() - t
            et = 0.0
            for s0 in range(0, N, CHUNK):
                idx = range(s0, min(N, s0 + CHUNK))
                t = T()
                props = [{"id": i, "p": value(SHAPE, i, vecs)} for i in idx]
                rt += T() - t
                t = T()
                gb.new_edges([rids[i] for i in idx], "E", [rids[(i + 1) % N] for i in idx], props)
                et += T() - t
        calls = -(-N // CHUNK)
        vpath = "json-bulk" if ST["pm"] == 0 else ("matrix" if ST["pm"] == calls else f"mixed({ST['pm']}/{calls})")
        epath = "json-bulk" if ST["ne"] == 0 else ("per-edge" if ST["ne"] == N else f"mixed({ST['ne']}/{N})")
        print(f"\nPATH shape={SHAPE} cfg={cfg} vertices={vpath} new_edges={epath} chunks={calls} property_matrix_calls={ST['pm']} new_edge_calls={ST['ne']}", flush=True)
        print(f"\nRESULT {SHAPE}_create_vertices_us {vt / N * 1e6:.9g} us cfg={cfg}", flush=True)
        print(f"\nRESULT {SHAPE}_new_edges_us {et / N * 1e6:.9g} us cfg={cfg}", flush=True)
        print(f"\nINFO rows_us={rt / (2 * N) * 1e6:.4g} (row build, both loops, per row)", flush=True)
        # read-back (untimed): counts, then a sample compared by type and value
        nv = int(db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"])
        ne_ = int(db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"])
        ids = sorted(set(range(0, N, 97)) | {N - 1})
        bad = []
        for kind, sql in (("V", "SELECT id, p FROM V WHERE id IN :ids"), ("E", "SELECT id, p FROM E WHERE id IN :ids")):
            got = {int(r["id"]): r["p"] for r in db.query("sql", sql, {"ids": ids}).to_list()}
            for i in ids:
                want = value(SHAPE, i, vecs)
                if i not in got or type(got[i]) is not type(want) or got[i] != want:
                    bad.append((kind, i))
        good = nv == N and ne_ == N and not bad
        print(f"\nINFO readback vertices={nv}/{N} edges={ne_}/{N} sampled={len(ids)} mismatches={len(bad)} first={bad[:3]}", flush=True)
    finally:
        try:
            db.close()
        finally:
            shutil.rmtree(d, ignore_errors=True)
    print(f"\n{'CHECK ok ' + SHAPE if good else 'CHECK FAIL ' + SHAPE}", flush=True)
    sys.exit(0 if good else 1)


try:
    main()
except SystemExit:
    raise
except BaseException as e:  # noqa: BLE001
    import traceback

    traceback.print_exc()
    print(f"\nCHECK FAIL exception {type(e).__name__}: {e}", flush=True)
    sys.exit(1)
