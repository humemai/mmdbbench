#!/usr/bin/env python3
"""REMOVE WHEN: the native-point-read-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR #147 and folded into DECISIONS. build_dbs.py OUTDIR: builds the two databases the study reads, with the dev1 tree (arm A's code), exactly as
../bindings-profile-20261025/profile_workloads.py ingests them at PROF_SIZE=full: OUTDIR/docs = 1,000,000 documents of type D (id, grp INTEGER; val DOUBLE; cat, txt STRING; vec ARRAY_OF_FLOATS 32 x float32, UNIQUE index on id,
slices of 100,000 rows) and OUTDIR/graph = 200,000 vertices V(id UNIQUE, grp) + 500,000 random edges E (seed 100). Usage: build_dbs.py OUTDIR [docs] [graph] (default both). Writes OUTDIR/<name>.ok (the count) when that database is complete. Run by prep.sh for a missing database (the docs database of this study is a copy of the one the profile built)."""
import os, random, shutil, sys
import numpy as np
import arcadedb as a
out = sys.argv[1]; N, DIM, SL, NV, NE = 1_000_000, 32, 100_000, 200_000, 500_000
os.makedirs(out, exist_ok=True); which = sys.argv[2:] or ["docs", "graph"]
def sql(db, t):
    r = db.command("sql", t)
    if r is not None: r.close()
if "docs" in which:
  path = os.path.join(out, "docs"); shutil.rmtree(path, ignore_errors=True)
  db = a.create_database(path)
  ids = np.arange(N, dtype=np.int64); vec = np.random.default_rng(7).standard_normal((N, DIM), dtype=np.float32)
  cat = ["c%d" % (k % 20) for k in range(N)]; txt = ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)]; grp, val = (ids % 1000), (ids * 37 % 10007) / 7.0
  sql(db, "CREATE DOCUMENT TYPE D")
  for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")): sql(db, f"CREATE PROPERTY D.{p} {ty}")
  sql(db, "CREATE INDEX ON D (id) UNIQUE")
  for lo in range(0, N, SL):
      hi = min(N, lo + SL)
      db.insert_many("D", [dict(id=i, grp=g, val=v, cat=c, txt=t, vec=x) for i, g, v, c, t, x in zip(ids[lo:hi].tolist(), grp[lo:hi].tolist(), val[lo:hi].tolist(), cat[lo:hi], txt[lo:hi], vec[lo:hi].tolist())])
  nd = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]; db.close()
  assert nd == N, nd
  open(os.path.join(out, 'docs.ok'), 'w').write(f'docs {nd}\n')
if "graph" in which:
  path = os.path.join(out, "graph"); shutil.rmtree(path, ignore_errors=True)
  db = a.create_database(path)
  for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE PROPERTY V.grp INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): sql(db, s)
  rng = random.Random(100)
  with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
      rids = gb.create_vertices("V", [{"id": k, "grp": k % 100} for k in range(NV)])
      for s in range(0, NE, 100_000):
          m = min(100_000, NE - s)
          gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
  nv = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]; ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]; db.close()
  assert (nv, ne) == (NV, NE), (nv, ne)
  open(os.path.join(out, 'graph.ok'), 'w').write(f'vertices {nv}\nedges {ne}\n')
print('built', which, flush=True); os._exit(0)
