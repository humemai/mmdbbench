#!/usr/bin/env python3
"""REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. tpl_build.py DBPATH: build the template database (UNTIMED, once, NOT a measurement) with the wheel on PYTHONPATH: document type T of bulk_gen.py (TPL_N rows: id UNIQUE index, g NOTUNIQUE index, both created before
the load, rows loaded by insert_many in 100,000-row slices in ascending id order), closed cleanly, then manifest.json next to it. Prints 'TEMPLATE ok rows=N backend=...' only when the counts, the indexes and a stored record are right."""
import json, os, sys, time
import arcadedb as a
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bulk_gen as G
path = sys.argv[1]; N = int(os.environ["TPL_N"]); assert N % 100 == 0, "TPL_N must be a multiple of 100 (100 equal groups)"
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
t0 = time.perf_counter(); g = G.groups(N)
db = a.create_database(path)
cmd("CREATE DOCUMENT TYPE T")
for p, ty in G.PROPS: cmd(f"CREATE PROPERTY T.{p} {ty}")
cmd("CREATE INDEX ON T (id) UNIQUE"); cmd("CREATE INDEX ON T (g) NOTUNIQUE")
for lo in range(0, N, 100_000): db.insert_many("T", G.slice_rows(lo, min(N, lo + 100_000), g))
cnt = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
cg = db.query("sql", "SELECT count(*) AS c FROM T WHERE g = 7").to_list()[0]["c"]
r = db.lookup_by_key("T", ["id"], [7]); e = G.row(7, g)
rec_ok = r is not None and all(abs(float(r.get(k)) - v) < 1e-9 if isinstance(v, float) else r.get(k) == v for k, v in e.items())
plan = str(db.query("sql", "EXPLAIN SELECT FROM T WHERE id = 7").to_list()[0].get("executionPlanAsString", ""))
backend_ok = a.__backend__ == os.environ.get("WANT_BACKEND", a.__backend__)
db.close(); secs = time.perf_counter() - t0
ok = cnt == N and cg == N // 100 and rec_ok and "FETCH FROM INDEX" in plan and backend_ok
json.dump({"rows": N, "wheel": a.__backend__, "version": a.__version__, "type": "T", "indexes": ["id UNIQUE", "g NOTUNIQUE"], "built_s": round(secs, 1)}, open(os.path.join(os.path.dirname(path), "manifest.json"), "w"))
print(f"\nTEMPLATE ok rows={N} backend={a.__backend__} version={a.__version__} built_s={secs:.1f}" if ok else f"\nTEMPLATE FAILED count={cnt} g7={cg} rec_ok={rec_ok} backend_ok={backend_ok} plan={plan!r}", flush=True)
sys.stdout.flush(); os._exit(0 if ok else 1)
