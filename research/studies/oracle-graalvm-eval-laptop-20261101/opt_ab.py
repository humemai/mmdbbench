#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study (README in this folder) is finished. COPY of ../native-opt-ab-laptop-20261025/opt_ab.py with two additions that change nothing at the defaults: OPT_SEED (shifts every generator seed and the value multiplier; the timed study runs 0 = the native-opt workloads byte for byte; PGO training runs 17) and OPT_TEARDOWN=1 (tear the isolate down before exit so an instrumented image writes its profile). opt_ab.py WL ARM: ONE fresh process on the native wheel's Python tree (import arcadedb_native); the arm is only a label here,
the native image is whatever ARCADEDB_NATIVE_LIB points at (run_one.sh sets it per arm) and this script CHECKS that the mapped libarcadedb.so is that file (a silent fall-back to the shipped image would void an arm).
WL warm  : WARM figures, WARM_N documents T(id INTEGER UNIQUE, grp, cat, val) + a WARM_NV-vertex / WARM_NE-edge graph (V.id UNIQUE, E), built untimed, then every figure is the MEDIAN of WARM_PASSES timed passes after WARM_WARMUPS untimed passes:
   warm_lookup_ms     WARM_LOOK indexed point lookups  SELECT FROM T WHERE id = ?   (one client thread)
   warm_agg_ms        SELECT grp, count(*), sum(val), avg(val) FROM T GROUP BY grp ORDER BY grp   (1000 groups over WARM_N rows)
   warm_cypher2hop_ms WARM_STARTS two-hop openCypher queries  MATCH (a:V {id: i})-[:E]->()-[:E]->(c) RETURN c.id
   warm_mixed_ms      a fixed mixed read workload, WARM_THREADS client threads x WARM_MIX_OPS ops each (80% id lookup, 10% indexed range count+sum over 100 ids, 10% Cypher one-hop count); time to finish all ops = the inverse of the
                      mixed read throughput (ops/s, reported as warm_mixed_ops_s); the Python client and ctypes call cost is the same for every arm and dilutes the ratio a little.
   reported: warm_peak_rss_mib (VmHWM, whole process), warm_rss_end_mib.
WL ingest: bulk ingest with the default commit sizes: DOCS_N mixed documents (id UNIQUE, grp, val, cat, txt, vec 32 x float32; the generator of ../native-commitsize-ab-laptop-20261025/commit_ab.py) through insert_many, then GRAPH_NV vertices + GRAPH_NE edges in one
   GraphBatch(parallel_flush=True). Figures: ingest_docs_insert_s (time inside insert_many), ingest_docs_total_s (row building included), ingest_graph_s, ingest_peak_rss_mib (VmHWM reset before the load).
