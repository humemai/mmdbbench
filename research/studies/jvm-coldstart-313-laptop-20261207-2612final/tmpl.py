#!/usr/bin/env python3
"""tmpl.py WHEEL_ID DBDIR ROOT: build ONE template database (untimed, once per pinned wheel, with that wheel: CELL_TREE), close it, print "TEMPLATE ok WHEEL_ID".
Document type D(k INTEGER with a UNIQUE index, v = 7k, s = "row-k"), gen.N rows. The same steps for every wheel, so each arm opens a database that its own wheel wrote."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.environ["CELL_TREE"])
import arcadedb as a  # noqa: E402
import gen as S  # noqa: E402

WID, OUT, ROOT = sys.argv[1], sys.argv[2], sys.argv[3]
t0 = time.time()
ok = a.__backend__ == "jvm"
db = a.create_database(OUT)


def cmd(sql):
    r = db.command("sql", sql)
    if r is not None:
        r.close()


for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.k INTEGER", "CREATE PROPERTY D.v INTEGER", "CREATE PROPERTY D.s STRING", "CREATE INDEX ON D (k) UNIQUE"):
    cmd(s)
SLICE = 10_000
for lo in range(0, S.N, SLICE):
    db.insert_many("D", [dict(k=i, v=i * 7, s="row-%d" % i) for i in range(lo, min(S.N, lo + SLICE))])
n = int(db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"])
ok = ok and n == S.N
db.close()
print(f"built {WID} n={n} backend={a.__backend__} seconds={time.time() - t0:.1f}", flush=True)
print(f"TEMPLATE ok {WID}" if ok else f"TEMPLATE failed {WID}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
