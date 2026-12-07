"""Probe 1 (UNTIMED, orientation): how float vectors travel in GraphBatch.create_vertices, native vs JVM wheel, at the shapes the l3d and e2 lanes use.

Question: does native create_vertices send float vectors as JSON text (ndarray.tolist() written by json.dumps) where the JVM build sends a
binary float32 matrix, and does the harness's own call shape (a JArray(JFloat) per vector from to_java_float_array) take the binary path on
the JVM wheel at all? See README.md for what each PATH outcome means.

Shapes (read from benchmarks/experiments of humemai/arcadedb-embedded-python at main 4cdf7815dd, and PR #554):
  l3d_sift  dim 128 (SIFT: integer-valued float32), BATCH 10_000, one create_vertices call per batch, graph_batch(batch_size=B, commit_every=B, use_wal=True),
            type Article(vid INTEGER, embedding ARRAY_OF_FLOATS) + UNIQUE_HASH index on vid created before the load, rows {"vid", "embedding": to_java_float_array(vec)}
  l3d_deep  the same at dim 96 (deep10m: normal float32)
  e2_64     dim 64, BATCH 5_000, ONE create_vertices call with every row, graph_batch(batch_size=B, commit_every=B, bidirectional=True, expected_edge_count, use_wal=True),
            type Product(pid INTEGER, views INTEGER, embedding ARRAY_OF_FLOATS) + UNIQUE_HASH on pid, rows {"pid", "views": 0, "embedding": ...}. No edges here: vertices only.
Variants per shape: harness (to_java_float_array per vector, as the lanes do), ndarray (a 1-D float32 row of one 2-D array), list (row.tolist()), plus
columns_2d (db.insert_columns with the whole 2-D float32 matrix, the existing binary path, REFERENCE only: a different API, not a mandatory CHECK).

Env: PROBE_N (vertices per l3d shape, default 30000), PROBE_N_E2 (default 20000), PROBE_SHAPES (comma list), PROBE_VARIANTS (comma list).
Run: uv run --no-project --with <wheel> --with numpy==2.5.4 python -I probe_vertices.py   (see run.sh for the pinned form)
"""
import importlib.util
import json
import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("probe_common", os.path.join(_here, "_common.py"))
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

import numpy as np  # noqa: E402

import arcadedb  # noqa: E402

BACKEND = arcadedb.__backend__
N1 = int(os.environ.get("PROBE_N", "30000"))
N2 = int(os.environ.get("PROBE_N_E2", "20000"))
SHAPES = {
    "l3d_sift": dict(dim=128, n=N1, batch=10_000, one_call=False, gen="int", type="Article", idp="vid", extra=False),
    "l3d_deep": dict(dim=96, n=N1, batch=10_000, one_call=False, gen="normal", type="Article", idp="vid", extra=False),
    "e2_64": dict(dim=64, n=N2, batch=5_000, one_call=True, gen="normal", type="Product", idp="pid", extra=True),
}
VARIANTS = ("harness", "ndarray", "list", "columns_2d")
MANDATORY = ("harness", "ndarray", "list")
want_shapes = [s for s in os.environ.get("PROBE_SHAPES", ",".join(SHAPES)).split(",") if s]
want_variants = [v for v in os.environ.get("PROBE_VARIANTS", ",".join(VARIANTS)).split(",") if v]

ST = {}


def st_reset():
    ST.clear()
    ST.update(active=False, cv_calls=0, enc_s=0.0, enc_calls=0, chars=0, f_tags=0, b_tags=0, call_s=0.0,
              bulk_none=0, bulk_ok=0, bulk_s=0.0, split_calls=0, split_taken=0, split_s=0.0, matrix_bytes=0,
              pm_calls=0, pm_s=0.0, json_calls=0, json_chars=0)


st_reset()
RUN = None
RAW_ENC = None  # the unwrapped text encoder of the native wheel (extras._enc)


