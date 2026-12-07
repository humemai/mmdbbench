#!/usr/bin/env python3
"""probe_temporal.py KIND (jvm|native) [TREE-is-on-PYTHONPATH]: UNTIMED probe. insert_many of PROBE_N (20,000) rows = two chunks of 10,000, type D(id INTEGER UNIQUE, val DOUBLE, txt STRING, ts DATETIME), in 4 modes:
none (ts None everywhere), one (ONE datetime, row N/4), all (a naive datetime per row), all_aware (UTC+9 per row). Prints one JSON line per mode: seconds, how the chunks went in (counters), the stored value of a row with a datetime."""
import datetime as dt, json, os, shutil, sys, time
KIND = sys.argv[1]; N = int(os.environ.get("PROBE_N", 20000)); counts = {}
def bump(k): counts[k] = counts.get(k, 0) + 1
if KIND == "native":
    import arcadedb_native as a
    from arcadedb_native._native import lib
    _orig = lib.call
    def _counted(name, *args): bump(name); return _orig(name, *args)
    lib.call = _counted
else:
    import arcadedb_embedded as a
    from arcadedb_embedded import core
    _d = core.json_bulk_dumps
    def _dumps(rows):
        try: return _d(rows)
        except (TypeError, ValueError): bump("json_refused"); raise
    core.json_bulk_dumps = _dumps
    _t = getattr(core, "json_bulk_dumps_tagged", None)
    if _t:
        def _tg(rows, *x):
            try: return _t(rows, *x)
            except (TypeError, ValueError): bump("tagged_refused"); raise
        core.json_bulk_dumps_tagged = _tg
root = os.environ.get("PROBE_WORK", os.path.expanduser("~/build-scratch/insert-many-temporal-ab/probe/work")); os.makedirs(root, exist_ok=True)
base = dt.datetime(2026, 1, 1); aware = dt.timezone(dt.timedelta(hours=9))
def rows(mode):
    out = []
    for i in range(N):
        ts = None
        if mode == "all": ts = base + dt.timedelta(seconds=i, microseconds=i % 1000)
        elif mode == "all_aware": ts = (base + dt.timedelta(seconds=i)).replace(tzinfo=aware)
        elif mode == "one" and i == N // 4: ts = base + dt.timedelta(microseconds=123456)
        out.append({"id": i, "val": i * 0.5, "txt": "t%d" % i, "ts": ts})
    return out
for mode in ("none", "one", "all", "all_aware"):
    path = os.path.join(root, f"{KIND}_{mode}"); shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    if KIND == "jvm":
        n_doc = [0]; cls = type(db); _nd = cls.new_document
        def _newdoc(self, *x, **k): n_doc[0] += 1; return _nd(self, *x, **k)
        cls.new_document = _newdoc
    for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.id INTEGER", "CREATE PROPERTY D.val DOUBLE", "CREATE PROPERTY D.txt STRING", "CREATE PROPERTY D.ts DATETIME", "CREATE INDEX ON D (id) UNIQUE"):
        db.command("sql", s).close()
    data = rows(mode); counts.clear()
    t = time.perf_counter(); db.insert_many("D", data); sec = time.perf_counter() - t
    if KIND == "jvm": counts["new_document"] = n_doc[0]; cls.new_document = _nd
    probe_id = N // 4 if mode != "none" else 5
    r = db.query("sql", "SELECT FROM D WHERE id = ?", probe_id).to_list()[0]
    cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
    print(json.dumps({"kind": KIND, "mode": mode, "n": N, "seconds": round(sec, 3), "us_per_row": round(sec / N * 1e6, 1), "count": cnt, "counters": dict(counts),
                      "stored_ts": repr(r.get("ts")), "stored_type": type(r.get("ts")).__name__}), flush=True)
    db.close(); shutil.rmtree(path, ignore_errors=True)
os._exit(0)
