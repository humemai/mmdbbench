#!/usr/bin/env python3
"""REMOVE WHEN: the native-colres-ab-laptop study is finished. tmpl_build.py DBDIR: build the database every run of cr_ab.py starts from (UNTIMED, once). The data of ../native-columnar-results-20261025/probe_col.py:
100,000 documents of type D (id UNIQUE, grp, val, cat, txt, vec = 32 float32), 5,000 vertices P (id UNIQUE) with 10 random out-edges E each, seed 7. The image and the Python tree are the pinned ones (env.sh); the data does not
depend on ARCADEDB_NATIVE_COLRES (only the result path does). The database is closed cleanly, then build_template.sh hashes the directory."""
import os, random, shutil, sys, time
dbdir = sys.argv[1]
os.environ["ARCADEDB_BACKEND"] = "native"
import arcadedb_embedded as a
ND, NP, DEG, DIM = 100_000, 5_000, 10, 32
if os.path.exists(dbdir): shutil.rmtree(dbdir)
rng = random.Random(7); t0 = time.time()
db = a.create_database(dbdir)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
    db.command("sql", f"CREATE PROPERTY D.{p} {ty}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
CATS = [f"category-{i}" for i in range(20)]
rows = [{"id": i, "grp": i % 10, "val": rng.random() * 1000, "cat": CATS[i % 20], "txt": "t" + "x" * rng.randint(5, 29), "vec": [rng.random() for _ in range(DIM)]} for i in range(ND)]
for s in range(0, ND, 10_000): db.insert_many("D", rows[s:s + 10_000])
db.command("sql", "CREATE VERTEX TYPE P").close()
db.command("sql", "CREATE PROPERTY P.id INTEGER").close()
db.command("sql", "CREATE EDGE TYPE E").close()
db.command("sql", "CREATE INDEX ON P (id) UNIQUE").close()
with db.transaction():
    for i in range(NP): db.command("sql", "CREATE VERTEX P SET id = ?, name = ?, score = ?", i, f"person-{i}", rng.random()).close()
with db.transaction():
    for i in range(NP):
        for j in rng.sample(range(NP), DEG):
            db.command("sql", "CREATE EDGE E FROM (SELECT FROM P WHERE id = ?) TO (SELECT FROM P WHERE id = ?)", i, j).close()
nd = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]; np_ = db.query("sql", "SELECT count(*) AS c FROM P").to_list()[0]["c"]; ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
ok = (nd, np_, ne) == (ND, NP, NP * DEG)
print(f"built {nd} docs + {np_} vertices / {ne} edges in {time.time() - t0:.1f}s", flush=True)
db.close(); sys.stdout.flush()
print("TEMPLATE ok" if ok else "TEMPLATE FAILED", flush=True); os._exit(0 if ok else 1)
