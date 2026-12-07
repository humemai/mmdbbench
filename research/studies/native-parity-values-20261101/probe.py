"""Value round-trip probe: native wheel vs JVM wheel of arcadedb-python.

Usage: python -I probe.py <workdir>      (one fresh database is created under <workdir>/db)

Every (value, declared-or-not property, write path, read path) cell prints one line
    VAL <val>/<decl>/<write>/<read> <json>
The write itself is the cell with read == "write". A cell never stops the others.
Other lines: "VAL backend <backend> <version>" (first), "VAL info/..." (environment, not compared),
"PLAN <n>" (cells to come), "DONE <n>" (cells printed).

The probe uses only API that tests/ use on both builds: arcadedb.create_database, db.command/query,
db.transaction, db.insert_many, db.new_document().set().save(), db.lookup_by_rid, Result.get/get_rid/
get_element/to_dict, ResultSet.to_list/first/to_json_list/to_columns/to_dataframe/to_arrow.
"""

import hashlib
import json
import math
import os
import re
import sys
import uuid
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

import arcadedb

try:
    import numpy as np
except ImportError:  # the run needs numpy; the numpy values are then skipped
    np = None

WORKDIR = ""
_OUT = sys.stdout
_printed = 0


# ---------------------------------------------------------------------------------------------
# output


def emit(cell, obj):
    """One VAL line, written with one write call so a log line from the JVM cannot split it."""
    global _printed
    text = json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    _OUT.write(f"VAL {cell} {text}\n")
    _OUT.flush()
    _printed += 1


def raw_line(text):
    _OUT.write(text + "\n")
    _OUT.flush()


