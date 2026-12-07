#!/usr/bin/env python3
"""REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. COPY of ../which-package-ab-laptop-20261026/wb.py owned by THIS study: same units, sizes, seeds and CHECK rules at the defaults; changes: every arm is the NATIVE wheel (A C O P G Q Z, I = PGO-instrumented image) differing only in libarcadedb.so, so the JVM arm is gone and the run refuses to score a process whose mapped libarcadedb.so is not ARCADEDB_NATIVE_LIB (INFO lib ... lib_ok, lib_sha256, read AFTER the last timed phase, so RSS figures do not see it); env WB_SEED (default 0 = the timed phase keys of long_m; PGO training uses another seed); env OPT_TEARDOWN=1 (tear the isolate down before exit: the instrumented image writes default.iprof then). Original text: wb.py UNIT ARM: ONE fresh process, one workload unit, on the wheel tree on PYTHONPATH (ARM A|Z = native `arcadedb`, B = `arcadedb-jvm`; both import as `arcadedb`,
the script is the same for both and refuses to score a process whose `arcadedb.__backend__` is not the arm's). Prints `RESULT <figure> <value> <unit>` lines, `INFO ...`, and `CHECK ok <UNIT>` only when every count / stored record
/ computed answer is right AND the backend is the arm's. A run without the CHECK is left out of the score.
UNITS (tier s/m/l = 10,000 / 100,000 / 1,000,000 documents; env SCALE divides every size, dry runs only):
  cold          process age and import-to-first-row: import arcadedb, create_database, SELECT 1; idle RSS 1 s after.
  oltp_<t>      N documents D(k UNIQUE, v, s) preloaded with insert_many (reported); then 20k lookup_by_key, 20k `SELECT FROM D WHERE k = ?`, 5k run_in_transaction single UPDATEs, 5k run_in_transaction vertex+edge creates (SQL CREATE VERTEX / CREATE EDGE).
  sqlg_<t>      N documents (id, grp, cat, val) + a graph of N/5 vertices and 2.5 x N/5 edges (large: 1M docs, 200k V, 500k E) loaded once (insert_many, graph_batch; reported); then 2000 two-hop SQL MATCH, 400 openCypher variable-length
                [:E*1..3] queries, GROUP BY grp over the N documents; every query phase twice (p1 = first pass, p2 = second pass).
  ingest_docs   insert_many of 1,000,000 mixed documents (id, grp, val, cat, txt, vec 32 x float32), UNIQUE index on id; ingest_graph: graph_batch 200k vertices + 500k edges.
  conc_<t>      the oltp preload, then 4 Python threads: 5000 lookup_by_key each, 5000 SELECT-by-key each, 500 run_in_transaction UPDATEs each (disjoint key stripes: no conflicts).
  long_m        100k documents preloaded; 6 phases of (100k lookup_by_key + 20k SELECT by key + 10k run_in_transaction UPDATEs): the JIT / "faster over time" claim of the docs page (long_p1_s .. long_p6_s).
Peak RSS = VmHWM reset (clear_refs) right after create_database and read right after the last timed phase (before the untimed answer checks), so it covers the whole workload incl. the load."""
import json, os, random, shutil, sys, threading, time
T = time.perf_counter
t_top = T()
UNIT, ARM = sys.argv[1], sys.argv[2]
WANT = "native"; assert ARM in ("A", "C", "O", "P", "G", "Q", "Z", "I"), ARM
WSEED = int(os.environ.get("WB_SEED", "0"))   # 0 = the timed workload; long_m phase keys use Random(p + 1000 * WSEED)
SCALE = max(1, int(os.environ.get("SCALE", "1")))
TIERS = {"s": 10_000, "m": 100_000, "l": 1_000_000}
KIND = UNIT.split("_")[0]
SLICE = 100_000
def cnt(n): return max(100, n // SCALE)
def tier(u): return max(1000, TIERS[u.rsplit("_", 1)[1]] // SCALE)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def proc_age_ms():  # age of this process (ms) from /proc/self/stat starttime and /proc/uptime (10 ms resolution)
    try:
        st = open("/proc/self/stat").read().rsplit(")", 1)[1].split()
        return (float(open("/proc/uptime").read().split()[0]) - int(st[19]) / os.sysconf("SC_CLK_TCK")) * 1000
    except Exception: return -1.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets VmHWM to the current RSS; if it fails the peak covers the whole process (still the same rule for every arm)
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False

import arcadedb as a
t_imp = T()
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"wb_{UNIT}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
t_db = T()
def cmd(sql, *args):
    r = db.command("sql", sql, *args)
    if r is not None:
        try: r.close()
        except Exception: pass
def facts():  # (max heap MiB, GC names, extra json) of the runtime the wheel started
    try:
        if a.__backend__ == "jvm":
            import jpype
            mx = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
            return mx, "+".join(str(g.getName()) for g in jpype.JClass("java.lang.management.ManagementFactory").getGarbageCollectorMXBeans()), ""
        from arcadedb._native import lib as L
        d = L.diag(); mx = 0.0
        for k, v in d.items():
            if "heap" in k.lower() and "max" in k.lower() and isinstance(v, (int, float)): mx = v / 1048576.0 if v > 1e6 else float(v)
        return mx, "native-isolate", json.dumps(d, sort_keys=True)
    except Exception as e: return 0.0, "?" + type(e).__name__, ""

ok = a.__backend__ == WANT
extra = []   # INFO fragments
peak = 0.0

def schema_docs():
    for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.k INTEGER", "CREATE PROPERTY D.v INTEGER", "CREATE PROPERTY D.s STRING", "CREATE INDEX ON D (k) UNIQUE"): cmd(s)
def load_kv(n):  # preload D(k, v = 7k, s) with insert_many in 100k-row slices; returns seconds
    t = T()
    for lo in range(0, n, SLICE): db.insert_many("D", [{"k": i, "v": i * 7, "s": "row-%d" % i} for i in range(lo, min(n, lo + SLICE))])
    return T() - t
def count(sql): return int(db.query("sql", sql).to_list()[0]["c"])

if UNIT == "cold":
    r = db.query("sql", "SELECT 1 AS x").to_list(); t3 = T()
    ok = ok and r[0]["x"] == 1
    age = proc_age_ms(); rss0 = vm("VmRSS"); hwm0 = vm("VmHWM")
    time.sleep(1.0)
    rss_idle = vm("VmRSS")
    res("cold_first_query_ms", (t3 - t_top) * 1000, "ms"); res("cold_import_ms", (t_imp - t_top) * 1000, "ms"); res("cold_create_ms", (t_db - t_imp) * 1000, "ms")
    res("cold_query_ms", (t3 - t_db) * 1000, "ms"); res("cold_process_ms", age, "ms"); res("cold_rss_mib", rss_idle, "MiB"); res("cold_rss_first_mib", rss0, "MiB"); res("peak_rss_mib", hwm0, "MiB")
    heap, gcs, dj = facts(); res("heap_max_mib", heap, "MiB")
    info = f"cold age_ms={age:.0f}"
else:
    heap, gcs, dj = facts()
    ok_hwm = reset_hwm(); res("rss_base_mib", vm("VmRSS"), "MiB")
    if KIND in ("oltp", "conc"):
        N = tier(UNIT); schema_docs(); load_s = load_kv(N); res("load_docs_s", load_s, "s")
        NT = 4
        if KIND == "oltp":
            cmd("CREATE VERTEX TYPE V"); cmd("CREATE PROPERTY V.id INTEGER"); cmd("CREATE INDEX ON V (id) UNIQUE"); cmd("CREATE EDGE TYPE E")
            NA = 1000
            with db.transaction():
                for i in range(NA): cmd("CREATE VERTEX V SET id = ?", i)
            rng = random.Random(1)
            lk = [rng.randrange(N) for _ in range(cnt(20_000))]; up = [rng.randrange(N) for _ in range(cnt(5_000))]; anchors = [rng.randrange(NA) for _ in range(cnt(5_000))]
            t = T(); tot = 0
            for k in lk: tot += db.lookup_by_key("D", ["k"], [k]).get("v")
            res("oltp_lookup_key_s", T() - t, "s"); ok = ok and tot == sum(7 * k for k in lk)
            t = T(); tot = 0
            for k in lk: tot += db.query("sql", "SELECT FROM D WHERE k = ?", k).to_list()[0]["v"]
            res("oltp_select_id_s", T() - t, "s"); ok = ok and tot == sum(7 * k for k in lk)
            t = T()
            for k in up: db.run_in_transaction(lambda k=k: cmd("UPDATE D SET v = -1 WHERE k = ?", k))
            res("oltp_update_s", T() - t, "s")
            def mk(nid, anc):
                cmd("CREATE VERTEX V SET id = ?", nid)
                cmd("CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", anc, nid)
            t = T()
            for j, anc in enumerate(anchors): db.run_in_transaction(lambda j=j, anc=anc: mk(NA + j, anc))
            res("oltp_create_s", T() - t, "s"); peak = vm("VmHWM")
            ok = ok and count("SELECT count(*) AS c FROM D") == N and count("SELECT count(*) AS c FROM D WHERE v = -1") == len(set(up))
            ok = ok and count("SELECT count(*) AS c FROM V") == NA + len(anchors) and count("SELECT count(*) AS c FROM E") == len(anchors)
            extra.append(f"n={N} lookups={len(lk)} updates={len(up)} creates={len(anchors)}")
        else:  # conc
            per = cnt(5000); nup = cnt(500); keys, ukeys, sums, errs = [], [], [0] * NT, []
            for tid in range(NT):
                rs = random.Random(100 + tid); keys.append([rs.randrange(N) for _ in range(per)]); ukeys.append([tid + NT * rs.randrange(N // NT) for _ in range(nup)])
            def par(fn):
                def wrap(tid):
                    try: fn(tid)
                    except BaseException as e: errs.append(repr(e)[:200])
                ths = [threading.Thread(target=wrap, args=(i,)) for i in range(NT)]
                t = T()
                for x in ths: x.start()
                for x in ths: x.join()
                return T() - t
            def rd(tid):
                s = 0
                for k in keys[tid]: s += db.lookup_by_key("D", ["k"], [k]).get("v")
                sums[tid] = s
            dt = par(rd); res("conc_read_s", dt, "s"); ok = ok and all(sums[i] == sum(7 * k for k in keys[i]) for i in range(NT))
            def sl(tid):
                s = 0
                for k in keys[tid]: s += db.query("sql", "SELECT FROM D WHERE k = ?", k).to_list()[0]["v"]
                sums[tid] = s
            dt = par(sl); res("conc_select_s", dt, "s"); ok = ok and all(sums[i] == sum(7 * k for k in keys[i]) for i in range(NT))
            def upd(tid):
                for k in ukeys[tid]: db.run_in_transaction(lambda k=k: cmd("UPDATE D SET v = -1 WHERE k = ?", k))
            dt = par(upd); res("conc_update_s", dt, "s"); peak = vm("VmHWM")
            ok = ok and not errs and count("SELECT count(*) AS c FROM D WHERE v = -1") == len({k for u in ukeys for k in u}) and count("SELECT count(*) AS c FROM D") == N
            extra.append(f"n={N} threads={NT} per_thread={per}/{per}/{nup} errors={errs[:2]}")
    elif KIND == "sqlg":
        N = tier(UNIT); NV = max(200, N // 5); NE = int(NV * 2.5)
        for s in ("CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id INTEGER", "CREATE PROPERTY T.grp INTEGER", "CREATE PROPERTY T.cat STRING", "CREATE PROPERTY T.val DOUBLE",
                  "CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): cmd(s)
        t = T()
        for lo in range(0, N, SLICE):
            db.insert_many("T", [{"id": i, "grp": i % 1000, "cat": "c%d" % (i % 20), "val": (i * 37 % 10007) / 7.0} for i in range(lo, min(N, lo + SLICE))])
        res("load_docs_s", T() - t, "s")
        rng = random.Random(100); src, dst = [], []
        t = T()
        with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
            rids = gb.create_vertices("V", [{"id": k} for k in range(NV)])
            for s in range(0, NE, 100_000):
                m = min(100_000, NE - s); si = [rng.randrange(NV) for _ in range(m)]; di = [rng.randrange(NV) for _ in range(m)]
                src.extend(si); dst.extend(di); gb.new_edges([rids[x] for x in si], "E", [rids[x] for x in di])
            del rids
        res("load_graph_s", T() - t, "s")
        r2 = random.Random(2); st2 = [r2.randrange(NV) for _ in range(cnt(2000))]; st3 = [r2.randrange(NV) for _ in range(cnt(400))]
        def two_hop():
            n = tot = 0
            for i in st2:
                rows = db.query("sql", "MATCH {type: V, as: a, where: (id = %d)}.out('E'){as: b}.out('E'){as: c} RETURN c.id AS cid" % i).to_list(); n += len(rows); tot += sum(int(x["cid"]) for x in rows)
            return (n, tot)
        def var_len():
            n = tot = 0
            for i in st3:
                rows = db.query("opencypher", "MATCH (a:V {id: %d})-[:E*1..3]->(c) RETURN c.id AS cid" % i).to_list(); n += len(rows); tot += sum(int(x["cid"]) for x in rows)
            return (n, tot)
        gq = "SELECT grp, count(*) AS n, sum(val) AS s FROM T GROUP BY grp ORDER BY grp"
        got = {}
        for p in (1, 2):
            t = T(); got["two", p] = two_hop(); res(f"sqlg_twohop_p{p}_s", T() - t, "s")
            t = T(); got["var", p] = var_len(); res(f"sqlg_varlen_p{p}_s", T() - t, "s")
            t = T(); got["grp", p] = [(int(x["grp"]), int(x["n"]), float(x["s"])) for x in db.query("sql", gq).to_list()]; res(f"sqlg_groupby_p{p}_s", T() - t, "s")
        peak = vm("VmHWM")
        # untimed answers, computed from the generators in Python
        out = [[] for _ in range(NV)]
        for e in range(NE): out[src[e]].append((e, dst[e]))
        wn = wt = un = ut = 0
        for s in st2:
            for e1, b in out[s]:
                for e2, c in out[b]:
                    wn += 1; wt += c
                    if e1 == e2: un += 1; ut += c
        want_two = {(wn, wt), (wn - un, wt - ut)}
        # one DFS per semantics, each prunes by its own rule so the counts are per-semantics exact
        def count_paths(st, mode):
            n = tot = 0
            def dfs(v, d, es, vs):
                nonlocal n, tot
                for e, w in out[v]:
                    if mode == 1 and e in es: continue
                    if mode == 2 and w in vs: continue
                    n += 1; tot += w
                    if d < 3: dfs(w, d + 1, es | {e}, vs | {w})
            for s in st: dfs(s, 1, frozenset(), frozenset([s]))
            return (n, tot)
        want_var = {0: count_paths(st3, 0), 1: count_paths(st3, 1), 2: count_paths(st3, 2)}
        cg = [0] * 1000; sg = [0.0] * 1000
        for i in range(N): cg[i % 1000] += 1; sg[i % 1000] += (i * 37 % 10007) / 7.0
        want_grp = [(g, cg[g]) for g in range(1000) if cg[g]]
        def grp_ok(rows): return len(rows) == len(want_grp) and all(r[0] == g and r[1] == c and abs(r[2] - sg[g]) <= 1e-6 * max(1.0, abs(sg[g])) for r, (g, c) in zip(rows, want_grp))
        sem = [m for m in (0, 1, 2) if got["var", 1] == want_var[m]]
        ok = ok and got["two", 1] in want_two and got["two", 2] == got["two", 1] and bool(sem) and got["var", 2] == got["var", 1] and grp_ok(got["grp", 1]) and grp_ok(got["grp", 2])
        ok = ok and count("SELECT count(*) AS c FROM T") == N and count("SELECT count(*) AS c FROM V") == NV and count("SELECT count(*) AS c FROM E") == NE
        extra.append(f"n={N} nv={NV} ne={NE} two_hop={got['two', 1]} var_len={got['var', 1]} var_len_semantics={sem} (0 walks, 1 distinct edges, 2 distinct vertices)")
    elif UNIT == "ingest_docs":
        import numpy as np
        N = max(1000, 1_000_000 // SCALE)
        for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.id INTEGER", "CREATE PROPERTY D.grp INTEGER", "CREATE PROPERTY D.val DOUBLE", "CREATE PROPERTY D.cat STRING", "CREATE PROPERTY D.txt STRING",
                  "CREATE PROPERTY D.vec ARRAY_OF_FLOATS", "CREATE INDEX ON D (id) UNIQUE"): cmd(s)
        nrng = np.random.default_rng(7); vec7 = None; ins = 0.0; t = T()
        for lo in range(0, N, SLICE):
            hi = min(N, lo + SLICE); v = nrng.standard_normal((hi - lo, 32), dtype=np.float32)
            if lo == 0: vec7 = v[7].copy()
            vl = v.tolist()
            rows = [{"id": i, "grp": i % 1000, "val": (i * 37 % 10007) / 7.0, "cat": "c%d" % (i % 20), "txt": "row-%d-%s" % (i, "x" * (i % 24)), "vec": vl[i - lo]} for i in range(lo, hi)]
            t1 = T(); db.insert_many("D", rows); ins += T() - t1
        load = T() - t; peak = vm("VmHWM")
        r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]
        ok = ok and count("SELECT count(*) AS c FROM D") == N and r["cat"] == "c7" and r["txt"] == "row-7-" + "x" * 7 and np.array_equal(np.asarray(r["vec"], dtype=np.float32), vec7)
        res("ingest_docs_insert_s", ins, "s"); res("ingest_docs_load_s", load, "s"); extra.append(f"n={N}")
    elif UNIT == "ingest_graph":
        NV = max(1000, 200_000 // SCALE); NE = max(2500, 500_000 // SCALE)
        for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): cmd(s)
        rng = random.Random(100); t0 = T()
        with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
            rids = gb.create_vertices("V", [{"id": k} for k in range(NV)]); t1 = T()
            for s in range(0, NE, 100_000):
                m = min(100_000, NE - s); gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
            del rids
        t2 = T(); peak = vm("VmHWM")
        ok = ok and count("SELECT count(*) AS c FROM V") == NV and count("SELECT count(*) AS c FROM E") == NE
        res("ingest_graph_phase_s", t2 - t0, "s"); res("ingest_graph_vertices_s", t1 - t0, "s"); res("ingest_graph_edges_s", t2 - t1, "s"); extra.append(f"nv={NV} ne={NE}")
    elif UNIT == "long_m":
        N = tier(UNIT); schema_docs(); res("load_docs_s", load_kv(N), "s")
        nl, ns, nu = cnt(100_000), cnt(20_000), cnt(10_000); ph = {}; hit = 0; hit2 = 0; allup = set()
        for p in range(1, 7):
            rs = random.Random(p + 1000 * WSEED); lk = [rs.randrange(N) for _ in range(nl)]; sk = [rs.randrange(N) for _ in range(ns)]; uk = [rs.randrange(N) for _ in range(nu)]; allup.update(uk)
            t = T()
            for k in lk: hit += db.lookup_by_key("D", ["k"], [k]).get("k") == k
            for k in sk: hit2 += db.query("sql", "SELECT k FROM D WHERE k = ?", k).to_list()[0]["k"] == k
            for k in uk: db.run_in_transaction(lambda k=k, p=p: cmd("UPDATE D SET v = ? WHERE k = ?", -p, k))
            ph[p] = T() - t; res(f"long_p{p}_s", ph[p], "s")
        res("long_total_s", sum(ph.values()), "s"); res("long_p6_over_p1", ph[6] / ph[1], "ratio"); peak = vm("VmHWM")
        ok = ok and hit == 6 * nl and hit2 == 6 * ns and count("SELECT count(*) AS c FROM D WHERE v < 0") == len(allup) and count("SELECT count(*) AS c FROM D") == N
        extra.append(f"n={N} per_phase={nl}/{ns}/{nu}")
    else: raise SystemExit("unknown unit " + UNIT)
    res("peak_rss_mib", peak, "MiB")
    info = f"{UNIT} " + " ".join(extra) + f" hwm_reset={ok_hwm}"
want_lib = os.environ.get("ARCADEDB_NATIVE_LIB")   # the library mapped into this process must be the arm's file (a silent fall-back to another image would void an arm); read after the timed phases
mapped = sorted({l.split()[-1] for l in open("/proc/self/maps") if "libarcadedb" in l})
lib_ok = bool(want_lib) and len(mapped) == 1 and os.path.realpath(mapped[0]) == os.path.realpath(want_lib)
import hashlib
lib_sha = hashlib.sha256(open(mapped[0], "rb").read()).hexdigest() if len(mapped) == 1 else "none"
print(f"\nINFO lib arm={ARM} lib_mapped={','.join(mapped)} lib_wanted={want_lib} lib_ok={lib_ok} lib_sha256={lib_sha}", flush=True)
ok = ok and lib_ok
print(f"\nINFO {UNIT} arm={ARM} backend={a.__backend__} want={WANT} version={a.__version__} heap_max_mib={heap:.0f} gc={gcs} scale={SCALE} {info}", flush=True)
if dj: print(f"\nINFO diag {dj}", flush=True)
print(f"\nCHECK ok {UNIT}" if ok else f"\nCHECK FAILED {UNIT} backend={a.__backend__} want={WANT}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush()
if os.environ.get("OPT_TEARDOWN") == "1":   # PGO training only (see the docstring)
    try:
        from arcadedb._native import lib as nl
        cancel = getattr(nl._lib, "arcadedb_n_cancel_global_timer", None)   # 2026-11-02 teardown fix (README amendment): image I only
        print(f"\nINFO cancel_global_timer rc={cancel(nl._thread_handle()) if cancel is not None else 'absent'}", flush=True)
        pexit = getattr(nl._lib, "arcadedb_n_exit", None)   # 2026-11-02 09:xx: System.exit runs the shutdown hooks that write the profile
        if pexit is not None:
            print("\nINFO pgo_exit via System.exit (the profile is written at exit)", flush=True)
            pexit(nl._thread_handle(), 0)
        print(f"\nINFO teardown rc={nl._lib.graal_detach_all_threads_and_tear_down_isolate(nl._thread_handle())}", flush=True)
    except Exception as e: print(f"\nINFO teardown failed {e!r}", flush=True)
    sys.stdout.flush()
os._exit(0 if ok else 1)
