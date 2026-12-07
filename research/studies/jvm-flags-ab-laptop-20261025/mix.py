#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-flags-ab-laptop study (README in this folder) is finished. mix.py: ONE fresh process on the JVM wheel (JPype), one session of the work a user does, phases in this order:
 1 ingest docs: insert_many of MIX_ND documents D(id UNIQUE, grp, cat, val, txt)                       -> ingest_docs_ms
 2 ingest vectors: insert_many of MIX_NVEC x 128-d float vectors into P(id, vec), then CREATE INDEX LSM_VECTOR EUCLIDEAN -> ingest_vec_ms, ingest_vecindex_ms
 3 ingest graph: graph_batch (parallel_flush) with MIX_NV vertices V(id UNIQUE) and MIX_NE seeded random edges E       -> ingest_graph_ms;  ingest_load_ms = docs + vectors + graph (the load path, the ParallelGC primary),
   ingest_total_ms = the four ingest figures (adds the vector index build, a long compute step that GC barely touches)
 4 warm lookups: 10,000 `SELECT FROM D WHERE id = ?` x 5 passes                                           -> lookup_warm_ms, lookup_warm_p99_us (pass 5)
 5 warm 2-hop Cypher: MIX_NSTART start vertices x 5 passes                                                  -> two_hop_cypher_warm_ms, two_hop_cypher_warm_p99_us
 6 vector search: 1,000 vectorNeighbors (k=10) x 5 passes                                                  -> vec_search_warm_ms, vec_search_warm_p99_us
 7 memory: peak_rss_mib (VmHWM before the last step), then System.gc() twice -> heap_live_mib (live set), heap_committed_mib, rss_end_mib