Prints `RESULT <figure> <value> <unit>`, `INFO ...`, and `CHECK ok <WL>` only when the answers equal the values computed in numpy/Python from the generators. Env: BENCH_WORK (required) and the size knobs above (dry runs shrink them)."""
import math, os, random, shutil, statistics, sys, threading, time
import numpy as np
import arcadedb as a
WL, ARM = sys.argv[1], sys.argv[2]
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"opt_{WL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def env(k, d): return int(os.environ.get(k, d))
SEED = env("OPT_SEED", 0)   # 0 = the timed workloads (identical to native-opt); PGO training uses another seed
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def info(s): print(f"\nINFO {s}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def sql(db, s, *p): db.command("sql", s, *p).close()
db = a.create_database(path)
want_lib = os.environ.get("ARCADEDB_NATIVE_LIB")
mapped = sorted({l.split()[-1] for l in open("/proc/self/maps") if "libarcadedb" in l})
lib_ok = (not want_lib) or (len(mapped) == 1 and os.path.realpath(mapped[0]) == os.path.realpath(want_lib))
info(f"arm={ARM} wl={WL} lib_mapped={','.join(mapped)} lib_wanted={want_lib} lib_ok={lib_ok}")
ok = lib_ok
if WL == "warm":
    N = env("WARM_N", 1_000_000); NV = env("WARM_NV", 100_000); NE = env("WARM_NE", 500_000); LOOK = env("WARM_LOOK", 10_000); STARTS = env("WARM_STARTS", 1000)
    PASSES = env("WARM_PASSES", 5); WARMUPS = env("WARM_WARMUPS", 2); NT = env("WARM_THREADS", 2); OPS = env("WARM_MIX_OPS", 15_000)
    # --- untimed build
    ids = np.arange(N, dtype=np.int64); grp = ids % 1000
    data = {"id": ids, "grp": grp, "cat": ["c%d" % (k % 20) for k in range(N)], "val": (ids * (37 + 2 * SEED) % 10007) / 7.0}; names = list(data)
    sql(db, "CREATE DOCUMENT TYPE T")
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("cat", "STRING"), ("val", "DOUBLE")): sql(db, f"CREATE PROPERTY T.{p} {ty}")
    sql(db, "CREATE INDEX ON T (id) UNIQUE")
    for lo in range(0, N, 100_000):
        hi = min(N, lo + 100_000); lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
        db.insert_many("T", [dict(zip(names, r)) for r in zip(*lists)])
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): sql(db, s)
    rng = random.Random(2 + SEED); pairs = [(rng.randrange(NV), rng.randrange(NV)) for _ in range(NE)]; starts = [rng.randrange(NV) for _ in range(STARTS)]
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
        for s in range(0, NE, 100_000):
            ch = pairs[s:s + 100_000]; gb.new_edges([rids[x] for x, _ in ch], "E", [rids[y] for _, y in ch])
        del rids
    cnt = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]; ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
    ok = ok and cnt == N and ne == NE
    # --- expected answers (numpy / Python, untimed)
    src = np.array([p[0] for p in pairs]); dst = np.array([p[1] for p in pairs]); od = np.bincount(src, minlength=NV); osum = np.bincount(src, weights=dst, minlength=NV)
    pcnt = np.bincount(src, weights=od[dst], minlength=NV); psum = np.bincount(src, weights=osum[dst], minlength=NV)
    sl = src[src == dst]; slc = np.bincount(sl, minlength=NV); sls = slc * np.arange(NV); S = np.array(starts)
    w_sql = (int(pcnt[S].sum()), int(psum[S].sum())); w_cy = (w_sql[0] - int(slc[S].sum()), w_sql[1] - int(sls[S].sum()))
    rk = random.Random(1 + SEED); keys = [rk.randrange(N) for _ in range(LOOK)]; w_look = sum(k % 1000 for k in keys)
    def same(x, y):  # passes agree: ints and strings exactly, floats to 1e-9 relative (2026-10-31: the engine aggregates in a run-dependent order at full size, so the last bits of a float sum differ between passes)
        if isinstance(x, float) or isinstance(y, float):
            return math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-12)
        if isinstance(x, (list, tuple)) and isinstance(y, (list, tuple)):
            return len(x) == len(y) and all(same(u, v) for u, v in zip(x, y))
        return x == y
    def timed(name, fn, want_ok):
        for _ in range(WARMUPS): fn()
        ts, outs = [], []
        for _ in range(PASSES):
            t = pc(); outs.append(fn()); ts.append((pc() - t) * 1000)
        good = all(same(o, outs[0]) for o in outs) and want_ok(outs[0])
        res(name, statistics.median(ts), "ms"); info(f"{name} passes_ms " + " ".join(f"{x:.1f}" for x in ts) + f" answer_ok={good}")
        return good
    def look():
        tot = 0
        for k in keys: tot += int(db.query("sql", "SELECT FROM T WHERE id = ?", k).to_list()[0]["grp"])
        return tot
    def agg(): return [(int(r["grp"]), int(r["n"]), float(r["s"]), float(r["m"])) for r in db.query("sql", "SELECT grp, count(*) AS n, sum(val) AS s, avg(val) AS m FROM T GROUP BY grp ORDER BY grp").to_list()]
    cn = np.bincount(grp, minlength=1000); sb = np.bincount(grp, weights=data["val"], minlength=1000)
    def agg_ok(g): return [x[0] for x in g] == list(range(1000)) and [x[1] for x in g] == cn.tolist() and np.allclose([x[2] for x in g], sb, rtol=1e-9)
    def hop():
        n = tot = 0
        for i in starts:
            rows = db.query("opencypher", "MATCH (a:V {id: %d})-[:E]->()-[:E]->(c) RETURN c.id AS cid" % i).to_list(); n += len(rows); tot += sum(int(r["cid"]) for r in rows)
        return (n, tot)
    g1 = timed("warm_lookup_ms", look, lambda v: v == w_look); g2 = timed("warm_agg_ms", agg, agg_ok); g3 = timed("warm_cypher2hop_ms", hop, lambda v: v in (w_sql, w_cy))
    plans, w_mix = [], 0
    for t in range(NT):
        r = random.Random(1000 + t + 7 * SEED); plan = []
        for _ in range(OPS):
            x = r.random()
            if x < 0.8: k = r.randrange(N); plan.append((0, k)); w_mix += k % 1000
            elif x < 0.9: plan.append((1, r.randrange(N - 100))); w_mix += 100
            else: v = r.randrange(NV); plan.append((2, v)); w_mix += int(od[v])
        plans.append(plan)
    def worker(plan, out, i, bar):
        tot = 0; bar.wait()
        for kind, x in plan:
            if kind == 0: tot += int(db.query("sql", "SELECT FROM T WHERE id = ?", x).to_list()[0]["grp"])
            elif kind == 1: tot += int(db.query("sql", "SELECT count(*) AS c, sum(val) AS s FROM T WHERE id >= ? AND id < ?", x, x + 100).to_list()[0]["c"])
            else: tot += int(db.query("opencypher", "MATCH (a:V {id: %d})-[:E]->(b) RETURN count(b) AS c" % x).to_list()[0]["c"])
        out[i] = tot
    def mixed():
        out = [None] * NT; bar = threading.Barrier(NT + 1); th = [threading.Thread(target=worker, args=(plans[i], out, i, bar)) for i in range(NT)]
        for t in th: t.start()
        bar.wait(); t0 = pc()
        for t in th: t.join()
        return sum(out), (pc() - t0) * 1000
    for _ in range(WARMUPS): mixed()
    mt, outs = [], []
    for _ in range(PASSES): tot, ms = mixed(); outs.append(tot); mt.append(ms)
    g4 = all(o == w_mix for o in outs); med = statistics.median(mt)
    res("warm_mixed_ms", med, "ms"); res("warm_mixed_ops_s", NT * OPS / (med / 1000.0), "ops/s"); info("warm_mixed_ms passes_ms " + " ".join(f"{x:.1f}" for x in mt) + f" answer_ok={g4} threads={NT} ops_each={OPS}")
    ok = ok and g1 and g2 and g3 and g4
    res("warm_peak_rss_mib", vm("VmHWM"), "MiB"); res("warm_rss_end_mib", vm("VmRSS"), "MiB")
    shape = f"n={N} nv={NV} ne={NE} look={LOOK} starts={STARTS} passes={PASSES} warmups={WARMUPS} threads={NT} ops={OPS}"
elif WL == "ingest":
    N = env("DOCS_N", 1_000_000); NV = env("GRAPH_NV", 200_000); NE = env("GRAPH_NE", 500_000); DIM = 32
    rng = np.random.default_rng(7 + SEED); ids = np.arange(N, dtype=np.int64)
    data = {"id": ids, "grp": ids % 1000, "val": (ids * (37 + 2 * SEED) % 10007) / 7.0, "cat": ["c%d" % (k % 20) for k in range(N)],
            "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)], "vec": rng.standard_normal((N, DIM), dtype=np.float32)}; names = list(data)
    sql(db, "CREATE DOCUMENT TYPE D")
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")): sql(db, f"CREATE PROPERTY D.{p} {ty}")
    sql(db, "CREATE INDEX ON D (id) UNIQUE")
    reset_hwm(); ins = 0.0; t = pc()
    for lo in range(0, N, 100_000):
        hi = min(N, lo + 100_000); lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
        rows = [dict(zip(names, r)) for r in zip(*lists)]; t1 = pc(); db.insert_many("D", rows); ins += pc() - t1
    total = pc() - t; peak_docs = vm("VmHWM")
    cnt = db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"]; r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]
    ok = ok and cnt == N and r["cat"] == data["cat"][7] and r["txt"] == data["txt"][7] and np.array_equal(np.asarray(r["vec"], dtype=np.float32), data["vec"][7])
    del data
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): sql(db, s)
    rg = random.Random(100 + SEED); t0 = pc()
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
        for s in range(0, NE, 100_000):
            m = min(100_000, NE - s); gb.new_edges([rids[rg.randrange(NV)] for _ in range(m)], "E", [rids[rg.randrange(NV)] for _ in range(m)])
        del rids
    tg = pc() - t0
    nv = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]; ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
    ok = ok and (nv, ne) == (NV, NE)
    res("ingest_docs_insert_s", ins, "s"); res("ingest_docs_total_s", total, "s"); res("ingest_graph_s", tg, "s"); res("ingest_peak_rss_mib", max(peak_docs, vm("VmHWM")), "MiB")
    shape = f"docs={N} nv={NV} ne={NE}"
else:
    raise SystemExit("unknown workload " + WL)
info(f"{shape} seed={SEED} counts_ok={ok}")
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} lib_ok={lib_ok}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush()
if os.environ.get("OPT_TEARDOWN") == "1":   # PGO training only: an instrumented image writes default.iprof (in the working directory) when its isolate is torn down; os._exit alone would lose the profile
    try:
        from arcadedb._native import lib as nl
        # 2026-11-02 (README amendment, teardown fix): GlobalConfiguration's daemon Timer never ends and the teardown waits on it forever;
        # the instrumented image I exports arcadedb_n_cancel_global_timer (build/i_cancel_timer.py), the arms do not (this branch is training only)
        cancel = getattr(nl._lib, "arcadedb_n_cancel_global_timer", None)
        info(f"cancel_global_timer rc={cancel(nl._thread_handle()) if cancel is not None else 'absent'}")
        pexit = getattr(nl._lib, "arcadedb_n_exit", None)   # 2026-11-02 09:xx: the teardown alone wrote no profile; System.exit runs the shutdown hooks
        if pexit is not None:
            info("pgo_exit via System.exit (the profile is written at exit)"); sys.stdout.flush()
            pexit(nl._thread_handle(), 0 if ok else 1)
        info(f"teardown rc={nl._lib.graal_detach_all_threads_and_tear_down_isolate(nl._thread_handle())}")
    except Exception as e: info(f"teardown failed {e!r}")
    sys.stdout.flush()
os._exit(0 if ok else 1)