def instrument_native():
    """Wrap the native encoder entry points. Wrapping only observes: arguments and results pass through unchanged."""
    global RAW_ENC
    from arcadedb._native import extras

    orig_enc, orig_call, orig_cv = extras._enc, extras._call, extras.NativeGraphBatch.create_vertices
    RAW_ENC = orig_enc

    def enc(value):
        t = C.now()
        s = orig_enc(value)
        d = C.now() - t
        if ST["active"]:
            ST["enc_s"] += d
            ST["enc_calls"] += 1
            ST["chars"] += len(s)
            ST["f_tags"] += s.count('["F",')
            ST["b_tags"] += s.count('["B",') + s.count('["BL",')
        return s

    def call(prefix, name, *a):
        t = C.now()
        r = orig_call(prefix, name, *a)
        if ST["active"] and name == "arcadedb_n_gb":
            ST["call_s"] += C.now() - t
        return r

    def cv(self, type_name, rows):
        ST["active"] = True
        ST["cv_calls"] += 1
        try:
            return orig_cv(self, type_name, rows)
        finally:
            ST["active"] = False

    extras._enc, extras._call = enc, call
    extras.NativeGraphBatch.create_vertices = cv


def instrument_jvm():
    from arcadedb import graph_batch as gbm

    GB = gbm.GraphBatch
    orig_bulk, orig_split = GB._create_vertices_json_bulk, gbm.split_float_vectors
    orig_pm, orig_cv, orig_dumps = GB._to_java_property_matrix, GB.create_vertices, json.dumps

    def bulk(self, type_name, rows):
        t = C.now()
        r = orig_bulk(self, type_name, rows)
        ST["bulk_s"] += C.now() - t
        ST["bulk_none" if r is None else "bulk_ok"] += 1
        return r

    def split(java_db, type_name, rows, declared=None):
        t = C.now()
        r = orig_split(java_db, type_name, rows, declared)
        ST["split_s"] += C.now() - t
        ST["split_calls"] += 1
        if r is not None:
            ST["split_taken"] += 1
            ST["matrix_bytes"] += len(rows) * 4 * sum(len(rows[0][str(nm)]) for nm in r[1])
        return r

    def pm(self, rows):
        t = C.now()
        r = orig_pm(self, rows)
        ST["pm_s"] += C.now() - t
        ST["pm_calls"] += 1
        return r

    def dumps(*a, **k):
        s = orig_dumps(*a, **k)
        if ST["active"]:
            ST["json_calls"] += 1
            ST["json_chars"] += len(s)
        return s

    def cv(self, type_name, rows):
        ST["active"] = True
        ST["cv_calls"] += 1
        try:
            return orig_cv(self, type_name, rows)
        finally:
            ST["active"] = False

    GB._create_vertices_json_bulk, gbm.split_float_vectors, GB._to_java_property_matrix = bulk, split, pm
    GB.create_vertices, json.dumps = cv, dumps


def make_vecs(shape, seed=7):
    rng = np.random.default_rng(seed)
    n, dim = shape["n"], shape["dim"]
    if shape["gen"] == "int":
        return rng.integers(0, 256, size=(n, dim)).astype(np.float32)
    return rng.standard_normal(size=(n, dim)).astype(np.float32)


def make_row(variant, shape, vecs, j):
    if variant == "harness":
        emb = arcadedb.to_java_float_array(vecs[j])
    elif variant == "ndarray":
        emb = vecs[j]
    else:
        emb = vecs[j].tolist()
    row = {shape["idp"]: j, "embedding": emb}
    if shape["extra"]:
        row = {"pid": j, "views": 0, "embedding": emb}
    return row


