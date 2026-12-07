#!/usr/bin/env python3
"""REMOVE WHEN: the insert-many-temporal-ab-laptop-20261104 study is finished. kinds_probe.py ARM (A|B): the stored-value differential. One insert_many call per type with 17 rows that each hold ONE value of one kind (naive datetime with microseconds, UTC+9 datetime,
whole-second datetime, date, three Decimals, bytes, bytearray, np.int64/int8/uint32/float64/float32/bool_, None, a plain int; the same kinds as tests/test_native_mixed_chunk.py of PR 218), into a DECLARED type (DATETIME, DATE, DECIMAL, BINARY, LONG, INTEGER, DOUBLE, FLOAT, BOOLEAN properties)
and a SCHEMALESS type. Prints `DIFF <json>`: the native entries each insert_many crossed (counters of lib.call) and, per record, (python type, repr) of every stored value. diff_check.py compares arm A (main: the whole chunk through arcadedb_n_exec_many, INSERT ... CONTENT per row)
with arm B (PR 218: arcadedb_n_insert_rows with tagged values). pandas NA/NaT rows are not here (main refuses them on the statement path); the PR's own test covers them."""
import datetime as dt, decimal, json, os, shutil, sys
import numpy as np
import arcadedb as a
from arcadedb._native import lib
ARM = sys.argv[1]; counts = {}
_o = lib.call
def _c(name, *args): counts[name] = counts.get(name, 0) + 1; return _o(name, *args)
lib.call = _c
D = decimal.Decimal; z = dt.timezone(dt.timedelta(hours=9))
VALUES = [("naive_dt", dt.datetime(2026, 5, 6, 7, 8, 9, 123456)), ("aware_dt", dt.datetime(2026, 5, 6, 7, 8, 9, 654321, tzinfo=z)), ("dt_whole_second", dt.datetime(2026, 5, 6, 7, 8, 9)), ("date", dt.date(2026, 5, 6)),
          ("decimal", D("12345.6789")), ("decimal_exp", D("1E+3")), ("decimal_neg", D("-0.50")), ("bytes", b"\x00\xff abc\x7f"), ("bytearray", bytearray(b"ab\x80")), ("np_int64", np.int64(2**40 + 5)), ("np_int8", np.int8(-3)),
          ("np_uint32", np.uint32(4_000_000_000)), ("np_float64", np.float64(0.1)), ("np_float32", np.float32(0.1)), ("np_bool", np.bool_(True)), ("none", None), ("plain_int", 7)]
DECLARED = {"naive_dt": "DATETIME", "aware_dt": "DATETIME", "dt_whole_second": "DATETIME", "date": "DATE", "decimal": "DECIMAL", "decimal_exp": "DECIMAL", "decimal_neg": "DECIMAL", "bytes": "BINARY", "np_int64": "LONG",
            "np_int8": "INTEGER", "np_uint32": "LONG", "np_float64": "DOUBLE", "np_float32": "FLOAT", "np_bool": "BOOLEAN"}
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"kinds_{ARM}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
for t, decl in (("T1", True), ("T2", False)):
    db.command("sql", f"CREATE DOCUMENT TYPE {t}").close()
    db.command("sql", f"CREATE PROPERTY {t}.id INTEGER").close()
    if decl:
        for p, ty in DECLARED.items(): db.command("sql", f"CREATE PROPERTY {t}.{p} {ty}").close()
out = {}
for t in ("T1", "T2"):
    rows = [{"id": k, name: v} for k, (name, v) in enumerate(VALUES)]
    counts.clear(); db.insert_many(t, rows); used = dict(counts)
    got = []
    for rec in db.query("sql", f"SELECT FROM {t} ORDER BY id").to_list():
        got.append({k: [type(v).__name__, repr(v)] for k, v in sorted(rec.items()) if not k.startswith("@") and k != "rid"})
    out[t] = {"entries": {k: v for k, v in used.items() if k in ("arcadedb_n_exec_many", "arcadedb_n_insert_rows", "arcadedb_n_insert_colp")}, "records": got}
print(f"INFO kinds_probe arm={ARM} arcadedb={a.__file__} database_py={sys.modules['arcadedb._native.database'].__file__}", flush=True)
print("DIFF " + json.dumps(out, sort_keys=True), flush=True)
db.close(); shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0)
