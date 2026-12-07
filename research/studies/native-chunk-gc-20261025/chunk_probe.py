#!/usr/bin/env python3
"""REMOVE WHEN: the native-chunk-gc study (README in this folder) is finished.
chunk_probe.py WORKLOAD CHUNK: ONE fresh process, one bulk load at one commit size, UNTIMED (wall printed for the record only).
WORKLOAD docs  = 1M documents D(id UNIQUE, grp, cat, val, txt) via insert_many(commit_every=CHUNK); CHUNK is an integer.
WORKLOAD graph = 200k vertices V(id UNIQUE) + 500k seeded random edges E in one GraphBatch(expected_edge_count=NE, parallel_flush=True);
  CHUNK integer N: create_vertices in calls of N rows (one transaction each) and graph_batch(commit_every=N); CHUNK 'def': the pattern of
  ../native-xms-ab-laptop-20261023/large.py (one create_vertices call, commit_every unset).
Env: BACKEND native (arcadedb_native, default) | jpype (arcadedb_embedded, the JVM wheel); BENCH_WORK (database directory).
Prints RESULT lines (phase wall, peak RSS = VmHWM) and `CHECK ok <workload>` only when the counts equal the generators'. GC lines of the runtime share stdout."""
import json, os, random, shutil, sys, tempfile, time
BACKEND = os.environ.get("ARCADEDB_BACKEND", "native")
if BACKEND == "native":
    import arcadedb_native as a
else:
    import arcadedb_embedded as a
WL, CH = sys.argv[1], sys.argv[2]
N = None if CH == "def" else int(CH)
pc = time.perf_counter
ND = int(os.environ.get("CHUNK_ND", 1_000_000)); NV = int(os.environ.get("CHUNK_NV", 200_000)); NE = int(os.environ.get("CHUNK_NE", 500_000))
WORK = os.environ["BENCH_WORK"]; os.makedirs(WORK, exist_ok=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
d = tempfile.mkdtemp(prefix="chunk-", dir=WORK)
db = a.create_database(os.path.join(d, "db"))
res("rss_open_mib", vm("VmRSS"), "MiB")
if WL == "docs":
    assert N is not None
    for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.id INTEGER", "CREATE PROPERTY D.grp INTEGER", "CREATE PROPERTY D.cat STRING", "CREATE PROPERTY D.val DOUBLE", "CREATE PROPERTY D.txt STRING", "CREATE INDEX ON D (id) UNIQUE"):
        db.command("sql", s).close()
    def gen():
        for k in range(ND):
            yield {"id": k, "grp": k % 1000, "cat": "c%d" % (k % 20), "val": (k * 37 % 10007) / 7.0, "txt": "row-%d-%s" % (k, "x" * (k % 24))}
    print("\nPHASE docs begin", flush=True)
    t = pc(); db.insert_many("D", gen(), commit_every=N); wall = pc() - t
    print("\nPHASE docs end", flush=True)
    res("phase_wall_ms", wall * 1000, "ms")
    counts = (db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"], 0, 0); want = (ND, 0, 0)
else:
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
        db.command("sql", s).close()
    rng = random.Random(100); kw = {} if N is None else {"commit_every": N}
    print("\nPHASE graph begin", flush=True)
    t0 = pc()
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True, **kw) as gb:
        rows = [{"id": k} for k in range(NV)]
        if N is None: rids = gb.create_vertices("V", rows)
        else:
            rids = []
            for s in range(0, NV, N): rids.extend(gb.create_vertices("V", rows[s:s + N]))
        del rows
        t1 = pc()
        for s in range(0, NE, 100_000):
            m = min(100_000, NE - s)
            gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
        del rids
    t2 = pc()
    print("\nPHASE graph end", flush=True)
    res("vertices_ms", (t1 - t0) * 1000, "ms"); res("edges_ms", (t2 - t1) * 1000, "ms"); res("phase_wall_ms", (t2 - t0) * 1000, "ms")
    counts = (0, db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"], db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]); want = (0, NV, NE)
res("peak_rss_mib", vm("VmHWM"), "MiB")
try:
    if BACKEND == "native":
        from arcadedb_native._native import lib as L; diag = json.dumps(L.diag())
    else:
        import jpype; diag = "jvm_args=" + " ".join(str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments())
except Exception as e: diag = "n/a " + repr(e)
print(f"\nINFO {WL} chunk={CH} counts={counts} diag={diag}", flush=True)
assert counts == want, (counts, want)
print(f"\nCHECK ok {WL}", flush=True)
shutil.rmtree(d, ignore_errors=True); sys.stdout.flush(); os._exit(0)
