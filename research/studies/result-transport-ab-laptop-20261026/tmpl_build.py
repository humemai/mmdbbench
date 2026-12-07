#!/usr/bin/env python3
"""REMOVE WHEN: the result-transport-ab-laptop study is finished. tmpl_build.py WIDTH DBDIR ROWS: build the database one width's runs start from (UNTIMED, once, on the pinned NATIVE wheel tree: build_template.sh sets PYTHONPATH).
ROWS documents of type D (columns of rt_gen.columns(WIDTH), id UNIQUE index), inserted with insert_many in 50,000-row slices; closed cleanly; count and one stored row are checked. Prints `TEMPLATE ok` or exits 1."""
import os, shutil, sys, time
import numpy as np
import arcadedb as a
import rt_gen as g
width, dbdir, nrows = sys.argv[1], sys.argv[2], int(sys.argv[3])
if os.path.exists(dbdir): shutil.rmtree(dbdir)
t0 = time.time(); db = a.create_database(dbdir)
def cmd(s): db.command("sql", s).close()
cmd("CREATE DOCUMENT TYPE D")
for p, ty in g.columns(width): cmd(f"CREATE PROPERTY D.{p} {ty}")
cmd("CREATE INDEX ON D (id) UNIQUE")
for lo in range(0, nrows, g.SLICE):
    db.insert_many("D", g.rows(width, lo, min(nrows, lo + g.SLICE)))
    print(f"{width} {min(nrows, lo + g.SLICE)}/{nrows} {time.time() - t0:.0f}s", flush=True)
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]; e = g.expected_row(width, 7, nrows)
ok = cnt == nrows and all((np.array_equal(np.asarray(r[k], dtype=np.float32), v) if k == "vec" else r[k] == v) for k, v in e.items())
db.close(); print(f"built {width} {cnt} rows in {time.time() - t0:.0f}s, backend {a.__backend__}", flush=True); print("TEMPLATE ok" if ok else "TEMPLATE FAILED", flush=True); sys.stdout.flush(); os._exit(0 if ok else 1)
