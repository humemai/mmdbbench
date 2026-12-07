#!/usr/bin/env python3
"""Copy of ../openj9-wheel-20261024/probe.py (= ../native-ab-laptop-20261022/probe.py workloads), changed ONLY in res()/vm_label() (INFO jvm_args line added): every RESULT row ends with vm=<java.vm.name + version read inside the process>, so a row proves which JVM/isolate produced it.
Original doc:
probe.py WORKLOAD: one fresh process per call; WORKLOAD = cold | oltp | sql | graph. Backend = env ARCADEDB_BACKEND (native) or unset (JPype); identical statements on both.
Prints `RESULT <name> <value> <unit>` (ms, MiB), `CHK <name> <value>` (raw answers, to diff across backends), `INFO ...`, and `CHECK ok <workload>` only when every answer matches
the value computed in numpy/Python from the generators (untimed, after the clock). Read figures run 5 passes in the same process: <name>_1st_ms is pass 1, <name>_warm_ms is pass 5.
cold = process-local time from just before `import arcadedb_embedded` to the first query result (import + JVM start / isolate create + create_database + SELECT 1)."""
import os, sys, time, json, random, shutil, tempfile
T = time.perf_counter
t_top = T()
WL = sys.argv[1]
BACKEND = os.environ.get("ARCADEDB_BACKEND", "jpype")
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/native-ab-laptop-work")); os.makedirs(WORK, exist_ok=True)
d = tempfile.mkdtemp(prefix=f"nab-{WL}-", dir=WORK); db = None


VMLABEL = "unset"
def vm_label():
    # read inside the running process: JPype -> java.vm.name/java.vm.version of the JVM that was started; native -> the isolate diag
    if BACKEND == "native":
        from arcadedb_embedded._native import lib as L
        dg = L.diag(); return "native-isolate:java=%s,vector_module=%s,max_heap=%s" % (dg.get("java"), dg.get("vector_module"), dg.get("max_heap"))
    import jpype
    S = jpype.JClass("java.lang.System")
    MX = jpype.JClass("java.lang.management.ManagementFactory")
    print("\nINFO jvm_args " + " ".join(str(x) for x in MX.getRuntimeMXBean().getInputArguments()) + " | gc " + ",".join(str(g.getName()) for g in MX.getGarbageCollectorMXBeans()) + " | home " + str(S.getProperty("java.home")), flush=True)
    return (str(S.getProperty("java.vm.name")) + "_" + str(S.getProperty("java.vm.version"))).replace(" ", "_")
def res(name, v, unit):
    global VMLABEL
    if VMLABEL == "unset": VMLABEL = vm_label()   # lazy: after the value was measured, never inside a timed span
    print(f"\nRESULT {name} {v:.9g} {unit} vm={VMLABEL}", flush=True)
def chk(name, v): print(f"\nCHK {name} {v}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def passes(name, fn, n=5):
    outs, ts = [], []
    for _ in range(n):
        t = T(); outs.append(fn()); ts.append((T() - t) * 1000)
    assert all(o == outs[0] for o in outs), (name, outs)
    res(name + "_1st_ms", ts[0], "ms"); res(name + "_warm_ms", ts[-1], "ms")
    print(f"\nINFO {name} passes_ms " + " ".join(f"{x:.1f}" for x in ts), flush=True)
    return outs[0], ts
def same(a, b):
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)): return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, float) or isinstance(b, float):
        try: return abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(a)), abs(float(b)))
        except (TypeError, ValueError): return a == b
    return a == b
def close(db):
    try:
        if db is not None: db.close()
    except Exception: pass


