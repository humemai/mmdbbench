#!/usr/bin/env python3
"""Phase 8 bulk-write workloads (untimed direction, NOT ab.py). usage: nv8.py WORKLOAD DIRROOT [N]
WORKLOAD: row (nv.py sql load: per-row INSERT ... SET, 10k-row transactions), im (insert_many of N dict rows),
many (native only: the same INSERT once per row, 10k rows per crossing: _command_many), edge (nv.py graph: 100k vertices, N per-row CREATE EDGE),
edgemany (native only: the same edges, 10k per crossing). Prints one line NV8 {json}: seconds, and on native the Java-side step timers per call (us)."""
import json, os, random, resource, shutil, sys, time
import arcadedb_embedded as a

wl, root = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else (1_000_000 if wl in ("row", "im", "many") else 200_000)
backend = os.environ.get("ARCADEDB_BACKEND", "jpype")
path = os.path.join(root, f"nv8_{wl}_{backend}"); shutil.rmtree(path, ignore_errors=True)
R = {"backend": backend, "workload": wl, "N": N, "tag": os.environ.get("NV8_TAG", "")}
db = a.create_database(path)
pc = time.perf_counter
native = backend == "native"
if native:
    from arcadedb_embedded._native import lib
    d0 = lib.diag()["exec_timers_ns"]

def rowv(i): return (i, i % 1000, "c%d" % (i % 20), (i * 37 % 10007) / 7.0)
def schema():
    db.command("sql", "CREATE DOCUMENT TYPE T").close()
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("cat", "STRING"), ("val", "DOUBLE")):
        db.command("sql", "CREATE PROPERTY T.%s %s" % (p, ty)).close()
INS = "INSERT INTO T SET id = ?, grp = ?, cat = ?, val = ?"

if wl == "row":
    schema(); t = pc()
    for s in range(0, N, 10_000):
        with db.transaction():
            for i in range(s, min(s + 10_000, N)):
                db.command("sql", INS, *rowv(i)).close()
    R["load_s"] = round(pc() - t, 3)
elif wl == "im":
    schema(); t = pc()
    def gen():
        for i in range(N):
            r = rowv(i); yield {"id": r[0], "grp": r[1], "cat": r[2], "val": r[3]}
    R["inserted"] = db.insert_many("T", gen())
    R["load_s"] = round(pc() - t, 3)
elif wl == "many":
    schema(); t = pc()
    for s in range(0, N, 10_000):
        with db.transaction():
            db._command_many("sql", INS, [list(rowv(i)) for i in range(s, min(s + 10_000, N))])
    R["load_s"] = round(pc() - t, 3)
else:
    NV = 100_000
    db.command("sql", "CREATE VERTEX TYPE V").close(); db.command("sql", "CREATE PROPERTY V.id INTEGER").close()
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE").close(); db.command("sql", "CREATE EDGE TYPE E").close()
    for s in range(0, NV, 10_000):
        with db.transaction():
            for i in range(s, s + 10_000):
                db.command("sql", "CREATE VERTEX V SET id = ?", i).close()
    rng = random.Random(2); pairs = [(rng.randrange(NV), rng.randrange(NV)) for _ in range(N)]
    E = "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)"
    if native:
        d0 = lib.diag()["exec_timers_ns"]
    t = pc()
    for s in range(0, N, 10_000):
        with db.transaction():
            if wl == "edgemany":
                db._command_many("sql", E, [list(p) for p in pairs[s:s + 10_000]])
            else:
                for x, y in pairs[s:s + 10_000]:
                    db.command("sql", E, x, y).close()
    R["edges_s"] = round(pc() - t, 3)
    R["edge_count"] = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
if native:
    d1 = lib.diag()["exec_timers_ns"]; c = d1["calls"] - d0["calls"]
    R["java_calls"] = c
    if c:
        for k in ("args", "json", "engine", "reply"):
            R["java_%s_us" % k] = round((d1[k] - d0[k]) / c / 1e3, 2)
else:
    pass
if wl in ("row", "im", "many"):
    R["count"] = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
R["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
print("NV8 " + json.dumps(R), flush=True)
sys.stdout.flush()
shutil.rmtree(path, ignore_errors=True)
os._exit(0)