Every RESULT row ends with cfg=<g1|parallel|zgc>[+coh], read inside the JVM (HotSpotDiagnosticMXBean), so a row proves which flags ran. `CHECK ok mix` is printed only when, untimed after the clock: row counts equal the generators', the lookup sum
equals Python's, the 2-hop result equals the numpy path count (as ../openj9-ab-laptop-20261024/probe.py), and the first neighbour distance of 50 queries is within 20% of the numpy brute-force minimum (never below it) for >= 90% of them.
Env: MIX_ND, MIX_NVEC, MIX_NV, MIX_NE, MIX_NLOOK (10000), MIX_NSTART (500), MIX_NQ (1000), BENCH_WORK."""
import os, random, shutil, sys, tempfile, time
import numpy as np
import arcadedb as a
import jpype
T = time.perf_counter
ND = int(os.environ.get("MIX_ND", 1_000_000)); NVEC = int(os.environ.get("MIX_NVEC", 100_000)); NV = int(os.environ.get("MIX_NV", 300_000)); NE = int(os.environ.get("MIX_NE", 900_000))
NLOOK = int(os.environ.get("MIX_NLOOK", 10_000)); NSTART = int(os.environ.get("MIX_NSTART", 500)); NQ = int(os.environ.get("MIX_NQ", 1000)); DIM, K = 128, 10
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvmflags-ab-laptop-work/db")); os.makedirs(WORK, exist_ok=True)
d = tempfile.mkdtemp(prefix="mix-", dir=WORK); db = None; CFG = "unset"
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit} cfg={CFG}", flush=True)
def passes(name, fn, n=5):
    outs, ts, rec = [], [], []
    for _ in range(n):
        rec = []; t = T(); outs.append(fn(rec)); ts.append((T() - t) * 1000)
    assert all(o == outs[0] for o in outs), (name, outs)
    res(name + "_warm_ms", ts[-1], "ms"); res(name + "_warm_p99_us", sorted(rec)[max(0, int(0.99 * len(rec)) - 1)] * 1e6, "us")
    print(f"\nINFO {name} passes_ms " + " ".join(f"{x:.1f}" for x in ts), flush=True)
    return outs[0]
try:
    rng = np.random.default_rng(42)
    data = rng.random((NVEC, DIM), dtype=np.float32); queries = rng.random((NQ, DIM), dtype=np.float32)
    grng = np.random.default_rng(100); src = grng.integers(0, NV, NE); dst = grng.integers(0, NV, NE)
    db = a.create_database(os.path.join(d, "db"))   # starts the JVM (lazy)
    MX = jpype.JClass("java.lang.management.ManagementFactory"); HS = jpype.JClass("com.sun.management.HotSpotDiagnosticMXBean")
    hs = MX.getPlatformMXBean(HS.class_)
    def flag(n): return str(hs.getVMOption(n).getValue()) == "true"
    CFG = ("zgc" if flag("UseZGC") else "parallel" if flag("UseParallelGC") else "g1" if flag("UseG1GC") else "other") + ("+coh" if flag("UseCompactObjectHeaders") else "")
    print("\nINFO jvm_args " + " ".join(str(x) for x in MX.getRuntimeMXBean().getInputArguments()) + f" | cfg {CFG} | max_heap_mib {MX.getMemoryMXBean().getHeapMemoryUsage().getMax() / 2**20:.0f} | cpus {os.cpu_count()}/{len(os.sched_getaffinity(0))}", flush=True)
    rss_open = vm("VmRSS")
    for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.id INTEGER", "CREATE PROPERTY D.grp INTEGER", "CREATE PROPERTY D.cat STRING", "CREATE PROPERTY D.val DOUBLE", "CREATE PROPERTY D.txt STRING", "CREATE INDEX ON D (id) UNIQUE",
              "CREATE DOCUMENT TYPE P", "CREATE PROPERTY P.id INTEGER", "CREATE PROPERTY P.vec ARRAY_OF_FLOATS",
              "CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
        db.command("sql", s).close()
    def gen_docs():
        for k in range(ND): yield {"id": k, "grp": k % 1000, "cat": "c%d" % (k % 20), "val": (k * 37 % 10007) / 7.0, "txt": "row-%d-%s" % (k, "x" * (k % 24))}
    def gen_vec():
        for i in range(NVEC): yield {"id": i, "vec": data[i].tolist()}
    t = T(); db.insert_many("D", gen_docs()); docs_ms = (T() - t) * 1000
    t = T(); db.insert_many("P", gen_vec()); vec_ms = (T() - t) * 1000
    t = T(); db.command("sql", f'CREATE INDEX ON P (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}').close(); vecidx_ms = (T() - t) * 1000
    def graph():
        with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
            rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
            for s in range(0, NE, 200_000):
                e = min(s + 200_000, NE)
                gb.new_edges([rids[i] for i in src[s:e].tolist()], "E", [rids[i] for i in dst[s:e].tolist()])
            del rids
    t = T(); graph(); graph_ms = (T() - t) * 1000
    res("ingest_docs_ms", docs_ms, "ms"); res("ingest_vec_ms", vec_ms, "ms"); res("ingest_vecindex_ms", vecidx_ms, "ms"); res("ingest_graph_ms", graph_ms, "ms"); res("ingest_load_ms", docs_ms + vec_ms + graph_ms, "ms"); res("ingest_total_ms", docs_ms + vec_ms + vecidx_ms + graph_ms, "ms")
    res("rss_open_mib", rss_open, "MiB"); res("rss_after_ingest_mib", vm("VmRSS"), "MiB")
    lr = random.Random(1); keys = [lr.randrange(ND) for _ in range(NLOOK)]
    def look(rec):
        tot = 0
        for k in keys:
            t0 = T(); r = db.query("sql", "SELECT FROM D WHERE id = ?", k).to_list(); rec.append(T() - t0); tot += int(r[0]["grp"])
        return tot
    got_look = passes("lookup", look)
    starts = [lr.randrange(NV) for _ in range(NSTART)]
    def hop(rec):
        n = tot = 0
        for i in starts:
            t0 = T(); rows = db.query("opencypher", "MATCH (a:V {id: %d})-[:E]->()-[:E]->(c) RETURN c.id AS cid" % i).to_list(); rec.append(T() - t0); n += len(rows); tot += sum(int(r["cid"]) for r in rows)
        return (n, tot)
    got_hop = passes("two_hop_cypher", hop)
    db.query("sql", f"SELECT vectorNeighbors('P[vec]', ?, {K}) AS r", queries[0]).to_list()   # untimed first call
    def vsearch(rec):
        hits = 0
        for q in queries:
            t0 = T(); hits += len(db.query("sql", f"SELECT vectorNeighbors('P[vec]', ?, {K}) AS r", q).to_list()); rec.append(T() - t0)
        return hits
    got_vec = passes("vec_search", vsearch)
    peak = vm("VmHWM"); res("peak_rss_mib", peak, "MiB")
    for _ in range(2): jpype.JClass("java.lang.System").gc()
    hu = MX.getMemoryMXBean().getHeapMemoryUsage(); res("heap_live_mib", hu.getUsed() / 2**20, "MiB"); res("heap_committed_mib", hu.getCommitted() / 2**20, "MiB"); res("rss_end_mib", vm("VmRSS"), "MiB")
    # untimed checks
    cnt = lambda q: int(db.query("sql", q).to_list()[0]["c"])
    nd, npv, nv, ne = cnt("SELECT count(*) AS c FROM D"), cnt("SELECT count(*) AS c FROM P"), cnt("SELECT count(*) AS c FROM V"), cnt("SELECT count(*) AS c FROM E")
    print(f"\nINFO mix nd={nd} np={npv} nv={nv} ne={ne}", flush=True); assert (nd, npv, nv, ne) == (ND, NVEC, NV, NE), (nd, npv, nv, ne)
    want_look = sum(k % 1000 for k in keys); assert got_look == want_look, (got_look, want_look)
    od = np.bincount(src, minlength=NV); osum = np.bincount(src, weights=dst, minlength=NV)
    pc = np.bincount(src, weights=od[dst], minlength=NV); ps = np.bincount(src, weights=osum[dst], minlength=NV)
    sl = src[src == dst]; slc = np.bincount(sl, minlength=NV); sls = slc * np.arange(NV); S = np.array(starts)
    w_sql = (int(pc[S].sum()), int(ps[S].sum())); w_cy = (w_sql[0] - int(slc[S].sum()), w_sql[1] - int(sls[S].sum()))
    print(f"\nCHK two_hop_cypher {got_hop} want {w_cy} or {w_sql}", flush=True); assert tuple(got_hop) in (w_sql, w_cy), (got_hop, w_sql, w_cy)
    assert got_vec == NQ, (got_vec, NQ)   # one result row (a list of K neighbours) per query
    ok = 0; mode = None
    for qi in range(50):
        r = db.query("sql", f"SELECT vectorNeighbors('P[vec]', ?, {K}) AS r", queries[qi]).to_list()[0]["r"][0]
        got = float(r["distance"] if isinstance(r, dict) else r.get("distance"))
        d2 = float(((data - queries[qi]) ** 2).sum(axis=1).min()); d1 = float(np.sqrt(d2))
        if mode is None: mode = "squared" if abs(got - d2) < abs(got - d1) else "plain"
        want = d2 if mode == "squared" else d1
        ok += (want * (1 - 1e-4) <= got <= want * 1.2)
    print(f"\nINFO vec top1_distance_within_20pct={ok}/50 mode={mode}", flush=True); assert ok >= 45, ok
    print("\nCHECK ok mix", flush=True)
finally:
    try:
        if db is not None: db.close()
    except Exception: pass
    shutil.rmtree(d, ignore_errors=True); sys.stdout.flush()
os._exit(0)
