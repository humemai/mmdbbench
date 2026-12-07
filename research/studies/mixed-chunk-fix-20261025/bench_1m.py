#!/usr/bin/env python3
"""UNTIMED-grade figure (one run, no ab.py, no claim): insert_many of N rows with one Python datetime per row, fresh process. usage: bench_1m.py KIND(jvm|native) MODE(ts|plain) N."""
import datetime as dt, os, shutil, sys, tempfile, time
kind, mode, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
if kind == "native":
    import arcadedb_embedded as a
    from arcadedb_embedded._native import lib
    calls = {}
    _o = lib.call
    def _c(name, *args):
        calls[name] = calls.get(name, 0) + 1
        return _o(name, *args)
    lib.call = _c
else:
    import arcadedb_embedded as a
    calls = {}
d = tempfile.mkdtemp(prefix="mixed1m_")
db = a.create_database(os.path.join(d, "db"))
if kind == "jvm":
    cls = type(db); _nd = cls.new_document
    def _newdoc(self, *x, **k):
        calls["new_document"] = calls.get("new_document", 0) + 1
        return _nd(self, *x, **k)
    cls.new_document = _newdoc
db.command("sql", "CREATE DOCUMENT TYPE D")
for p, t in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("ts", "DATETIME")):
    db.command("sql", f"CREATE PROPERTY D.{p} {t}")
base = dt.datetime(2026, 1, 1)
def rows():
    for i in range(n):
        r = {"id": i, "grp": i % 100, "val": i * 0.5, "cat": "c%d" % (i % 20), "txt": "text %d" % i}
        if mode == "ts":
            r["ts"] = base + dt.timedelta(seconds=i)
        yield r
t0 = time.perf_counter()
db.insert_many("D", rows())
dt_s = time.perf_counter() - t0
cnt = db.count_type("D")
last = db.query("sql", "SELECT ts FROM D WHERE id = %d" % (n - 1)).first().get("ts") if mode == "ts" else None
print(f"RESULT kind={kind} mode={mode} n={n} insert_many_s={dt_s:.2f} count={cnt} last_ts={last} path_calls={calls}", flush=True)
db.close(); shutil.rmtree(d, ignore_errors=True); os._exit(0)
