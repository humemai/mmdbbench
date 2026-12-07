"""Probe 2 (UNTIMED, orientation): which internal branch Database.insert_many takes for the l3_sparse documents after PR #554 (ragged int and float list
properties per row), on the native and the JVM wheel, and what a row costs there.

Question: PR humemai/arcadedb-embedded-python#554 replaces the old per-document Java-object ingest of l3_sparse (JVM only) by
`db.insert_many("Doc", ({"id", "tokens": list[int], "weights": list[float]} ...), commit_every=INGEST_BATCH)` on both wheels. Nobody has profiled that path.
Which branch does each chunk take (native: columnar by address, JSON rows, exec_many, per row; JVM: bulk with a float32 matrix, bulk with JSON only,
runs, per row), and is there a cliff?

Shapes (harness: benchmarks/experiments/l3_sparse.py, sparse_common.py, l4_tsbs.py at main 4cdf7815dd + the #554 diff):
  sparse30        synthetic corpus of the lane (sparse_common._sparse_vec copied: 30 nnz per doc, 30k dims, half the nnz in a 1000-dim head, weights 0.1+U(0,1)),
                  type Doc(id LONG, tokens ARRAY_OF_INTEGERS, weights ARRAY_OF_FLOATS) + LSM_SPARSE_VECTOR index on (tokens, weights) created BEFORE the load, commit_every=500 (INGEST_BATCH)
  sparse30_noidx  the same without the sparse index (the difference to sparse30 is engine index maintenance, not the bindings)
  sparse_ragged   same, nnz uniform 5..60 per doc (ragged lists: what BENCH_SPARSE_SOURCE=bigann yields; the synthetic corpus is NOT ragged)
  l4_point        CONTROL for l4_tsbs ArcadeTS: Point(host STRING, ts LONG, uu/us/ui DOUBLE) + UNIQUE (host, ts), rows {"host","ts","uu","us","ui"} (epoch SECONDS ints, no datetimes), commit_every=10_000

Env: PROBE_N (rows per shape, default 100000), PROBE_SHAPES (comma list).
Run: uv run --no-project --with <wheel> --with numpy==2.5.4 python -I probe_sparse.py   (see run.sh for the pinned form)
"""
import collections
import importlib.util
import json
import os
import random
import sys

_here = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("probe_common", os.path.join(_here, "_common.py"))
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

import numpy as np  # noqa: E402

import arcadedb  # noqa: E402

BACKEND = arcadedb.__backend__
N = int(os.environ.get("PROBE_N", "100000"))
DIMENSIONS, HEAD_DIMS, NNZ = 30_000, 1_000, 30
SHAPES = {
    "sparse30": dict(kind="sparse", nnz=lambda rng: NNZ, index=True, commit_every=500),
    "sparse30_noidx": dict(kind="sparse", nnz=lambda rng: NNZ, index=False, commit_every=500),
    "sparse_ragged": dict(kind="sparse", nnz=lambda rng: rng.randint(5, 60), index=True, commit_every=500),
    "l4_point": dict(kind="point", commit_every=10_000),
}
want_shapes = [s for s in os.environ.get("PROBE_SHAPES", ",".join(SHAPES)).split(",") if s]

RUN = None
CUR = {}
PATHS = collections.Counter()
PATH_ROWS = collections.Counter()
DECLINED = collections.Counter()
EXTRA = collections.Counter()


def sparse_vec(rng, nnz):
    """sparse_common._sparse_vec of the harness (same draw order)."""
    picked, idx = set(), []
    while len(idx) < nnz:
        dim = rng.randrange(HEAD_DIMS) if len(idx) < nnz // 2 else rng.randrange(DIMENSIONS)
        if dim not in picked:
            picked.add(dim)
            idx.append(dim)
    return idx, [0.1 + rng.random() for _ in idx]


