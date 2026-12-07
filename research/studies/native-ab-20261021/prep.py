#!/usr/bin/env python3
"""prep.py OUTDIR [--dry]: build the shared database all figures copy (DSL only; run once, untimed).

Item (100k docs, unique index on id), Lineitem (300k rows, TPC-H Q1 shape), Vec (20k x 128-d, LSM_VECTOR), a Person/KNOWS graph
(20k vertices, 100k edges). Same database files serve either backend.
"""
import os
import shutil
import sys

import numpy as np

import arcadedb_embedded as a

out = sys.argv[1]
dry = "--dry" in sys.argv
scale = 20 if dry else 1
shutil.rmtree(out, ignore_errors=True)
db = a.create_database(out)
sql = lambda s, *p: db.command("sql", s, *p).close()  # noqa: E731
rng = np.random.default_rng(1)

sql("CREATE DOCUMENT TYPE Item")
sql("CREATE PROPERTY Item.id INTEGER")
sql("CREATE INDEX ON Item (id) UNIQUE")
for start in range(0, 100_000 // scale, 10_000 // scale):
    with db.transaction():
        for i in range(start, min(start + 10_000 // scale, 100_000 // scale)):
            sql("INSERT INTO Item SET id = ?, name = ?, val = ?", i, "item%d" % i, i * 0.25)

sql("CREATE DOCUMENT TYPE Lineitem")
n = 300_000 // scale
flags, stats = ["A", "N", "R"], ["F", "O"]
for start in range(0, n, 10_000 // scale):
    with db.transaction():
        for i in range(start, min(start + 10_000 // scale, n)):
            sql(
                "INSERT INTO Lineitem SET orderkey = ?, qty = ?, price = ?, disc = ?, tax = ?, flag = ?, status = ?, shipdate = date(?, 'yyyy-MM-dd')",
                i, int(rng.integers(1, 50)), float(rng.random() * 1000), float(rng.integers(0, 10) / 100), float(rng.integers(0, 8) / 100),
                flags[i % 3], stats[i % 2], "199%d-%02d-%02d" % (2 + i % 7, 1 + i % 12, 1 + i % 28),
            )

sql("CREATE VERTEX TYPE Vec")
sql("CREATE PROPERTY Vec.vec ARRAY_OF_FLOATS")
data = rng.random((20_000 // scale, 128), dtype=np.float32)
for start in range(0, len(data), 5_000 // scale):
    with db.transaction():
        for i in range(start, min(start + 5_000 // scale, len(data))):
            sql("INSERT INTO Vec SET id = ?, vec = ?", i, data[i].tolist())
sql('CREATE INDEX ON Vec (vec) LSM_VECTOR METADATA {"dimensions": 128, "similarity": "EUCLIDEAN"}')

sql("CREATE VERTEX TYPE Person")
sql("CREATE PROPERTY Person.id INTEGER")
sql("CREATE INDEX ON Person (id) UNIQUE")
sql("CREATE EDGE TYPE KNOWS")
np_ = 20_000 // scale
with db.transaction():
    for i in range(np_):
        sql("CREATE VERTEX Person SET id = ?", i)
rng2 = np.random.default_rng(3)
pairs = rng2.integers(0, np_, size=(5 * np_, 2))
for start in range(0, len(pairs), 5_000):
    with db.transaction():
        for x, y in pairs[start : start + 5_000]:
            sql("CREATE EDGE KNOWS FROM (SELECT FROM Person WHERE id = ?) TO (SELECT FROM Person WHERE id = ?)", int(x), int(y))
db.close()
print("prep done", out, flush=True)
os._exit(0)
