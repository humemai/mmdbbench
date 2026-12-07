#!/usr/bin/env python3
"""REMOVE WHEN: the insert-many-temporal-ab-laptop study is finished. kinds_probe.py KIND: the stored-value differential. One insert_many call per type with rows that each hold ONE value of one of 10 kinds (naive datetime with
microseconds, UTC+9 datetime, date, Decimal, Decimal 1E+3, bytes, np.int64, np.float64, np.float32, np.bool_) and one row with None, into a DECLARED type (DATETIME, DATE, DECIMAL, BINARY, LONG, DOUBLE, FLOAT, BOOLEAN properties)
and a SCHEMALESS type. Prints `DIFF <json>`: the path counters (how the chunk went in) and, per record, (python type, repr) of every stored value. prep.sh compares arm A (per-row path) with arm B (bulk path)."""
import datetime as dt, decimal, json, os, shutil, sys
import numpy as np
KIND = sys.argv[1]; counts = {}
def bump(k): counts[k] = counts.get(k, 0) + 1
if KIND == "native":
    import arcadedb_native as a
    from arcadedb_native._native import lib
    _o = lib.call
    def _c(name, *args): bump(name); return _o(name, *args)
    lib.call = _c
else:
    import arcadedb_embedded as a
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"kinds_{KIND}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
if KIND == "jvm":
    cls = type(db); _nd = cls.new_document
    def _newdoc(self, *x, **k): bump("new_document"); return _nd(self, *x, **k)
    cls.new_document = _newdoc
D = decimal.Decimal; z = dt.timezone(dt.timedelta(hours=9))
ROWS = [("dt", dt.datetime(2026, 5, 6, 7, 8, 9, 123456)), ("dtz", dt.datetime(2026, 5, 6, 7, 8, 9, 654321, tzinfo=z)), ("d", dt.date(2026, 5, 6)), ("dec", D("12345.6789")), ("dec2", D("1E+3")), ("bin", b"\x00\xff abc\x7f"),
        ("i", np.int64(2**40 + 5)), ("f", np.float64(0.1)), ("f32", np.float32(0.1)), ("b", np.bool_(True)), ("nul", None), ("plain", 7)]
for t, decl in (("T1", True), ("T2", False)):
    db.command("sql", f"CREATE DOCUMENT TYPE {t}").close()
    if decl:
        for p, ty in (("id", "INTEGER"), ("dt", "DATETIME"), ("dtz", "DATETIME"), ("d", "DATE"), ("dec", "DECIMAL"), ("dec2", "DECIMAL"), ("bin", "BINARY"), ("i", "LONG"), ("f", "DOUBLE"), ("f32", "FLOAT"), ("b", "BOOLEAN")):
            db.command("sql", f"CREATE PROPERTY {t}.{p} {ty}").close()
out = {}
for t in ("T1", "T2"):
    rows = [{"id": k, name: v} for k, (name, v) in enumerate(ROWS)]
    counts.clear(); db.insert_many(t, rows); path_used = dict(counts)
    got = []
    for rec in db.query("sql", f"SELECT FROM {t} ORDER BY id").to_list():
        got.append({k: [type(v).__name__, repr(v)] for k, v in sorted(rec.items()) if not k.startswith("@") and k != "rid"})
    out[t] = {"path": path_used, "records": got}
print("\nDIFF " + json.dumps(out, sort_keys=True), flush=True)
os._exit(0)
