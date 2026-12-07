#!/usr/bin/env python3
"""tmpl.py WIDTH DBDIR ROOT: build the database one width's runs start from (untimed, once, on the pinned native wheel, CELL_TREE).
RT_ROWS documents of type D (gen.columns(WIDTH), a unique index on id), inserted with insert_many in 50,000-row slices, closed
cleanly; the count and one stored row are checked. Prints "TEMPLATE ok WIDTH"."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.environ["CELL_TREE"])
import numpy as np  # noqa: E402

import arcadedb as a  # noqa: E402
import gen as g  # noqa: E402

width, dbdir, nrows = sys.argv[1], sys.argv[2], int(os.environ["RT_ROWS"])
t0 = time.time()
db = a.create_database(dbdir)


def cmd(sql):
    db.command("sql", sql).close()


cmd("CREATE DOCUMENT TYPE D")
for prop, kind in g.columns(width):
    cmd(f"CREATE PROPERTY D.{prop} {kind}")
cmd("CREATE INDEX ON D (id) UNIQUE")
for lo in range(0, nrows, g.SLICE):
    db.insert_many("D", g.rows(width, lo, min(nrows, lo + g.SLICE)))
    print(f"{width} {min(nrows, lo + g.SLICE)}/{nrows} {time.time() - t0:.0f}s", flush=True)
count = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
row = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]
want = g.expected_row(width, 7, nrows)
ok = a.__backend__ == "native" and count == nrows and all(
    (np.array_equal(np.asarray(row[k], dtype=np.float32), v) if k == "vec" else row[k] == v) for k, v in want.items())
db.close()
print(f"built {width} {count} rows in {time.time() - t0:.0f}s, backend {a.__backend__}", flush=True)
print(f"TEMPLATE ok {width}" if ok else f"TEMPLATE failed {width}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
