"""Minimal repro of the 'Error during read lock' lines: cancelling a LIMIT query's parallel scan interrupts a producer inside a page load.
rl57_min.py DIR [ROWS] [ITER] [LIMIT]: builds a narrow table, reopens it, runs ITER x `SELECT ... FROM D LIMIT n`; checks every answer; counts the WARNING lines."""
import os, shutil, sys, time
import arcadedb as a
p = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 200_000; K = int(sys.argv[3]) if len(sys.argv) > 3 else 2000; LIM = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
COLD = os.environ.get('COLD', '1') == '1'
shutil.rmtree(p, ignore_errors=True)
db = a.create_database(p)
db.command("sql", "CREATE DOCUMENT TYPE D").close()
for c, t in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING")):
    db.command("sql", f"CREATE PROPERTY D.{c} {t}").close()
db.command("sql", "CREATE INDEX ON D (id) UNIQUE").close()
for lo in range(0, N, 50000):
    db.insert_many("D", [{"id": i, "grp": i % 1000, "val": i / 7.0, "cat": f"c{i % 20}"} for i in range(lo, min(N, lo + 50000))])
db.close()
db = a.open_database(p)
print(f"backend={a.__backend__} version={a.__version__} rows={N} iterations={K} limit={LIM}", flush=True)
bad = 0; t0 = time.time()
for k in range(K):
    if COLD:
        db.close(); db = a.open_database(p)   # a fresh page cache: the first reads of a run are page LOADS, as in a new process
    rows = db.query("sql", f"SELECT id, grp, val, cat FROM D LIMIT {LIM}").to_list()
    if len(rows) != LIM or any(r["val"] != r["id"] / 7.0 or r["grp"] != r["id"] % 1000 or r["cat"] != f"c{r['id'] % 20}" for r in rows) or len({r["id"] for r in rows}) != LIM:
        bad += 1
print(f"BAD_ANSWERS {bad} of {K} in {time.time() - t0:.1f}s", flush=True)
cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
s = db.query("sql", "SELECT sum(id) AS s FROM D").to_list()[0]["s"]
print(f"AFTER count={cnt} (want {N}) sum={s} (want {N * (N - 1) // 2})", flush=True)
t = time.time(); db.close(); print(f"CLOSE ok in {time.time() - t:.2f}s", flush=True)
db = a.open_database(p); print("REOPEN count", db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"], flush=True); db.close()
shutil.rmtree(p, ignore_errors=True)
os._exit(0)
