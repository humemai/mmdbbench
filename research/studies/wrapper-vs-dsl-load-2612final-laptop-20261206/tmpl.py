#!/usr/bin/env python3
"""tmpl.py SHAPE DBDIR ROOT: the template of the load study is an EMPTY database (every process creates its schema and loads its rows
itself, as the study of 2026-10-26 did). Builds it on the pinned native wheel and prints "TEMPLATE ok SHAPE"."""
import os
import sys

sys.path.insert(0, os.environ["CELL_TREE"])
import arcadedb as a  # noqa: E402

SHAPE, OUT = sys.argv[1], sys.argv[2]
db = a.create_database(OUT)
n = int(db.query("sql", "SELECT count(*) AS c FROM schema:types").to_list()[0]["c"])
ok = a.__backend__ == "native" and SHAPE == "empty" and n == 0
db.close()
print(f"built {SHAPE} backend={a.__backend__} types={n}", flush=True)
print(f"TEMPLATE ok {SHAPE}" if ok else f"TEMPLATE failed {SHAPE}", flush=True)
sys.stdout.flush()
os._exit(0 if ok else 1)
