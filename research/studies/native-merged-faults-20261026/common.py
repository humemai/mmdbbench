"""Shared helpers of the native columnar fault probes. PATHMODE=columnar|json (json sets ARCADEDB_NATIVE_BULK=0 before the wheel is imported).

Every row is a pure function of its id (gen), so a verifier rebuilds the expected row from the id alone.
"""
import json, os, sys, threading, time

PATHMODE = os.environ.get("PATHMODE", "columnar")
assert PATHMODE in ("columnar", "json"), PATHMODE
if PATHMODE == "json":
    os.environ["ARCADEDB_NATIVE_BULK"] = "0"
else:
    os.environ.pop("ARCADEDB_NATIVE_BULK", None)
# no ARCADEDB_NATIVE_ISOLATE_ARGS: the merged build's shipped 50 % heap default is part of what is probed

import numpy as np
import arcadedb as ab
from arcadedb._native import lib as _lib

COLP, ROWS, MANY = "arcadedb_n_insert_colp", "arcadedb_n_insert_rows", "arcadedb_n_exec_many"
CROSS = {}
_real_call = _lib.call


def _counting_call(name, *a):
    CROSS[name] = CROSS.get(name, 0) + 1
    return _real_call(name, *a)


_lib.call = _counting_call   # which entry point ran (a silent fall back to JSON must not pass for the columnar path)

DIM = 8
TYPE = "T"
REQUIRED = ("id", "grp", "val", "cat", "txt", "flag", "vec")
ArcadeDBError = ab.ArcadeDBError if hasattr(ab, "ArcadeDBError") else Exception


def L(*a):
    sys.stdout.write("\n" + " ".join(str(x) for x in a) + "\n"); sys.stdout.flush()


def result(case, ok, **detail):
    L("RESULT " + json.dumps({"case": case, "path": PATHMODE, "ok": bool(ok), "wheel": ab.__version__, "crossings": dict(CROSS), **detail}, default=str))


def make_schema(db, unique=True):
    for stmt in ("CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id INTEGER", "CREATE PROPERTY T.grp INTEGER", "CREATE PROPERTY T.val DOUBLE",
                 "CREATE PROPERTY T.cat STRING", "CREATE PROPERTY T.txt STRING", "CREATE PROPERTY T.note STRING", "CREATE PROPERTY T.flag BOOLEAN",
                 "CREATE PROPERTY T.vec ARRAY_OF_FLOATS"):
        db.command("sql", stmt)
    if unique:
        db.command("sql", "CREATE INDEX ON T (id) UNIQUE")


def gen(ids):
    """The columns of the rows with these ids (int64 array)."""
    il = ids.tolist()
    return {
        "id": ids, "grp": ids % 1000, "val": (ids * 37 % 10007) / 7.0,
        "cat": ["c%d" % (i % 20) for i in il],
        "txt": ["row-%d-%s%s" % (i, "x" * (i % 24), "é漢\U0001f642" if i % 5 == 0 else "") for i in il],
        "note": [None if i % 7 == 0 else "n%d" % i for i in il],
        "flag": ids % 3 == 0,
        "vec": np.sin(ids[:, None] * 0.001 + np.arange(DIM)[None, :]).astype(np.float32),
    }


def rows_of(cols):
    names = list(cols)
    lists = [c.tolist() if hasattr(c, "tolist") else c for c in cols.values()]
    return [dict(zip(names, v)) for v in zip(*lists)]


def table_of(cols):
    import pyarrow as pa
    return pa.table({
        "id": pa.array(cols["id"]), "grp": pa.array(cols["grp"]), "val": pa.array(cols["val"]),
        "cat": pa.array(cols["cat"], pa.string()), "txt": pa.array(cols["txt"], pa.string()), "note": pa.array(cols["note"], pa.string()),
        "flag": pa.array(cols["flag"]), "vec": pa.FixedSizeListArray.from_arrays(pa.array(cols["vec"].ravel(), pa.float32()), DIM)})


def load(db, api, ids_or_cols, chunk):
    """One API call over a gen() dict (or a lazy row generator for insert_many)."""
    if api == "insert_many_default":   # NO commit_every: the merged default (1000 rows per transaction)
        rows = ids_or_cols if not isinstance(ids_or_cols, dict) else rows_of(ids_or_cols)
        return db.insert_many(TYPE, rows)
    if api == "insert_many":
        rows = ids_or_cols if not isinstance(ids_or_cols, dict) else rows_of(ids_or_cols)
        return db.insert_many(TYPE, rows, commit_every=chunk)
    if api == "arrow":
        return db.insert_arrow(TYPE, table_of(ids_or_cols), batch_size=chunk)
    raise ValueError(api)


def scalar(db, sql, *a):
    return list(db.query("sql", sql, *a).to_list()[0].values())[0]


def count(db):
    return scalar(db, "SELECT count(*) AS c FROM T")


def check_rows(rows):
    """Rows (dicts, any order) against gen(): returns (sorted ids array, number of torn documents)."""
    rows.sort(key=lambda r: r.get("id", -1))
    ids = np.array([r.get("id", -1) for r in rows], dtype=np.int64)
    exp = gen(ids)
    torn = 0
    try:
        V = np.array([r.get("vec") for r in rows], dtype=np.float32).reshape(len(rows), DIM)
        vec_ok = np.all(V == exp["vec"], axis=1)
    except Exception:
        vec_ok = np.array([False] * len(rows))
    for j, (r, g, v, c, t, nt, f) in enumerate(zip(rows, exp["grp"].tolist(), exp["val"].tolist(), exp["cat"], exp["txt"], exp["note"], exp["flag"].tolist())):
        if not (all(k in r for k in REQUIRED) and r["grp"] == g and r["val"] == v and r["cat"] == c and r["txt"] == t and r.get("note") == nt
                and r["flag"] == f and bool(vec_ok[j])):
            torn += 1
    return ids, torn


def read_range(db, lo, hi, step=50_000):
    out = []
    for a in range(lo, hi, step):
        out.extend(db.query("sql", "SELECT FROM T WHERE id >= ? AND id < ?", a, min(a + step, hi)).to_list())
    return out


def check_database(db):
    chk = db.command("sql", "CHECK DATABASE").to_list()
    flags = [k for k in ("corrupt", "invalid", "error", "missing", "warning") if any(k in str(key).lower() and bool(val) for r in chk for key, val in r.items())]
    return flags, json.dumps(chk, default=str)[:300]