try:
    t0 = T()
    import arcadedb_embedded as adb
    t1 = T()
    db = adb.create_database(os.path.join(d, "db"))
    t2 = T()
    if WL == "cold":
        r = db.query("sql", "SELECT 1 AS x").to_list(); t3 = T()
        assert r[0]["x"] == 1, r
        info = f"backend={BACKEND} python={sys.version.split()[0]}"
        try:
            import jpype; info += f" jpype={jpype.__version__}"
        except ImportError:
            jpype = None; info += " jpype=none"
        if BACKEND == "native":
            from arcadedb_embedded._native import lib as L; info += " diag=" + json.dumps(L.diag())
        elif jpype is not None:
            info += " jvm_args=" + " ".join(str(x) for x in jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments())
        print("\nINFO " + info, flush=True)
        print("\nCHECK ok cold", flush=True)
        res("cold_first_query_ms", (t3 - t0) * 1000, "ms"); res("cold_import_ms", (t1 - t0) * 1000, "ms")
        res("cold_create_ms", (t2 - t1) * 1000, "ms"); res("cold_query_ms", (t3 - t2) * 1000, "ms"); res("cold_rss_mib", vm("VmRSS"), "MiB")
    elif WL == "oltp":
        N = 100_000
        for s in ("CREATE DOCUMENT TYPE D", "CREATE PROPERTY D.k INTEGER", "CREATE PROPERTY D.v INTEGER", "CREATE PROPERTY D.s STRING", "CREATE INDEX ON D (k) UNIQUE"):
            db.command("sql", s)
        def ins():
            for s in range(0, N, 1000):
                with db.transaction():
                    for i in range(s, s + 1000):
                        db.command("sql", "INSERT INTO D SET k = ?, v = ?, s = ?", i, i * 7, f"row-{i}").close()
        t = T(); ins(); res("insert_100k_ms", (T() - t) * 1000, "ms")
        rng = random.Random(1); keys = [rng.randrange(N) for _ in range(10_000)]
        def look():
            tot = 0
            for k in keys: tot += int(db.query("sql", "SELECT FROM D WHERE k = ?", k).to_list()[0]["v"])
            return tot
        got, _ = passes("lookup_10k", look); want = sum(7 * k for k in keys); chk("lookup_sum", got); assert got == want, (got, want)
        def upd():
            for s in range(0, 10_000, 1000):
                with db.transaction():
                    for k in keys[s:s + 1000]: db.command("sql", "UPDATE D SET v = ? WHERE k = ?", 1, k).close()
        t = T(); upd(); tu = (T() - t) * 1000
        c1 = int(db.query("sql", "SELECT count(*) AS c FROM D WHERE v = 1").to_list()[0]["c"]); c0 = int(db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"])
        chk("updated_count", c1); chk("total_count", c0); assert c1 == len(set(keys)) and c0 == N, (c1, c0)
        print("\nCHECK ok oltp", flush=True); res("update_10k_ms", tu, "ms")
    elif WL == "sql":
        import numpy as np
        N = 1_000_000
        for s in ("CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.id INTEGER", "CREATE PROPERTY T.grp INTEGER", "CREATE PROPERTY T.cat STRING", "CREATE PROPERTY T.val DOUBLE"):
            db.command("sql", s)
        def load():
            for s in range(0, N, 10_000):
                with db.transaction():
                    for i in range(s, s + 10_000):
                        db.command("sql", "INSERT INTO T SET id = ?, grp = ?, cat = ?, val = ?", i, i % 1000, "c%d" % (i % 20), (i * 37 % 10007) / 7.0).close()
        t = T(); load(); res("load_1M_ms", (T() - t) * 1000, "ms")
        qs = {"groupby_grp": "SELECT grp, count(*) AS n, sum(val) AS s, avg(val) AS m FROM T GROUP BY grp ORDER BY grp",
              "groupby_two_orderby_sum": "SELECT cat, grp, sum(val) AS s FROM T GROUP BY cat, grp ORDER BY s DESC LIMIT 10",
              "orderby_val_limit": "SELECT id, val FROM T ORDER BY val DESC, id LIMIT 100",
              "filter_count": "SELECT count(*) AS c FROM T WHERE val > 500 AND cat = 'c3'"}
        keys = {"groupby_grp": ("grp", "n", "s", "m"), "groupby_two_orderby_sum": ("cat", "grp", "s"), "orderby_val_limit": ("id", "val"), "filter_count": ("c",)}
        first, per = {}, {n: [] for n in qs}; sets = []
        for p in range(5):
            tp = 0.0
            for n, q in qs.items():
                t = T(); rows = db.query("sql", q).to_list(); dt = (T() - t) * 1000; tp += dt; per[n].append(dt)
                got = [tuple(r[k] for k in keys[n]) for r in rows]
                if p == 0: first[n] = got
                else: assert same(got, first[n]), (n, p, got[:3], first[n][:3])
            sets.append(tp)
        res("sql_read_set_1st_ms", sets[0], "ms"); res("sql_read_set_warm_ms", sets[-1], "ms"); print("\nINFO sql_read_set passes_ms " + " ".join(f"{x:.1f}" for x in sets), flush=True)
        for n in qs: res(f"q_{n}_1st_ms", per[n][0], "ms"); res(f"q_{n}_warm_ms", per[n][-1], "ms")
        # untimed checks against numpy
        i = np.arange(N, dtype=np.int64); grp = i % 1000; cat = i % 20; val = (i * 37 % 10007) / 7.0
        g = first["groupby_grp"]; sb = np.bincount(grp, weights=val, minlength=1000)
        assert [int(x[0]) for x in g] == list(range(1000)) and all(int(x[1]) == 1000 for x in g)
        assert np.allclose([float(x[2]) for x in g], sb, rtol=1e-9) and np.allclose([float(x[3]) for x in g], sb / 1000, rtol=1e-9)
        g2 = first["groupby_two_orderby_sum"]; top = np.sort(sb)[::-1][:10]
        assert np.allclose([float(x[2]) for x in g2], top, rtol=1e-9) and all(x[0] == "c%d" % (int(x[1]) % 20) for x in g2)
        o = np.lexsort((i, -val))[:100]; g3 = first["orderby_val_limit"]
        assert [int(x[0]) for x in g3] == o.tolist() and np.allclose([float(x[1]) for x in g3], val[o], rtol=1e-12)
        wc = int(np.count_nonzero((val > 500) & (cat == 3))); assert int(first["filter_count"][0][0]) == wc, (first["filter_count"], wc)
        chk("filter_count", wc); chk("groupby_grp_sum_total", f"{float(sum(float(x[2]) for x in g)):.6f}"); chk("orderby_ids_head", [int(x[0]) for x in g3][:5])
        print("\nCHECK ok sql", flush=True)
    elif WL == "graph":
        import numpy as np
        NV, NE = 100_000, 500_000
        for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"):
            db.command("sql", s)
        def vs():
            for s in range(0, NV, 10_000):
                with db.transaction():
                    for i in range(s, s + 10_000): db.command("sql", "CREATE VERTEX V SET id = ?", i).close()
        t = T(); vs(); res("vertices_100k_ms", (T() - t) * 1000, "ms")
        rng = random.Random(2); pairs = [(rng.randrange(NV), rng.randrange(NV)) for _ in range(NE)]; starts = [rng.randrange(NV) for _ in range(1000)]
        def es():
            for s in range(0, NE, 10_000):
                with db.transaction():
                    for x, y in pairs[s:s + 10_000]:
                        db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", x, y).close()
        t = T(); es(); res("edges_500k_ms", (T() - t) * 1000, "ms")
        def m_sql():
            n = tot = 0
            for i in starts:
                rows = db.query("sql", "MATCH {type: V, as: a, where: (id = %d)}.out('E'){as: b}.out('E'){as: c} RETURN c.id AS cid" % i).to_list(); n += len(rows); tot += sum(int(r["cid"]) for r in rows)
            return (n, tot)
        def m_cy():
            n = tot = 0
            for i in starts:
                rows = db.query("opencypher", "MATCH (a:V {id: %d})-[:E]->()-[:E]->(c) RETURN c.id AS cid" % i).to_list(); n += len(rows); tot += sum(int(r["cid"]) for r in rows)
            return (n, tot)
        got_sql, _ = passes("two_hop_sql_match_1000", m_sql); got_cy, _ = passes("two_hop_cypher_1000", m_cy)
        src = np.array([p[0] for p in pairs]); dst = np.array([p[1] for p in pairs]); od = np.bincount(src, minlength=NV); osum = np.bincount(src, weights=dst, minlength=NV)
        pc = np.bincount(src, weights=od[dst], minlength=NV); ps = np.bincount(src, weights=osum[dst], minlength=NV)
        sl = src[src == dst]; slc = np.bincount(sl, minlength=NV); sls = slc * np.arange(NV)
        S = np.array(starts); w_sql = (int(pc[S].sum()), int(ps[S].sum())); w_cy = (w_sql[0] - int(slc[S].sum()), w_sql[1] - int(sls[S].sum()))
        chk("two_hop_sql_match", got_sql); chk("two_hop_cypher", got_cy); chk("want_paths_ids_sql", w_sql); chk("want_paths_ids_cypher", w_cy)
        assert got_sql in (w_sql, w_cy) and got_cy in (w_sql, w_cy), (got_sql, got_cy, w_sql, w_cy)
        print("\nCHECK ok graph", flush=True)
    else:
        raise SystemExit("unknown workload " + WL)
    if WL != "cold": res(f"peak_rss_{WL}_mib", vm("VmHWM"), "MiB")
    else: res("peak_rss_cold_mib", vm("VmHWM"), "MiB")
finally:
    close(db); shutil.rmtree(d, ignore_errors=True); sys.stdout.flush()
os._exit(0)