def gen_rows(shape, n, seed=20260707):
    rng = random.Random(seed)
    if shape["kind"] == "sparse":
        for i in range(n):
            idx, vals = sparse_vec(rng, shape["nnz"](rng))
            yield {"id": i, "tokens": idx, "weights": vals}
    else:
        for i in range(n):  # 100 hosts, unique (host, ts), whole-number readings parsed as float as in l4_tsbs.parse_lp
            yield {"host": f"host_{i % 100}", "ts": 1_451_606_400 + (i // 100) * 10,
                   "uu": float(rng.randrange(101)), "us": float(rng.randrange(101)), "ui": float(rng.randrange(101))}


def make_db(shape):
    db, d = RUN.new_db(arcadedb, "sparse")
    if shape["kind"] == "sparse":
        db.command("sql", "CREATE DOCUMENT TYPE Doc")
        db.command("sql", "CREATE PROPERTY Doc.id LONG")
        db.command("sql", "CREATE PROPERTY Doc.tokens ARRAY_OF_INTEGERS")
        db.command("sql", "CREATE PROPERTY Doc.weights ARRAY_OF_FLOATS")
        if shape["index"]:
            db.command("sql", "CREATE INDEX ON Doc (tokens, weights) LSM_SPARSE_VECTOR METADATA " + json.dumps({"dimensions": DIMENSIONS}))
    else:
        db.command("sql", "CREATE DOCUMENT TYPE Point")
        for c, t in (("host", "STRING"), ("ts", "LONG"), ("uu", "DOUBLE"), ("us", "DOUBLE"), ("ui", "DOUBLE")):
            db.command("sql", f"CREATE PROPERTY Point.{c} {t}")
        db.command("sql", "CREATE INDEX ON Point (host, ts) UNIQUE")
    return db, d


def instrument_native():
    from arcadedb._native import columnar
    from arcadedb._native import database as dbm

    orig_chunk, orig_col, orig_jbd = dbm.NativeDatabase._insert_chunk, dbm.insert_rows_columnar, dbm.json_bulk_dumps
    orig_cm, orig_ll = dbm.NativeDatabase._command_many, columnar._list_column

    def col(db, type_name, chunk):
        r = orig_col(db, type_name, chunk)
        CUR["columnar"] = r
        return r

    def jbd(rows):
        try:
            s = orig_jbd(rows)
        except (TypeError, ValueError):
            CUR["json_refused"] = True
            raise
        CUR["json_chars"] = len(s)
        return s

    def cm(self, language, command, rows):
        rows = list(rows)
        CUR["exec_many_rows"] = len(rows)
        return orig_cm(self, language, command, rows)

    def ll(name, values, declared):
        r = orig_ll(name, values, declared)
        if r is None:
            CUR.setdefault("declined", set()).add(name)
        return r

    def chunk_fn(self, type_name, sql, chunk):
        CUR.clear()
        orig_chunk(self, type_name, sql, chunk)
        if CUR.get("columnar"):
            label = "columnar (by address, no JSON text)"
        elif "exec_many_rows" in CUR:
            label = "exec_many (INSERT CONTENT per row, one crossing)"
        elif "json_chars" in CUR:
            label = "json_rows (arcadedb_n_insert_rows, one JSON text)"
        else:
            label = "per_row"
        PATHS[label] += 1
        PATH_ROWS[label] += len(chunk)
        EXTRA["json_chars"] += CUR.get("json_chars", 0)
        for nm in CUR.get("declined", ()):
            DECLINED[nm] += 1

    dbm.insert_rows_columnar, dbm.json_bulk_dumps = col, jbd
    dbm.NativeDatabase._command_many, columnar._list_column = cm, ll
    dbm.NativeDatabase._insert_chunk = chunk_fn


def instrument_jvm():
    from arcadedb import core

    D = core.Database
    orig_chunk, orig_runs, orig_bulk = D._insert_many_chunk, D._insert_many_runs, D._insert_many_bulk
    orig_row, orig_split = D._insert_many_per_row, core.split_float_vectors

    def runs(self, type_name, chunk):
        CUR["runs"] = CUR.get("runs", 0) + 1
        return orig_runs(self, type_name, chunk)

    def bulk(self, type_name, payload, split):
        CUR["bulk"] = CUR.get("bulk", 0) + 1
        CUR["payload_chars"] = CUR.get("payload_chars", 0) + len(payload)
        if split:
            CUR.setdefault("matrix", set()).update(str(x) for x in split[1])
        return orig_bulk(self, type_name, payload, split)

    def per_row(self, type_name, rows):
        rows = list(rows)
        CUR["per_row_rows"] = CUR.get("per_row_rows", 0) + len(rows)
        return orig_row(self, type_name, rows)

    def split(java_db, type_name, rows, declared=None):
        r = orig_split(java_db, type_name, rows, declared)
        CUR["split_calls"] = CUR.get("split_calls", 0) + 1
        if r is None:
            CUR["split_none"] = CUR.get("split_none", 0) + 1
        return r

    def chunk_fn(self, type_name, chunk):
        CUR.clear()
        orig_chunk(self, type_name, chunk)
        if CUR.get("runs"):
            label = "runs (chunk has a row the JSON text cannot carry; per-row rows=%s)" % ("yes" if CUR.get("per_row_rows") else "no")
        elif CUR.get("matrix"):
            label = "bulk + float32 matrix [%s] + JSON for the rest" % ",".join(sorted(CUR["matrix"]))
        else:
            label = "bulk, JSON text only (no matrix)"
        PATHS[label] += 1
        PATH_ROWS[label] += len(chunk)
        EXTRA["json_chars"] += CUR.get("payload_chars", 0)
        EXTRA["per_row_rows"] += CUR.get("per_row_rows", 0)
        EXTRA["split_none"] += CUR.get("split_none", 0)

    D._insert_many_runs, D._insert_many_bulk, D._insert_many_per_row = runs, bulk, per_row
    core.split_float_vectors = split
    D._insert_many_chunk = chunk_fn


def readback(db, shape, n):
    try:
        if shape["kind"] == "sparse":
            cnt = int(db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"])
            ids = sorted(set(range(0, n, max(1, n // 200))) | {n - 1})
            idset = set(ids)
            want = {r["id"]: r for r in gen_rows(shape, n) if r["id"] in idset}
            rows = db.query("sql", "SELECT id, tokens, weights FROM Doc WHERE id IN :ids", {"ids": ids}).to_list()
            bad = 0
            for r in rows:
                w = want[int(r["id"])]
                same_t = [int(x) for x in r["tokens"]] == w["tokens"]
                same_w = np.array_equal(np.asarray(list(r["weights"]), dtype=np.float32), np.asarray(w["weights"], dtype=np.float32))
                bad += 0 if (same_t and same_w) else 1
            return cnt == n and len(rows) == len(ids) and bad == 0, f"count={cnt}/{n} sampled={len(rows)}/{len(ids)} mismatches={bad}"
        cnt = int(db.query("sql", "SELECT count(*) AS c FROM Point").to_list()[0]["c"])
        picks = set(range(0, n, max(1, n // 200))) | {n - 1}
        bad = checked = 0
        for r in gen_rows(shape, n):
            i = (int(r["ts"]) - 1_451_606_400) // 10 * 100 + int(r["host"].split("_")[1])
            if i not in picks:
                continue
            got = db.query("sql", "SELECT host, ts, uu, us, ui FROM Point WHERE host = :h AND ts = :t", {"h": r["host"], "t": r["ts"]}).to_list()
            checked += 1
            if len(got) != 1 or any(got[0][k] != r[k] for k in ("host", "ts", "uu", "us", "ui")):
                bad += 1
        return cnt == n and checked > 0 and bad == 0, f"count={cnt}/{n} sampled={checked} mismatches={bad}"
    except Exception as e:  # noqa: BLE001
        return False, f"readback error {type(e).__name__}: {e}"


def main():
    global RUN
    RUN = C.Run("sparse")
    RUN.env_line(arcadedb)
    if BACKEND == "native":
        instrument_native()
    else:
        instrument_jvm()
    for sn in want_shapes:
        RUN.expect(f"sparse.{BACKEND}.{sn}")
    for sn in want_shapes:
        shape = SHAPES[sn]
        # the generator alone, to subtract from the per-row wall (the harness pays it inside build_s too)
        t = C.now()
        for _ in gen_rows(shape, N):
            pass
        gen_s = C.now() - t
        PATHS.clear(), PATH_ROWS.clear(), DECLINED.clear(), EXTRA.clear()
        RUN.gc_reset()
        db = d = None
        try:
            db, d = make_db(shape)
            t = C.now()
            n = db.insert_many("Doc" if shape["kind"] == "sparse" else "Point", gen_rows(shape, N), commit_every=shape["commit_every"])
            wall = C.now() - t
            chunks = sum(PATHS.values())
            print(f"PATH insert_many wheel={BACKEND} shape={sn} chunks={chunks} " + " ; ".join(
                f"{k}: chunks={PATHS[k]} rows={PATH_ROWS[k]}" for k in sorted(PATHS))
                + (f" ; columns_declined_by_columnar={dict(DECLINED)}" if DECLINED else "")
                + f" ; text_chars={EXTRA['json_chars']} per_row_rows={EXTRA['per_row_rows']} split_none_calls={EXTRA['split_none']}", flush=True)
            print(f"RESULT insert_many wheel={BACKEND} shape={sn} rows={n} wall_s={wall:.3f} us_per_row={wall / N * 1e6:.2f} generator_us_per_row={gen_s / N * 1e6:.2f} "
                  f"net_us_per_row={(wall - gen_s) / N * 1e6:.2f} gc_collections={RUN.gc_n} gc_ms={RUN.gc_s * 1e3:.1f}", flush=True)
            ok, detail = readback(db, shape, N)
            RUN.check(f"sparse.{BACKEND}.{sn}", ok and n == N and chunks > 0, detail + f" returned={n}")
        except Exception as e:  # noqa: BLE001
            RUN.check(f"sparse.{BACKEND}.{sn}", False, f"load error {type(e).__name__}: {e}")
        finally:
            if db is not None:
                RUN.drop(db, d)
    return RUN.finish()


if __name__ == "__main__":
    sys.exit(main())
