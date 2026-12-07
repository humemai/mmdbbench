#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-create-vertices-jarray-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 221.
bench.py UNIT: ONE fresh process on the JVM wheel (JPype). UNIT is one of the paper-ingest probe's three `GraphBatch.create_vertices` shapes (../paper-ingest-probes-20261104/probe_vertices.py, same sizes, same graph_batch options):
  l3d_sift  dim 128, n 30,000, batch 10,000 (one create_vertices call per 10,000 rows), values 0..255, type Article(vid INTEGER UNIQUE_HASH, embedding ARRAY_OF_FLOATS)
  l3d_deep  dim  96, n 30,000, batch 10,000, standard normal float32
  e2_64     dim  64, n 20,000, batch  5,000, ONE create_vertices call for all rows, standard normal float32, Product(pid, views, embedding), bidirectional graph_batch
Two variants per unit, each loaded into a FRESH database: `harness` (the paper harness's shape: `arcadedb.to_java_float_array(vec)` per vector = a JPype float[]; the PR changes this path) and `ndarray` (a float32 ndarray row; the CONTROL, the PR must not move it).
One untimed warm-up pass (both variants), then BV_REPS (5) timed passes; the variant order alternates between passes. Figures (us per vertex, lower is better, median over the timed passes):
  harness_load_us / ndarray_load_us   create_vertices + graph_batch close, the row build NOT included (the GATING figure and its control)
  harness_rows_us / ndarray_rows_us   the row build (to_java_float_array per vector for harness; INFO, identical in both arms by construction)
  harness_total_us / ndarray_total_us row build + load (INFO)
Every RESULT row ends with cfg=<new|main>, read inside the process: `new` when is_vector_candidate accepts a JPype float[] (the PR), `main` when not. `CHECK ok <unit>` is printed only when (untimed): the package was imported from the arm's tree; every pass stored n vertices and a sample (every 97th id plus the last)
reads back bit-equal to the float32 source; and the PATH proof holds (spies on graph_batch.split_float_vectors and GraphBatch._to_java_property_matrix): ndarray takes the float32 matrix in every chunk on both arms; harness takes it in every chunk on `new`
and takes the property matrix in every chunk (the split never runs) on `main`.
Env: BV_SCALE (multiplies n; dry runs use 0.05), BV_REPS, BENCH_WORK, EXPECT_TREE (set by py.sh)."""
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

T = time.perf_counter
SCALE = float(os.environ.get("BV_SCALE", "1"))
REPS = int(os.environ.get("BV_REPS", "5"))
SHAPES = {
    "l3d_sift": dict(dim=128, n=30_000, batch=10_000, one_call=False, gen="int", type="Article", idp="vid", extra=False),
    "l3d_deep": dict(dim=96, n=30_000, batch=10_000, one_call=False, gen="normal", type="Article", idp="vid", extra=False),
    "e2_64": dict(dim=64, n=20_000, batch=5_000, one_call=True, gen="normal", type="Product", idp="pid", extra=True),
}
UNIT = sys.argv[1] if len(sys.argv) > 1 else ""
if UNIT not in SHAPES:
    raise SystemExit(f"bench.py: unit {UNIT!r} is not one of {sorted(SHAPES)}")
SH = dict(SHAPES[UNIT])
SH["n"] = max(100, int(SH["n"] * SCALE))
if SCALE < 1:
    SH["batch"] = max(100, int(SH["batch"] * SCALE))
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-create-vertices-jarray-ab-laptop-20261104/work/db"))
os.makedirs(WORK, exist_ok=True)
ok = True
CFG = "unset"
ST = {"split": 0, "taken": 0, "pm": 0}


def check(cond, what):
    global ok
    if not cond:
        ok = False
        print(f"\nCHECK FAIL {what}", flush=True)


def install_spies():
    real_split, real_pm = gbm.split_float_vectors, gbm.GraphBatch._to_java_property_matrix

    def split(*args, **kwargs):
        ST["split"] += 1
        r = real_split(*args, **kwargs)
        if r is not None:
            ST["taken"] += 1
        return r

    def pm(self, rows):
        ST["pm"] += 1
        return real_pm(self, rows)

    gbm.split_float_vectors = split
    gbm.GraphBatch._to_java_property_matrix = pm


def make_vecs():
    rng = np.random.default_rng(7)
    n, dim = SH["n"], SH["dim"]
    if SH["gen"] == "int":
        return rng.integers(0, 256, size=(n, dim)).astype(np.float32)
    return rng.standard_normal(size=(n, dim)).astype(np.float32)


def make_row(variant, vecs, j):
    emb = a.to_java_float_array(vecs[j]) if variant == "harness" else vecs[j]
    if SH["extra"]:
        return {"pid": j, "views": 0, "embedding": emb}
    return {SH["idp"]: j, "embedding": emb}


def make_db(path):
    db = a.create_database(path)  # starts the JVM on the first call
    t, idp = SH["type"], SH["idp"]
    db.command("sql", f"CREATE VERTEX TYPE {t}")
    db.command("sql", f"CREATE PROPERTY {t}.{idp} INTEGER")
    if SH["extra"]:
        db.command("sql", f"CREATE PROPERTY {t}.views INTEGER")
    db.command("sql", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
    db.command("sql", f"CREATE INDEX ON {t} ({idp}) UNIQUE_HASH")
    return db


def load(db, variant, vecs):
    n, b = SH["n"], SH["batch"]
    opts = dict(batch_size=b, commit_every=b, use_wal=True)
    if SH["extra"]:
        opts.update(bidirectional=True, expected_edge_count=3 * n)
    per_call = n if SH["one_call"] else b
    t_rows = 0.0
    t0 = T()
    with db.graph_batch(**opts) as gb:
        for s0 in range(0, n, per_call):
            t = T()
            rows = [make_row(variant, vecs, j) for j in range(s0, min(n, s0 + per_call))]
            t_rows += T() - t
            gb.create_vertices(SH["type"], rows)
    return T() - t0, t_rows


def readback(db, vecs):
    """Untimed: count, then a sample of ids (every 97th plus the last) read back and compared bit for bit with the float32 source."""
    n, t, idp = SH["n"], SH["type"], SH["idp"]
    cnt = int(db.query("sql", f"SELECT count(*) AS c FROM {t}").to_list()[0]["c"])
    ids = sorted(set(range(0, n, 97)) | {n - 1})
    rows = db.query("sql", f"SELECT {idp} AS k, embedding FROM {t} WHERE {idp} IN :ids", {"ids": ids}).to_list()
    got = {int(r["k"]): np.asarray(list(r["embedding"]), dtype=np.float32) for r in rows}
    bad = [k for k in ids if k not in got or got[k].shape != vecs[k].shape or not np.array_equal(got[k], vecs[k])]
    return cnt == n and len(got) == len(ids) and not bad, f"count={cnt}/{n} sampled={len(got)}/{len(ids)} mismatches={len(bad)}"


def one_pass(variant, vecs, tag):
    d = tempfile.mkdtemp(prefix=f"bv-{tag}-", dir=WORK)
    db = None
    try:
        db = make_db(os.path.join(d, "db"))
        for k in ST:
            ST[k] = 0
        gc.collect()
        wall, t_rows = load(db, variant, vecs)
        st = dict(ST)
        good, what = readback(db, vecs)
        return wall, t_rows, st, good, what
    finally:
        if db is not None:
            try:
                db.close()
            except Exception as e:  # noqa: BLE001
                print(f"\nINFO close failed: {type(e).__name__}: {e}", flush=True)
        shutil.rmtree(d, ignore_errors=True)


def main():
    global CFG
    vecs = make_vecs()
    install_spies()
    tree = os.path.dirname(a.__file__)
    want = os.environ.get("EXPECT_TREE", "")
    # the JVM starts at the first create_database; the candidate test needs it
    pd = tempfile.mkdtemp(prefix="bv-cfg-", dir=WORK)
    probe = make_db(os.path.join(pd, "db"))
    from arcadedb import type_conversion as tc

    CFG = "new" if tc.is_vector_candidate(a.to_java_float_array(vecs[0])) else "main"
    probe.close()
    shutil.rmtree(pd, ignore_errors=True)
    print(f"\nINFO arm tree={tree} backend={getattr(a, '__backend__', '?')} cfg={CFG} unit={UNIT} n={SH['n']} dim={SH['dim']} batch={SH['batch']} reps={REPS} file={a.__file__}", flush=True)
    check(bool(want) and os.path.realpath(tree) == os.path.realpath(want + "/arcadedb"), f"package imported from {tree}, not from the arm's tree {want}")
    check(getattr(a, "__backend__", "jvm") == "jvm", "not the JVM backend")
    n_chunks = 1 if SH["one_call"] else -(-SH["n"] // SH["batch"])
    figs = {v: {"load": [], "rows": [], "total": []} for v in ("harness", "ndarray")}
    for p in range(REPS + 1):
        order = ("harness", "ndarray") if p % 2 == 0 else ("ndarray", "harness")
        for variant in order:
            wall, t_rows, st, good, what = one_pass(variant, vecs, f"{p}{variant[0]}")
            check(good, f"pass {p} {variant}: stored vectors differ from the float32 source: {what}")
            calls = n_chunks  # one create_vertices call per chunk; every call is one chunk (graph_batch._BULK_CHUNK is 100,000 rows)
            if variant == "ndarray" or CFG == "new":
                path_ok = st["taken"] == calls and st["pm"] == 0
            else:
                path_ok = st["taken"] == 0 and st["pm"] == calls
            check(path_ok, f"pass {p} {variant}: PATH calls={calls} split={st['split']} taken={st['taken']} property_matrix={st['pm']} cfg={CFG}")
            if p == 0:
                print(f"\nPATH {UNIT} variant={variant} cfg={CFG} calls={calls} split_calls={st['split']} split_taken={st['taken']} property_matrix_calls={st['pm']} readback: {what}", flush=True)
                continue  # warm-up pass: not a figure
            n = SH["n"]
            figs[variant]["load"].append((wall - t_rows) / n * 1e6)
            figs[variant]["rows"].append(t_rows / n * 1e6)
            figs[variant]["total"].append(wall / n * 1e6)
    for variant in ("harness", "ndarray"):
        for kind in ("load", "rows", "total"):
            vals = figs[variant][kind]
            print(f"\nRESULT {variant}_{kind}_us {statistics.median(vals):.9g} us cfg={CFG}", flush=True)
    for variant in ("harness", "ndarray"):
        print(f"\nINFO {variant} load_us passes: " + " ".join(f"{v:.2f}" for v in figs[variant]["load"]), flush=True)
    if ok:
        print(f"\nCHECK ok {UNIT}", flush=True)


try:
    main()
except BaseException as e:  # noqa: BLE001
    import traceback

    traceback.print_exc()
    print(f"\nCHECK FAIL exception {type(e).__name__}: {e}", flush=True)
    sys.exit(1)