def make_db(run, shape, tag):
    db, d = run.new_db(arcadedb, tag)
    t, idp = shape["type"], shape["idp"]
    db.command("sql", f"CREATE VERTEX TYPE {t}")
    db.command("sql", f"CREATE PROPERTY {t}.{idp} INTEGER")
    if shape["extra"]:
        db.command("sql", f"CREATE PROPERTY {t}.views INTEGER")
    db.command("sql", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
    db.command("sql", f"CREATE INDEX ON {t} ({idp}) UNIQUE_HASH")
    return db, d


def load_graph_batch(db, shape, variant, vecs):
    n, b = shape["n"], shape["batch"]
    opts = dict(batch_size=b, commit_every=b, use_wal=True)
    if shape["extra"]:
        opts.update(bidirectional=True, expected_edge_count=3 * n)
    per_call = n if shape["one_call"] else b
    t_rows = 0.0
    t0 = C.now()
    with db.graph_batch(**opts) as gb:
        for s0 in range(0, n, per_call):
            t = C.now()
            rows = [make_row(variant, shape, vecs, j) for j in range(s0, min(n, s0 + per_call))]
            t_rows += C.now() - t
            gb.create_vertices(shape["type"], rows)
    return C.now() - t0, t_rows


def load_columns(db, shape, vecs):
    n = shape["n"]
    cols = {shape["idp"]: np.arange(n, dtype=np.int64), "embedding": vecs}
    if shape["extra"]:
        cols["views"] = np.zeros(n, dtype=np.int64)
    t0 = C.now()
    db.insert_columns(shape["type"], cols, commit_every=shape["batch"])
    return C.now() - t0, 0.0


def readback(db, shape, vecs):
    """Count, then a sample of ids (every 97th plus the last) read back and compared bit for bit with the float32 source."""
    n, t, idp = shape["n"], shape["type"], shape["idp"]
    try:
        cnt = int(db.query("sql", f"SELECT count(*) AS c FROM {t}").to_list()[0]["c"])
        ids = sorted(set(range(0, n, 97)) | {n - 1})
        rows = db.query("sql", f"SELECT {idp} AS k, embedding FROM {t} WHERE {idp} IN :ids", {"ids": ids}).to_list()
        got = {int(r["k"]): np.asarray(list(r["embedding"]), dtype=np.float32) for r in rows}
        bad = [k for k in ids if k not in got or got[k].shape != vecs[k].shape or not np.array_equal(got[k], vecs[k])]
        return cnt == n and len(got) == len(ids) and not bad, f"count={cnt}/{n} sampled={len(got)}/{len(ids)} mismatches={len(bad)}"
    except Exception as e:  # noqa: BLE001
        return False, f"readback error {type(e).__name__}: {e}"


def label_native():
    if ST["f_tags"] or ST["b_tags"]:
        kind = "binary side buffer" if ST["b_tags"] and not ST["f_tags"] else "F-tagged float list as JSON text" if ST["f_tags"] else "mixed"
    else:
        kind = "plain JSON number list (no tags)"
    return kind


def label_jvm():
    if ST["split_taken"]:
        return "json-bulk + binary float32 matrix (split_float_vectors)"
    if ST["bulk_none"] and not ST["bulk_ok"]:
        return "json-bulk DECLINED -> _to_java_property_matrix (per-value Java marshalling)"
    if ST["bulk_none"]:
        return "mixed: some chunks declined to the property matrix"
    return "json-bulk, vectors as JSON text (no matrix)"


def report(shape_name, shape, variant, wall, t_rows):
    n = shape["n"]
    if variant == "columns_2d":
        print(f"PATH vertices wheel={BACKEND} shape={shape_name} variant={variant} api=insert_columns (REFERENCE, whole 2-D float32 matrix)", flush=True)
    elif BACKEND == "native":
        print(f"PATH vertices wheel=native shape={shape_name} variant={variant} create_vertices_calls={ST['cv_calls']} encoder={label_native()} "
              f"enc_calls={ST['enc_calls']} text_chars={ST['chars']} text_bytes_per_vertex={ST['chars'] / n:.0f} f_tags={ST['f_tags']} b_tags={ST['b_tags']} "
              f"enc_us_per_vertex={ST['enc_s'] / n * 1e6:.2f} crossing_us_per_vertex={ST['call_s'] / n * 1e6:.2f}", flush=True)
    else:
        mat = ST["matrix_bytes"]
        print(f"PATH vertices wheel=jvm shape={shape_name} variant={variant} create_vertices_calls={ST['cv_calls']} encoder={label_jvm()} "
              f"bulk_ok={ST['bulk_ok']} bulk_none={ST['bulk_none']} split_calls={ST['split_calls']} split_taken={ST['split_taken']} "
              f"matrix_bytes={mat} json_chars={ST['json_chars']} property_matrix_calls={ST['pm_calls']} "
              f"split_us_per_vertex={ST['split_s'] / n * 1e6:.2f} property_matrix_us_per_vertex={ST['pm_s'] / n * 1e6:.2f}", flush=True)
    print(f"RESULT vertices wheel={BACKEND} shape={shape_name} variant={variant} n={n} dim={shape['dim']} wall_s={wall:.3f} rows_build_us_per_vertex={t_rows / n * 1e6:.2f} "
          f"load_us_per_vertex={(wall - t_rows) / n * 1e6:.2f} total_us_per_vertex={wall / n * 1e6:.2f} gc_collections={RUN.gc_n} gc_ms={RUN.gc_s * 1e3:.1f}", flush=True)


def micro_bytes(shape_name, shape, vecs):
    """What a binary path would send, next to what the text path sends, for one batch of the shape. Python half only (the engine's parse is in the load wall)."""
    b = shape["batch"]
    m = vecs[:b]
    rows_nd = [{shape["idp"]: j, "embedding": m[j]} for j in range(b)]
    rows_li = [{shape["idp"]: j, "embedding": m[j].tolist()} for j in range(b)]

    def best(fn, k=3):
        out = []
        for _ in range(k):
            t = C.now()
            r = fn()
            out.append(C.now() - t)
        return min(out), r

    if BACKEND == "native":
        t_nd, s_nd = best(lambda: RAW_ENC({"type": shape["type"], "rows": rows_nd}))
        t_li, s_li = best(lambda: RAW_ENC({"type": shape["type"], "rows": rows_li}))
        what = "native _enc"
    else:
        t_nd, s_nd = best(lambda: json.dumps([{"k": j, "embedding": m[j].tolist()} for j in range(b)]))
        t_li, s_li = best(lambda: json.dumps(rows_li))
        what = "json.dumps(tolist)"
    t_bin, blob = best(lambda: np.ascontiguousarray(m, dtype=np.float32).tobytes())
    print(f"BYTES shape={shape_name} batch={b} encoder={what} text_ndarray_rows_chars={len(s_nd)} text_list_rows_chars={len(s_li)} matrix_bytes={len(blob)} "
          f"text_over_matrix={len(s_nd) / len(blob):.2f}x enc_ndarray_us_per_vertex={t_nd / b * 1e6:.2f} enc_list_us_per_vertex={t_li / b * 1e6:.2f} "
          f"matrix_tobytes_us_per_vertex={t_bin / b * 1e6:.2f}", flush=True)


def main():
    global RUN
    RUN = C.Run("vertices")
    RUN.env_line(arcadedb)
    if BACKEND == "native":
        instrument_native()
    else:
        instrument_jvm()
    for sn in want_shapes:
        for v in want_variants:
            if v in MANDATORY:
                RUN.expect(f"vertices.{BACKEND}.{sn}.{v}")
    # warm-up: class loading, JIT, first isolate use (not reported)
    wshape = dict(SHAPES["l3d_sift"], n=3000, batch=1000)
    wv = make_vecs(wshape)
    db, d = make_db(RUN, wshape, "warm")
    load_graph_batch(db, wshape, "ndarray", wv)
    RUN.drop(db, d)
    for sn in want_shapes:
        shape = SHAPES[sn]
        vecs = make_vecs(shape)
        for v in want_variants:
            st_reset()
            RUN.gc_reset()
            name = f"vertices.{BACKEND}.{sn}.{v}"
            db = d = None
            try:
                db, d = make_db(RUN, shape, f"{sn}-{v}")
                wall, t_rows = load_columns(db, shape, vecs) if v == "columns_2d" else load_graph_batch(db, shape, v, vecs)
                report(sn, shape, v, wall, t_rows)
                ok, detail = readback(db, shape, vecs)
                RUN.check(name, ok, detail)
            except Exception as e:  # noqa: BLE001
                if v in MANDATORY:
                    RUN.check(name, False, f"load error {type(e).__name__}: {e}")
                else:
                    print(f"NOTE {name} reference variant failed: {type(e).__name__}: {e}", flush=True)
            finally:
                if db is not None:
                    RUN.drop(db, d)
        micro_bytes(sn, shape, vecs)
    return RUN.finish()


if __name__ == "__main__":
    sys.exit(main())
