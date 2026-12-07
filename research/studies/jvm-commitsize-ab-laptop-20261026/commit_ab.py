#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-commitsize-ab-laptop study is finished. commit_ab.py WL ARM: ONE fresh process, one bulk load at one commit size, on the JVM wheel (dist arcadedb-jvm, import arcadedb; JPype starts the bundled JRE with the bindings' default heap).
WL docs : 1,000,000 mixed documents of type D (id, grp INTEGER; val DOUBLE; cat, txt STRING; vec ARRAY_OF_FLOATS 32 x float32, seed 7), UNIQUE index on id, loaded exactly as the `rows` workload of
          ../native-columnar-ab-laptop-20261025/bulk_load.py and ../native-commitsize-ab-laptop-20261025/commit_ab.py (dict rows built in 100,000-row slices and handed to insert_many: the row building is part of the timed cost), plus the commit size.
          ARM A = default (no commit_every argument = 10,000 on this build too), B = commit_every=1000, C = commit_every=5000, Z = default again (the A/A control).
WL graph: 200,000 vertices V(id UNIQUE) + 500,000 seeded random edges E in one GraphBatch(expected_edge_count=NE, parallel_flush=True), one client thread, the call pattern of the native study
          ../native-commitsize-ab-laptop-20261025/commit_ab.py. ARM A = default pattern (one create_vertices call = two boundary crossings of 100,000 rows on this build, commit_every unset = one commit per flush), B = create_vertices
          in calls of 1000 rows and graph_batch(commit_every=1000), Z = default again (the A/A control). (ARM C does not exist for graph.)
Env: BENCH_WORK (database root, required), DOCS_N (default 1000000), GRAPH_NV / GRAPH_NE (default 200000 / 500000: dry runs shrink them).
Prints `RESULT <figure> <value> <unit>` lines (the load only: data generation excluded; peak RSS = VmHWM reset to the current RSS just before the timed phase, read right after it) and `CHECK ok <WL>` only when
the counts (and for docs a stored record) are right AND the process runs the JVM backend on G1 (a different GC would make the sidecar figure void). Sidecar runs: the JVM writes its own GC log to a file (-Xlog), not to stdout."""
import os, random, shutil, sys, time
import numpy as np
import arcadedb as a
import jpype
WL, ARM = sys.argv[1], sys.argv[2]
SIZE = {"docs": {"A": None, "B": 1000, "C": 5000, "Z": None}, "graph": {"A": None, "B": 1000, "Z": None}}[WL][ARM]
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"cs_{WL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def jvm_facts():  # (max heap MiB, GC bean names) of the JVM the bindings started
    try:
        mx = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
        return mx, [str(g.getName()) for g in jpype.JClass("java.lang.management.ManagementFactory").getGarbageCollectorMXBeans()]
    except Exception as e: return None, ["?" + type(e).__name__]
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS; if it fails the peak covers the whole process (still equal for all arms)
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
db = a.create_database(path)
heap_mib, gcs = jvm_facts(); g1 = a.__backend__ == "jvm" and any(n.startswith("G1") for n in gcs) and heap_mib is not None
if WL == "docs":
    N = int(os.environ.get("DOCS_N", 1_000_000)); DIM = 32; SLICE = 100_000
    rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
    data = {"id": ids, "grp": ids % 1000, "val": (ids * 37 % 10007) / 7.0, "cat": ["c%d" % (k % 20) for k in range(N)],
            "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)], "vec": rng.standard_normal((N, DIM), dtype=np.float32)}
    names = list(data)
    cmd("CREATE DOCUMENT TYPE D")
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")):
        cmd(f"CREATE PROPERTY D.{p} {ty}")
    cmd("CREATE INDEX ON D (id) UNIQUE")
    kw = {} if SIZE is None else {"commit_every": SIZE}
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); ins = 0.0
    t = pc()
    for lo in range(0, N, SLICE):
        hi = min(N, lo + SLICE)
        lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
        rows = [dict(zip(names, r)) for r in zip(*lists)]
        t1 = pc(); db.insert_many("D", rows, **kw); ins += pc() - t1
    load = pc() - t
    peak = vm("VmHWM")
    cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]
    r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]
    ok = g1 and cnt == N and r["cat"] == data["cat"][7] and r["txt"] == data["txt"][7] and np.array_equal(np.asarray(r["vec"], dtype=np.float32), data["vec"][7])
    res("docs_load_s", load, "s"); res("docs_insert_s", ins, "s"); res("docs_peak_rss_mib", peak, "MiB"); res("docs_rss_pre_mib", rss_pre, "MiB"); res("jvm_heap_max_mib", heap_mib or 0, "MiB")
    info = f"docs arm={ARM} commit_every={'default' if SIZE is None else SIZE} n={N} count={cnt} hwm_reset={ok_hwm} backend={a.__backend__} version={a.__version__} heap_max_mib={heap_mib} gc={"+".join(gcs)}"
else:
    NV = int(os.environ.get("GRAPH_NV", 200_000)); NE = int(os.environ.get("GRAPH_NE", 500_000))
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
        cmd(s)
    rng = random.Random(100); kw = {} if SIZE is None else {"commit_every": SIZE}
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS")
    t0 = pc()
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True, **kw) as gb:
        rows = [{"id": k} for k in range(NV)]
        if SIZE is None: rids = gb.create_vertices("V", rows)
        else:
            rids = []
            for s in range(0, NV, SIZE): rids.extend(gb.create_vertices("V", rows[s:s + SIZE]))
        del rows
        t1 = pc()
        for s in range(0, NE, 100_000):
            m = min(100_000, NE - s)
            gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
        del rids
    t2 = pc()
    peak = vm("VmHWM")
    nv = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]; ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
    ok = g1 and (nv, ne) == (NV, NE)
    res("graph_phase_s", t2 - t0, "s"); res("graph_vertices_s", t1 - t0, "s"); res("graph_edges_s", t2 - t1, "s"); res("graph_peak_rss_mib", peak, "MiB"); res("graph_rss_pre_mib", rss_pre, "MiB"); res("jvm_heap_max_mib", heap_mib or 0, "MiB")
    info = f"graph arm={ARM} commit_every={'default' if SIZE is None else SIZE} nv={nv} ne={ne} hwm_reset={ok_hwm} backend={a.__backend__} version={a.__version__} heap_max_mib={heap_mib} gc={"+".join(gcs)}"
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} {info}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
