#!/usr/bin/env python3
"""REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished. build_dbs.py OUTDIR [docs_small] [docs_medium] [graph]: builds the databases of the study with arm A's tree
(the wheel before the fix; the stored record format is the same in both arms), deterministic (numpy seeds).
  OUTDIR/docs_small   document type T, 100,000 records, 5 properties: id INTEGER (UNIQUE index), name STRING, grp INTEGER, val DOUBLE, cat STRING
  OUTDIR/docs_medium  document type T, 100,000 records, 20 properties + one vector: id INTEGER (UNIQUE index), name STRING, i0..i4 INTEGER, d0..d4 DOUBLE, s0..s4 STRING, b0..b2 BOOLEAN, vec ARRAY_OF_FLOATS (768 x float32)
  OUTDIR/graph        VS (50,000 vertices, the small properties, id UNIQUE) + ES (150,000 random edges VS->VS, seed 100); VM (20,000 vertices, the medium properties, id UNIQUE) + EM (60,000 random edges VM->VM, seed 101)
Writes OUTDIR/<name>.ok when a database is complete. Usage by prep.sh for missing databases (run it through quiet_build before the queue reaches the study)."""
import os, random, shutil, sys
import numpy as np
import arcadedb as a

out = sys.argv[1]
which = sys.argv[2:] or ["docs_small", "docs_medium", "graph"]
N, DIM, SLICE = 100_000, 768, 5_000
NVS, NES, NVM, NEM = 50_000, 150_000, 20_000, 60_000
os.makedirs(out, exist_ok=True)


def sql(db, t):
    r = db.command("sql", t)
    if r is not None:
        r.close()


def small_rows(lo, hi):
    return [dict(id=i, name="n%d-%s" % (i, "x" * (i % 17)), grp=i % 1000, val=(i * 37 % 10007) / 7.0, cat="c%d" % (i % 20)) for i in range(lo, hi)]


def medium_rows(lo, hi):
    rng = np.random.default_rng(1000 + lo)
    vec = rng.standard_normal((hi - lo, DIM), dtype=np.float32).tolist()
    rows = []
    for k, i in enumerate(range(lo, hi)):
        r = dict(id=i, name="n%d-%s" % (i, "x" * (i % 17)))
        for j in range(5):
            r["i%d" % j] = (i * (j + 3)) % 100003
            r["d%d" % j] = ((i * (j + 7)) % 10007) / 7.0
            r["s%d" % j] = "s%d-%d-%s" % (j, i % 997, "y" * ((i + j) % 12))
        for j in range(3):
            r["b%d" % j] = bool((i >> j) & 1)
        r["vec"] = vec[k]
        rows.append(r)
    return rows


SMALL_PROPS = (("id", "INTEGER"), ("name", "STRING"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"))
MEDIUM_PROPS = (("id", "INTEGER"), ("name", "STRING")) + tuple(("i%d" % j, "INTEGER") for j in range(5)) + tuple(("d%d" % j, "DOUBLE") for j in range(5)) \
    + tuple(("s%d" % j, "STRING") for j in range(5)) + tuple(("b%d" % j, "BOOLEAN") for j in range(3)) + (("vec", "ARRAY_OF_FLOATS"),)


def build_docs(name, props, rows_fn):
    path = os.path.join(out, name)
    shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    sql(db, "CREATE DOCUMENT TYPE T")
    for p, ty in props:
        sql(db, "CREATE PROPERTY T.%s %s" % (p, ty))
    sql(db, "CREATE INDEX ON T (id) UNIQUE")
    for lo in range(0, N, SLICE):
        db.insert_many("T", rows_fn(lo, min(N, lo + SLICE)))
    n = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
    db.close()
    assert n == N, n
    open(os.path.join(out, name + ".ok"), "w").write("%s %d\n" % (name, n))


if "docs_small" in which:
    build_docs("docs_small", SMALL_PROPS, small_rows)
if "docs_medium" in which:
    build_docs("docs_medium", MEDIUM_PROPS, medium_rows)
if "graph" in which:
    path = os.path.join(out, "graph")
    shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path)
    for vt, et, props in (("VS", "ES", SMALL_PROPS), ("VM", "EM", MEDIUM_PROPS)):
        sql(db, "CREATE VERTEX TYPE %s" % vt)
        for p, ty in props:
            sql(db, "CREATE PROPERTY %s.%s %s" % (vt, p, ty))
        sql(db, "CREATE INDEX ON %s (id) UNIQUE" % vt)
        sql(db, "CREATE EDGE TYPE %s" % et)
    with db.graph_batch(expected_edge_count=NES + NEM, parallel_flush=True) as gb:
        rs = gb.create_vertices("VS", small_rows(0, NVS))
        rng = random.Random(100)
        gb.new_edges([rs[rng.randrange(NVS)] for _ in range(NES)], "ES", [rs[rng.randrange(NVS)] for _ in range(NES)])
        rm = []
        for lo in range(0, NVM, 2_000):
            rm.extend(gb.create_vertices("VM", medium_rows(lo, min(NVM, lo + 2_000))))
        rng = random.Random(101)
        gb.new_edges([rm[rng.randrange(NVM)] for _ in range(NEM)], "EM", [rm[rng.randrange(NVM)] for _ in range(NEM)])
    counts = [db.query("sql", "SELECT count(*) AS c FROM %s" % t).to_list()[0]["c"] for t in ("VS", "ES", "VM", "EM")]
    db.close()
    assert counts == [NVS, NES, NVM, NEM], counts
    open(os.path.join(out, "graph.ok"), "w").write("VS %d ES %d VM %d EM %d\n" % tuple(counts))
print("built", which, flush=True)
os._exit(0)
