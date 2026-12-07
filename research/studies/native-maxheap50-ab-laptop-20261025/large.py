#!/usr/bin/env python3
"""REMOVE WHEN: the native-xms-ab-laptop study (README in this folder) is finished.
large.py: the docs and graph phases of ../native-alloc-20261022/scale_probe_dg.py (one client thread), same statements, as ONE fresh process; native backend only (arcadedb_native, ARCADEDB_BACKEND=native).
Env: LARGE_ND (docs, default 6M), LARGE_NV, LARGE_NE (graph, default 2M vertices, 6M edges), BENCH_WORK. Prints `RESULT large_docs_ms|large_graph_ms|large_total_ms <ms>`, `RESULT rss_open_large_mib` (VmRSS after create_database),
`RESULT rss_after_docs_large_mib`, `RESULT peak_rss_large_mib` (VmHWM at the end), `INFO ...`, and `CHECK ok large` only when the counts equal the generators' (untimed, after the clock). The docs are D(id UNIQUE, grp, cat, val, txt) via insert_many;
the graph is V(id UNIQUE) + E in one GraphBatch(parallel_flush=True) with seeded random edges."""
import os, random, shutil, sys, tempfile, time, json
BACKEND = os.environ.get("ARCADEDB_BACKEND", "native")   # native (arcadedb_native) | jpype (the JVM wheel, arcadedb_embedded; stage A only)
if BACKEND == "native":
    import arcadedb_native as a
else:
    import arcadedb_embedded as a
pc = time.perf_counter
ND = int(os.environ.get("LARGE_ND", 6_000_000)); NV = int(os.environ.get("LARGE_NV", 2_000_000)); NE = int(os.environ.get("LARGE_NE", 6_000_000))
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/native-xms-ab-laptop-work/db")); os.makedirs(WORK, exist_ok=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
d = tempfile.mkdtemp(prefix="xms-large-", dir=WORK)
db = a.create_database(os.path.join(d, "db"))
res("rss_open_large_mib", vm("VmRSS"), "MiB")
for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.id INTEGER", "CREATE PROPERTY D.grp INTEGER", "CREATE PROPERTY D.cat STRING", "CREATE PROPERTY D.val DOUBLE", "CREATE PROPERTY D.txt STRING", "CREATE INDEX ON D (id) UNIQUE"):
    db.command("sql", s).close()
def gen():
    for k in range(ND):
        yield {"id": k, "grp": k % 1000, "cat": "c%d" % (k % 20), "val": (k * 37 % 10007) / 7.0, "txt": "row-%d-%s" % (k, "x" * (k % 24))}
t = pc(); db.insert_many("D", gen()); td = (pc() - t) * 1000
res("large_docs_ms", td, "ms"); res("rss_after_docs_large_mib", vm("VmRSS"), "MiB")
nd = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
    db.command("sql", s).close()
def graph():
    rng = random.Random(100)
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
        for s in range(0, NE, 200_000):
            m = min(200_000, NE - s)
            gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
        del rids
t = pc(); graph(); tg = (pc() - t) * 1000
res("large_graph_ms", tg, "ms"); res("large_total_ms", td + tg, "ms"); res("peak_rss_large_mib", vm("VmHWM"), "MiB")
nv = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]; ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
try:
    if BACKEND == "native":
        from arcadedb_native._native import lib as L; diag = json.dumps(L.diag())
    else:
        import jpype; diag = "jvm_args=" + " ".join(str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments())
except Exception as e: diag = "n/a " + repr(e)
res("rss_end_large_mib", vm("VmRSS"), "MiB")
print(f"\nINFO large nd={nd} nv={nv} ne={ne} diag={diag}", flush=True)
assert (nd, nv, ne) == (ND, NV, NE), (nd, nv, ne)
print("\nCHECK ok large", flush=True)
shutil.rmtree(d, ignore_errors=True); sys.stdout.flush(); os._exit(0)