def jdump(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def sha(data):
    return hashlib.sha256(data).hexdigest()[:16]


def tname(x):
    t = type(x)
    mod = t.__module__
    return t.__qualname__ if mod == "builtins" else f"{mod}.{t.__qualname__}"


def exc_desc(e):
    msg = re.sub(r"\s+", " ", str(e))
    if WORKDIR:
        msg = msg.replace(WORKDIR, "<WD>")
    msg = re.sub(r"#-?\d+:-?\d+", "#B:P", msg)
    return {"exc": type(e).__name__, "msg": msg[:120]}


# ---------------------------------------------------------------------------------------------
# canonical description of a value: python type name and a repr that loses nothing the check cares about


def describe(x):
    t = tname(x)
    try:
        if x is None:
            return {"t": t}
        if np is not None and isinstance(x, np.generic):
            if isinstance(x, (np.datetime64, np.timedelta64)):
                return {"t": t, "r": str(x)}
            return {"t": t, "r": repr(x.item())}
        if isinstance(x, bool):
            return {"t": t, "r": repr(x)}
        if isinstance(x, int):
            return {"t": t, "r": str(x)}
        if isinstance(x, float):
            return {"t": t, "r": repr(x)}
        if isinstance(x, Decimal):
            return {"t": t, "r": str(x)}
        if isinstance(x, str):
            d = {
                "t": t,
                "n": len(x),
                "h": sha(x.encode("utf-8", "surrogatepass")),
                "nul": x.count("\x00"),
                "astral": len(x.encode("utf-16-le", "surrogatepass")) // 2 - len(x),
            }
            if len(x) <= 80:
                d["r"] = ascii(x)
            return d
        if isinstance(x, (bytes, bytearray, memoryview)):
            b = bytes(x)
            d = {"t": t, "n": len(b), "h": sha(b)}
            if len(b) <= 32:
                d["hex"] = b.hex()
            return d
        if isinstance(x, datetime):
            return {
                "t": t,
                "r": x.isoformat(),
                "us": x.microsecond,
                "tz": None if x.tzinfo is None else tname(x.tzinfo),
            }
        if isinstance(x, date):
            return {"t": t, "r": x.isoformat()}
        if isinstance(x, time):
            return {
                "t": t,
                "r": x.isoformat(),
                "tz": None if x.tzinfo is None else tname(x.tzinfo),
            }
        if isinstance(x, uuid.UUID):
            return {"t": t, "r": str(x)}
        if isinstance(x, (list, tuple)):
            if len(x) > 20:
                kinds = set(map(type, x))
                if len(kinds) == 1 and kinds <= {int, float, bool, str}:
                    # a long list of one scalar type (1M bytes read back as ints): hash the reprs, no dict per element
                    text = "\x1f".join(map(repr, x)).encode("utf-8", "surrogatepass")
                    return {"t": t, "n": len(x), "elem": tname(x[0]), "h": sha(text)}
            items = [describe(e) for e in x]
            return _container(t, len(items), items)
        if isinstance(x, (set, frozenset)):
            items = sorted((describe(e) for e in x), key=jdump)
            return _container(t, len(items), items)
        if isinstance(x, dict):
            pairs = sorted(([describe(k), describe(v)] for k, v in x.items()), key=jdump)
            return _container(t, len(pairs), pairs)
        if np is not None and isinstance(x, np.ndarray):
            d = {"t": t, "dtype": str(x.dtype), "shape": list(x.shape)}
            if x.dtype.kind == "O":
                d["h"] = sha(jdump([describe(e) for e in x.ravel().tolist()]).encode())
            else:
                d["h"] = sha(np.ascontiguousarray(x).tobytes())
            if x.size <= 8:
                d["vals"] = [repr(e) for e in x.ravel().tolist()]
            else:
                d["head"] = [repr(e) for e in x.ravel()[:4].tolist()]
            return d
        return {"t": t, "r": repr(x)[:200]}
    except Exception as e:  # noqa: BLE001 - a describe failure is itself a finding
        return {"t": t, "describe_failed": type(e).__name__}


def _container(t, n, items):
    if n <= 20:
        return {"t": t, "n": n, "items": items}
    return {"t": t, "n": n, "h": sha(jdump(items).encode()), "head": items[:3]}


def loose_equal(a, b):
    """Equality by value: NaN equals NaN, an array compares as numbers, the type is ignored where == ignores it."""
    try:
        if np is not None and isinstance(b, np.ndarray):
            try:
                a2 = np.asarray(a)
                return a2.shape == b.shape and bool(
                    np.array_equal(
                        a2.astype(np.float64), b.astype(np.float64), equal_nan=True
                    )
                )
            except Exception:  # noqa: BLE001
                return False
        if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
            return True
        if isinstance(b, (list, tuple)) and isinstance(a, (list, tuple)):
            return len(a) == len(b) and all(loose_equal(x, y) for x, y in zip(a, b))
        if isinstance(b, dict) and isinstance(a, dict):
            return set(a) == set(b) and all(loose_equal(a[k], b[k]) for k in b)
        if isinstance(b, (set, frozenset)) and isinstance(a, (set, frozenset, list, tuple)):
            return set(a) == set(b)
        return bool(a == b)
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------------------------------------
# the values: (id, factory, declared types). None in the declared list is the schemaless property.

U = None  # undeclared


def _big_str():
    unit = "abé\U0001d11e"
    return (unit * (1048576 // len(unit) + 1))[:1048576]


def build_values():
    v = []

    def add(vid, factory, decls):
        v.append((vid, factory, decls))

    add("none", lambda: None, [U, "STRING"])
    add("bool_true", lambda: True, [U, "BOOLEAN"])
    add("bool_false", lambda: False, [U, "BOOLEAN"])
    for vid, val, decls in (
        ("int_0", 0, [U, "INTEGER", "LONG"]),
        ("int_m1", -1, [U, "INTEGER", "LONG"]),
        ("int_2p31m1", 2**31 - 1, [U, "INTEGER", "LONG"]),
        ("int_2p31", 2**31, [U, "INTEGER", "LONG"]),
        ("int_2p53p1", 2**53 + 1, [U, "LONG", "DOUBLE"]),
        ("int_2p63m1", 2**63 - 1, [U, "LONG"]),
        ("int_m2p63", -(2**63), [U, "LONG"]),
        ("int_2p63", 2**63, [U, "LONG"]),  # beyond 64 bits: both builds are expected to refuse
        ("int_2p64", 2**64, [U]),
        ("int_m2p63m1", -(2**63) - 1, [U]),
    ):
        add(vid, (lambda val=val: val), decls)
    for vid, val, decls in (
        ("float_0p1", 0.1, [U, "DOUBLE", "FLOAT"]),
        ("float_m0", -0.0, [U, "DOUBLE"]),
        ("float_1e308", 1e308, [U, "DOUBLE", "FLOAT"]),
        ("float_nan", float("nan"), [U, "DOUBLE", "FLOAT"]),
        ("float_inf", float("inf"), [U, "DOUBLE", "FLOAT"]),
        ("float_ninf", float("-inf"), [U, "DOUBLE", "FLOAT"]),
        ("float_tiny", 5e-324, [U, "DOUBLE"]),
    ):
        add(vid, (lambda val=val: val), decls)
    if np is not None:
        add("np_float32_scalar", lambda: np.float32(0.1), [U, "FLOAT", "DOUBLE"])
        add("np_int64_scalar", lambda: np.int64(2**40), [U, "LONG"])
    add("dec_1p10", lambda: Decimal("1.10"), [U, "DECIMAL", "DOUBLE", "STRING"])
    add("dec_30digits", lambda: Decimal("123456789012345678901234567890.5"), [U, "DECIMAL"])
    add("dec_exp", lambda: Decimal("1E+2"), [U, "DECIMAL"])
    add("dec_neg_small", lambda: Decimal("-0.000000000000000000000001"), [U, "DECIMAL"])
    add("str_nonbmp", lambda: "a\U0001f600b\U00010348中文", [U, "STRING"])
    add("str_nul", lambda: "a\x00b", [U, "STRING"])
    add("str_empty", lambda: "", [U, "STRING"])
    add("str_1mb", _big_str, [U, "STRING"])
    add("str_lone_surrogate", lambda: "a\ud800b", [U])
    add("bytes_empty", lambda: b"", [U, "BINARY"])
    add("bytes_nul", lambda: b"a\x00b", [U, "BINARY"])
    add("bytes_all256", lambda: bytes(range(256)), [U, "BINARY"])
    add("bytes_1mb", lambda: bytes(range(256)) * 4096, [U, "BINARY"])
    dts = (
        ("dt_naive", datetime(2026, 10, 3, 12, 34, 56)),
        ("dt_naive_us", datetime(2026, 10, 3, 12, 34, 56, 123456)),
        ("dt_utc_us", datetime(2026, 10, 3, 12, 34, 56, 123456, tzinfo=timezone.utc)),
        (
            "dt_p0900_us",
            datetime(
                2026, 10, 3, 12, 34, 56, 123456, tzinfo=timezone(timedelta(hours=9))
            ),
        ),
        ("dt_pre1970_us", datetime(1969, 7, 20, 20, 17, 40, 500001)),
        ("dt_epoch", datetime(1970, 1, 1)),
        ("dt_y1", datetime(1, 1, 1, 0, 0, 0)),
        ("dt_y9999_us", datetime(9999, 12, 31, 23, 59, 59, 999999)),
        (
            "dt_y9999_p0900",
            datetime(9999, 12, 31, 23, 59, 59, 999999, tzinfo=timezone(timedelta(hours=9))),
        ),
    )
    for vid, val in dts:
        add(vid, (lambda val=val: val), [U, "DATETIME", "DATETIME_MICROS"])
    for vid, val in (
        ("date_2026", date(2026, 10, 3)),
        ("date_pre1970", date(1969, 12, 31)),
        ("date_y1", date(1, 1, 1)),
        ("date_y9999", date(9999, 12, 31)),
    ):
        add(vid, (lambda val=val: val), [U, "DATE"])
    add("time_basic", lambda: time(12, 34, 56, 789000), [U, "STRING"])
    add("uuid_basic", lambda: uuid.UUID("12345678-1234-5678-1234-567812345678"), [U, "STRING"])
    add("tuple_ints", lambda: (1, 2, 3), [U, "LIST"])
    add("set_ints", lambda: {1, 2, 3}, [U, "LIST"])
    add("list_empty", lambda: [], [U, "LIST"])
    add("list_ints", lambda: [1, 2, 3], [U, "LIST"])
    add("list_mixed", lambda: [1, "a", None, True, 2.5, 2**40, -0.0], [U, "LIST"])
    add(
        "list_temporal",
        lambda: [
            datetime(2026, 10, 3, 12, 34, 56, 123456),
            date(2026, 10, 3),
            Decimal("1.10"),
            b"ab",
        ],
        [U, "LIST"],
    )
    add("list_nested", lambda: [[1, [2, [3]]], {"a": [4]}], [U, "LIST"])
    add("map_empty", lambda: {}, [U, "MAP"])
    add(
        "map_nested",
        lambda: {"a": 1, "b": {"c": [1, 2, {"d": None}], "e": "x"}, "f": 2.5},
        [U, "MAP"],
    )
    add(
        "map_temporal",
        lambda: {
            "dt": datetime(2026, 10, 3, 12, 34, 56, 123456),
            "d": date(2026, 10, 3),
            "x": Decimal("1.10"),
            "b": b"ab",
        },
        [U, "MAP"],
    )
    add("map_intkeys", lambda: {1: "a", 2: "b"}, [U, "MAP"])
    if np is not None:
        rng = np.random.default_rng(7)
        f32_768 = rng.standard_normal(768).astype(np.float32)
        f64_768 = rng.standard_normal(768)
        add("list_f64_100", lambda: [i * 0.1 for i in range(100)], [U, "LIST", "ARRAY_OF_FLOATS"])
        add(
            "list_f32exact_100",
            lambda: (np.arange(100, dtype=np.float32) * 0.5).tolist(),
            [U, "LIST", "ARRAY_OF_FLOATS"],
        )
        add("np_f32_3", lambda: np.array([0.1, 0.2, 0.3], dtype=np.float32), [U, "ARRAY_OF_FLOATS", "LIST"])
        add("np_f32_7", lambda: np.arange(7, dtype=np.float32) / 3, [U, "ARRAY_OF_FLOATS"])
        add("np_f32_8", lambda: np.arange(8, dtype=np.float32) / 3, [U, "ARRAY_OF_FLOATS"])
        add("np_f32_768", lambda: f32_768.copy(), [U, "ARRAY_OF_FLOATS", "LIST"])
        add("np_f32_empty", lambda: np.zeros(0, dtype=np.float32), [U, "ARRAY_OF_FLOATS"])
        add("np_f64_3", lambda: np.array([0.1, 0.2, 0.3], dtype=np.float64), [U, "ARRAY_OF_FLOATS", "LIST"])
        add("np_f64_31", lambda: np.arange(31, dtype=np.float64) * 0.1, [U, "LIST"])
        add("np_f64_32", lambda: np.arange(32, dtype=np.float64) * 0.1, [U, "LIST"])
        add("np_f64_768", lambda: f64_768.copy(), [U, "ARRAY_OF_FLOATS", "LIST"])
        add("np_i64_3", lambda: np.array([1, 2, 2**40], dtype=np.int64), [U, "LIST"])
        add("np_i64_big", lambda: np.array([2**62, -(2**62)], dtype=np.int64), [U, "LIST"])
        add("np_i32_3", lambda: np.array([1, 2, 3], dtype=np.int32), [U, "LIST"])
    # a scalar inside a list and inside a map
    inner = (
        ("none", None),
        ("bool_true", True),
        ("int_2p53p1", 2**53 + 1),
        ("int_2p63m1", 2**63 - 1),
        ("float_0p1", 0.1),
        ("float_m0", -0.0),
        ("float_nan", float("nan")),
        ("float_inf", float("inf")),
        ("dec_1p10", Decimal("1.10")),
        ("str_nonbmp", "a\U0001f600b"),
        ("str_nul", "a\x00b"),
        ("bytes_nul", b"a\x00b"),
        ("dt_naive_us", datetime(2026, 10, 3, 12, 34, 56, 123456)),
        ("dt_utc_us", datetime(2026, 10, 3, 12, 34, 56, 123456, tzinfo=timezone.utc)),
        ("dt_p0900_us", datetime(2026, 10, 3, 12, 34, 56, 123456, tzinfo=timezone(timedelta(hours=9)))),
        ("dt_pre1970_us", datetime(1969, 7, 20, 20, 17, 40, 500001)),
        ("dt_y1", datetime(1, 1, 1)),
        ("dt_y9999_us", datetime(9999, 12, 31, 23, 59, 59, 999999)),
        ("date_2026", date(2026, 10, 3)),
        ("date_pre1970", date(1969, 12, 31)),
    )
    for vid, val in inner:
        add(f"L_{vid}", (lambda val=val: [val]), [U, "LIST"])
        add(f"M_{vid}", (lambda val=val: {"x": val}), [U, "MAP"])
    if np is not None:
        add("L_np_f32_3", lambda: [np.array([0.1, 0.2, 0.3], dtype=np.float32)], [U, "LIST"])
        add("M_np_f32_3", lambda: {"x": np.array([0.1, 0.2, 0.3], dtype=np.float32)}, [U, "MAP"])
        add("L_np_int64_scalar", lambda: [np.int64(2**40)], [U, "LIST"])
    return v


# ---------------------------------------------------------------------------------------------
# write paths. Each takes (db, type_name, key, value). A list, tuple or dict alone as the one argument
# would be read as the parameter list or the named map, so it is wrapped in a list there (as the docs say).


def _one_arg(value):
    return [value] if isinstance(value, (list, tuple, dict)) else value


def _close(rs):
    try:
        if rs is not None:
            rs.close()
    except Exception:  # noqa: BLE001, S110  # nosec B110
        pass


def w_sql_param(db, t, key, value):
    with db.transaction():
        _close(
            db.command(
                "sql",
                f"INSERT INTO {t} SET k = '{key}', w = 'sql_param', v = ?",  # nosec B608
                _one_arg(value),
            )
        )


def w_sql_named(db, t, key, value):
    with db.transaction():
        _close(
            db.command(
                "sql",
                f"INSERT INTO {t} SET k = '{key}', w = 'sql_named', v = :v",  # nosec B608
                {"v": value},
            )
        )


def w_sql_content(db, t, key, value):
    with db.transaction():
        _close(
            db.command(
                "sql",
                f"INSERT INTO {t} CONTENT ?",  # nosec B608
                [{"k": key, "w": "sql_content", "v": value}],
            )
        )


def w_sql_content_named(db, t, key, value):
    with db.transaction():
        _close(
            db.command(
                "sql",
                f"INSERT INTO {t} CONTENT :row",  # nosec B608
                {"row": {"k": key, "w": "sql_content_named", "v": value}},
            )
        )


def w_insert_many(db, t, key, value):
    db.insert_many(t, [{"k": key, "w": "insert_many", "v": value}])


def w_insert_many3(db, t, key, value):
    # three rows of one shape: the native build sends such a chunk as columns, the JVM build as one JSON text
    db.insert_many(
        t, [{"k": key, "w": "insert_many3", "v": value} for _ in range(3)]
    )


def w_record_api(db, t, key, value):
    with db.transaction():
        db.new_document(t).set("k", key).set("w", "record_api").set("v", value).save()


WRITES = (
    ("sql_param", w_sql_param, 1),
    ("sql_named", w_sql_named, 1),
    ("sql_content", w_sql_content, 1),
    ("sql_content_named", w_sql_content_named, 1),
    ("insert_many", w_insert_many, 1),
    ("insert_many3", w_insert_many3, 3),
    ("record_api", w_record_api, 1),
)


# ---------------------------------------------------------------------------------------------
# read paths. Each takes (db, type_name, key, input_value, input_description, expected_rows) and returns the cell's dict.


def _sel(t, key):
    return f"SELECT v FROM {t} WHERE k = '{key}'"  # nosec B608


def _star(t, key):
    return f"SELECT FROM {t} WHERE k = '{key}'"  # nosec B608


def _out(rows_n, expected, present, x, inp, inp_desc, extra=None):
    d = {"n": rows_n}
    if extra:
        d.update(extra)
    if not present:
        d["missing"] = True
        return d
    dx = describe(x)
    d["v"] = dx
    d["eq"] = dx == inp_desc
    d["eqv"] = loose_equal(x, inp)
    return d


def _no_row():
    return {"err": "no-row"}


def r_to_list(db, t, key, inp, inp_desc, exp):
    rows = db.query("sql", _sel(t, key)).to_list()
    if not rows:
        return _no_row()
    return _out(len(rows), exp, "v" in rows[0], rows[0].get("v"), inp, inp_desc)


def r_to_list_star(db, t, key, inp, inp_desc, exp):
    rows = db.query("sql", _star(t, key)).to_list()
    if not rows:
        return _no_row()
    return _out(len(rows), exp, "v" in rows[0], rows[0].get("v"), inp, inp_desc)


def r_result_get(db, t, key, inp, inp_desc, exp):
    rows = list(db.query("sql", _sel(t, key)))
    if not rows:
        return _no_row()
    r = rows[0]
    return _out(len(rows), exp, r.has_property("v"), r.get("v"), inp, inp_desc)


def r_first_get(db, t, key, inp, inp_desc, exp):
    r = db.query("sql", _sel(t, key)).first()
    if r is None:
        return _no_row()
    return _out(1, exp, r.has_property("v"), r.get("v"), inp, inp_desc)


def r_to_dict(db, t, key, inp, inp_desc, exp):
    r = db.query("sql", _sel(t, key)).first()
    if r is None:
        return _no_row()
    d = r.to_dict()
    return _out(1, exp, "v" in d, d.get("v"), inp, inp_desc)


def r_to_json_list(db, t, key, inp, inp_desc, exp):
    rows = db.query("sql", _sel(t, key)).to_json_list()
    if not rows:
        return _no_row()
    return _out(len(rows), exp, "v" in rows[0], rows[0].get("v"), inp, inp_desc)


def r_to_columns(db, t, key, inp, inp_desc, exp):
    rs = db.query("sql", _sel(t, key))
    if not hasattr(rs, "to_columns"):
        _close(rs)
        return {"absent": "to_columns"}
    cols = rs.to_columns()
    if cols is None:
        return {"none": True}
    if "v" not in cols:
        return {"missing": True, "cols": sorted(cols)}
    col = cols["v"]
    head = {
        "col_t": tname(col),
        "col_dtype": str(getattr(col, "dtype", "")),
        "col_shape": list(getattr(col, "shape", [])),
    }
    if len(col) == 0:
        return {"err": "no-row", **head}
    return _out(len(col), exp, True, col[0], inp, inp_desc, head)


def r_to_dataframe(db, t, key, inp, inp_desc, exp):
    rs = db.query("sql", _sel(t, key))
    if not hasattr(rs, "to_dataframe"):
        _close(rs)
        return {"absent": "to_dataframe"}
    df = rs.to_dataframe()
    if "v" not in df.columns:
        return {"missing": True, "cols": [str(c) for c in df.columns]}
    s = df["v"]
    head = {"col_dtype": str(s.dtype)}
    if len(s) == 0:
        return {"err": "no-row", **head}
    return _out(len(s), exp, True, s.iloc[0], inp, inp_desc, head)


def r_to_arrow(db, t, key, inp, inp_desc, exp):
    rs = db.query("sql", _sel(t, key))
    if not hasattr(rs, "to_arrow"):
        _close(rs)
        return {"absent": "to_arrow"}
    tab = rs.to_arrow()
    if tab is None:
        return {"none": True}
    if "v" not in tab.column_names:
        return {"missing": True, "cols": list(tab.column_names)}
    head = {"arrow_type": str(tab.schema.field("v").type)}
    items = tab.column("v").to_pylist()
    if not items:
        return {"err": "no-row", **head}
    return _out(len(items), exp, True, items[0], inp, inp_desc, head)


def r_record_get(db, t, key, inp, inp_desc, exp):
    r = db.query("sql", _star(t, key)).first()
    if r is None:
        return _no_row()
    el = r.get_element()
    if el is None:
        return {"err": "no-element"}
    return _out(1, exp, el.has_property("v"), el.get("v"), inp, inp_desc)


def r_lookup_rid(db, t, key, inp, inp_desc, exp):
    r = db.query("sql", _star(t, key)).first()
    if r is None:
        return _no_row()
    el = db.lookup_by_rid(r.get_rid())
    if el is None:
        return {"err": "no-element"}
    return _out(1, exp, el.has_property("v"), el.get("v"), inp, inp_desc)


# the readers that return the value as a Python object the record holds (compare.py reports INPUT-MISMATCH for these only)
READS = (
    ("to_list", r_to_list),
    ("to_list_star", r_to_list_star),
    ("result_get", r_result_get),
    ("first_get", r_first_get),
    ("to_dict", r_to_dict),
    ("record_get", r_record_get),
    ("lookup_rid", r_lookup_rid),
    ("to_json_list", r_to_json_list),
    ("to_columns", r_to_columns),
    ("to_dataframe", r_to_dataframe),
    ("to_arrow", r_to_arrow),
)


# ---------------------------------------------------------------------------------------------
# main


def type_name_for(decl):
    return "PV_undecl" if decl is None else f"PV_{decl}"


def setup_types(db, decls):
    """Create one document type per declared type (property v of that type, schemaless for None) and an index on k.
    Returns {decl: error text or None}."""
    status = {}
    for decl in decls:
        t = type_name_for(decl)
        err = None
        try:
            try:
                db.command("sql", f"CREATE DOCUMENT TYPE {t} BUCKETS 1")
            except Exception:  # noqa: BLE001
                db.command("sql", f"CREATE DOCUMENT TYPE {t}")
            db.command("sql", f"CREATE PROPERTY {t}.k STRING")
            db.command("sql", f"CREATE INDEX ON {t} (k) NOTUNIQUE")
            if decl is not None:
                db.command("sql", f"CREATE PROPERTY {t}.v {decl}")
        except Exception as e:  # noqa: BLE001
            err = exc_desc(e)
        status[decl] = err
    return status


def rollback_quietly(db):
    try:
        if db.is_transaction_active():
            db.rollback()
    except Exception:  # noqa: BLE001, S110  # nosec B110
        pass


def main():
    global WORKDIR
    if len(sys.argv) != 2:
        print("usage: probe.py <workdir>", file=sys.stderr)
        return 2
    WORKDIR = os.path.abspath(sys.argv[1])
    if WORKDIR in ("/", "/tmp"):
        print("refusing to use /tmp or / itself as the work dir", file=sys.stderr)
        return 2
    os.makedirs(WORKDIR, exist_ok=True)
    db_path = os.path.join(WORKDIR, "db")
    if os.path.exists(db_path):
        print(f"{db_path} exists: pass a fresh work dir", file=sys.stderr)
        return 2

    raw_line(f"VAL backend {arcadedb.__backend__} {arcadedb.__version__}")

    values = build_values()
    decl_set = []
    for _vid, _f, decls in values:
        for d in decls:
            if d not in decl_set:
                decl_set.append(d)

    # the cell plan: input lines, then per (value, decl, write) one write cell and one cell per reader
    plan = 0
    for _vid, _f, decls in values:
        plan += 1  # input/<vid>
        plan += len(decls) * len(WRITES) * (1 + len(READS))
    raw_line(f"PLAN {plan}")

    versions = {
        "python": sys.version.split()[0],
        "numpy": getattr(np, "__version__", None),
    }
    for mod in ("pandas", "pyarrow"):
        try:
            versions[mod] = __import__(mod).__version__
        except Exception as e:  # noqa: BLE001
            versions[mod] = f"missing:{type(e).__name__}"
    emit_info("env", versions)

    db = arcadedb.create_database(db_path)
    try:
        probe_rs = db.query("sql", "SELECT 1 AS x")
        emit_info(
            "readers",
            {
                name: hasattr(probe_rs, name)
                for name in (
                    "to_list",
                    "first",
                    "to_json_list",
                    "to_columns",
                    "to_dataframe",
                    "to_arrow",
                )
            },
        )
        _close(probe_rs)
        type_status = setup_types(db, decl_set)
        emit_info("types", {("undecl" if d is None else d): s for d, s in type_status.items()})

        for vid, factory, decls in values:
            try:
                inp0 = factory()
                inp_desc = describe(inp0)
            except Exception as e:  # noqa: BLE001
                inp0, inp_desc = None, exc_desc(e)
            emit(f"input/{vid}", inp_desc)
            for decl in decls:
                dname = "undecl" if decl is None else decl
                t = type_name_for(decl)
                for wname, wfn, expected in WRITES:
                    key = f"{vid}/{dname}/{wname}"
                    ok = False
                    if type_status.get(decl):
                        res = {"skip": "declare-failed", **type_status[decl]}
                    else:
                        try:
                            wfn(db, t, key, factory())
                            res = {"ok": True}
                            ok = True
                        except Exception as e:  # noqa: BLE001
                            res = exc_desc(e)
                            rollback_quietly(db)
                    emit(f"{key}/write", res)
                    for rname, rfn in READS:
                        cell = f"{key}/{rname}"
                        if not ok:
                            emit(cell, {"skip": "write-failed"})
                            continue
                        try:
                            emit(cell, rfn(db, t, key, inp0, inp_desc, expected))
                        except Exception as e:  # noqa: BLE001
                            emit(cell, exc_desc(e))
    finally:
        try:
            db.close()
        except Exception as e:  # noqa: BLE001
            raw_line(f"VAL info/close {jdump(exc_desc(e))}")
        raw_line(f"DONE {_printed - _info_count}")
    return 0


_info_count = 0


def emit_info(name, obj):
    """An info line: printed like a cell but not part of the PLAN/DONE count."""
    global _info_count
    _info_count += 1
    emit(f"info/{name}", obj)


if __name__ == "__main__":
    sys.exit(main())
