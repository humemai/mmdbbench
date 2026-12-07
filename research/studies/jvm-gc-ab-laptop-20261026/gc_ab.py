#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-gc-ab-laptop study is finished. gc_ab.py WL ARM: ONE fresh process on the JVM wheel (dist arcadedb-jvm, import arcadedb; JPype starts the bundled JRE with the bindings' default heap and the arm's collector flags from ARCADEDB_JVM_ARGS).
  WL docs : insert_many of 1,000,000 mixed documents (the commit-size study's `docs` workload, default commit size): RESULT docs_load_s, docs_insert_s, docs_peak_rss_mib.
  WL graph: GraphBatch of 200,000 vertices + 500,000 random edges, one client thread, default call pattern (the commit-size study's `graph` workload): RESULT graph_phase_s, graph_vertices_s, graph_edges_s, graph_peak_rss_mib.
  WL read : opens a COPY of the template database (env READ_DB; 1M documents D, 100k x 128-d vectors P with an LSM_VECTOR index, 200k/500k graph V/E; built by `gc_ab.py build`) and runs four read ops, each preceded by an untimed warm-up pass on the same keys:
            pt = point lookups `SELECT FROM D WHERE id = ?` (READ_NPT, 20,000); hop = 2-hop Cypher `MATCH (a:V {id: n})-[:E]->()-[:E]->(c) RETURN c.id` (READ_NHOP, 3,000); grp = `SELECT grp, count(*), avg(val) FROM D GROUP BY grp` (READ_NGRP, 20 full scans);
            vec = `vectorNeighbors('P[vec]', q, 10)` (READ_NVEC, 3,000). Per op: RESULT read_<op>_p50_us, read_<op>_p99_us (value at ceil(0.99 n) of the sorted per-call times; for n < 100 that is the maximum), read_<op>_total_s; read_open_s; read_peak_rss_mib.
  every WL: RESULT jvm_heap_max_mib (MaxHeapSize), proc_cpu_s (user+sys CPU of the whole process: concurrent GC threads burn CPU outside the pauses), INFO gc=... (collector, mode, GC MXBean names, input flags, collection counts and times), and
            `CHECK ok <WL>` ONLY when the counts/results are right AND the JVM runs exactly the arm's collector: UseG1GC / UseParallelGC / UseShenandoahGC (ShenandoahGCMode=generational) / UseZGC (ZGC Minor+Major beans = generational) read from HotSpotDiagnosticMXBean,
            the matching GC MXBean names, the arm's -XX:+Use*GC input flag (none for A and Z), and UseCompactObjectHeaders on. A rejected or silently replaced collector can never produce a score.
  gc_ab.py build OUTDIR: builds the template database (untimed, once; build_template.sh)."""
import json, math, os, random, shutil, sys, time
import numpy as np
import arcadedb as a
import jpype
WL = sys.argv[1]
ARM = sys.argv[2] if WL != "build" else "A"
WANT = {"A": "g1", "B": "parallel", "C": "shenandoah", "D": "z", "Z": "g1"}[ARM]
pc = time.perf_counter
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def cmd(db, sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
def jvm_facts():
    f = {"error": ""}
    try:
        MX = jpype.JClass("java.lang.management.ManagementFactory")
        hs = MX.getPlatformMXBean(jpype.JClass("com.sun.management.HotSpotDiagnosticMXBean").class_)
        opt = lambda n: str(hs.getVMOption(n).getValue())
        f["on"] = [k for k, n in (("g1", "UseG1GC"), ("parallel", "UseParallelGC"), ("shenandoah", "UseShenandoahGC"), ("z", "UseZGC"), ("serial", "UseSerialGC")) if opt(n) == "true"]
        f["mode"] = opt("ShenandoahGCMode"); f["coh"] = opt("UseCompactObjectHeaders") == "true"; f["heap_mib"] = int(opt("MaxHeapSize")) / 1048576.0
        f["beans"] = [str(g.getName()) for g in MX.getGarbageCollectorMXBeans()]; f["args"] = [str(x) for x in MX.getRuntimeMXBean().getInputArguments()]
    except Exception as e: f["error"] = type(e).__name__ + ": " + str(e)
    return f
def gc_ok(f):  # (ok, text): the process runs exactly the arm's collector
    if f["error"]: return False, "facts-error " + f["error"]
    b, args = f["beans"], f["args"]; sel = [x for x in args if x.startswith(("-XX:+Use", "-XX:-Use")) and x.endswith("GC")]
    ok = f["on"] == [WANT] and f["coh"]
    ok = ok and sel == {"g1": [], "parallel": ["-XX:+UseParallelGC"], "shenandoah": ["-XX:+UseShenandoahGC"], "z": ["-XX:+UseZGC"]}[WANT]
    if WANT == "g1": ok = ok and any(n.startswith("G1") for n in b)
    if WANT == "parallel": ok = ok and "PS Scavenge" in b and "PS MarkSweep" in b
    if WANT == "shenandoah": ok = ok and f["mode"] == "generational" and "-XX:ShenandoahGCMode=generational" in args and any(n.startswith("Shenandoah") for n in b)
    if WANT == "z": ok = ok and any(n.startswith("ZGC Minor") for n in b) and any(n.startswith("ZGC Major") for n in b)
    return bool(ok), f"arm={ARM} want={WANT} active={'+'.join(f['on'])} shenandoah_mode={f['mode'] if WANT == 'shenandoah' else '-'} compact_headers={f['coh']} select_flags={' '.join(sel) or 'none'} beans={'|'.join(b)} heap_max_mib={f['heap_mib']:.0f}"
def bean_counts():
    MX = jpype.JClass("java.lang.management.ManagementFactory")
    return {str(g.getName()): [int(g.getCollectionCount()), int(g.getCollectionTime())] for g in MX.getGarbageCollectorMXBeans()}
def finish(ok, wl, info, db, rm):
    res("proc_cpu_s", sum(os.times()[:2]), "s")
    print(f"\nINFO {info} counts={json.dumps(bean_counts())}", flush=True)
    print(f"\nCHECK ok {wl}" if ok else f"\nCHECK FAILED {wl} {info}", flush=True)
    try: db.close()
    except Exception: pass
    if rm: shutil.rmtree(rm, ignore_errors=True)
    sys.stdout.flush(); os._exit(0 if ok else 1)
def docs_load(db, N):
    DIM, SLICE = 32, 100_000
    rng = np.random.default_rng(7); ids = np.arange(N, dtype=np.int64)
    data = {"id": ids, "grp": ids % 1000, "val": (ids * 37 % 10007) / 7.0, "cat": ["c%d" % (k % 20) for k in range(N)],
            "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in range(N)], "vec": rng.standard_normal((N, DIM), dtype=np.float32)}
    names = list(data); cmd(db, "CREATE DOCUMENT TYPE D")
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("vec", "ARRAY_OF_FLOATS")): cmd(db, f"CREATE PROPERTY D.{p} {ty}")
    cmd(db, "CREATE INDEX ON D (id) UNIQUE")
    hw = reset_hwm(); pre = vm("VmRSS"); ins = 0.0; t = pc()
    for lo in range(0, N, SLICE):
        hi = min(N, lo + SLICE)
        lists = [data[k][lo:hi].tolist() if hasattr(data[k], "tolist") else data[k][lo:hi] for k in names]
        rows = [dict(zip(names, r)) for r in zip(*lists)]
        t1 = pc(); db.insert_many("D", rows); ins += pc() - t1
    load = pc() - t
    return load, ins, vm("VmHWM"), pre, hw, data
def graph_load(db, NV, NE):
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E"): cmd(db, s)
    rng = random.Random(100); hw = reset_hwm(); pre = vm("VmRSS"); t0 = pc()
    with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
        rows = [{"id": k} for k in range(NV)]; rids = gb.create_vertices("V", rows); del rows
        t1 = pc()
        for s in range(0, NE, 100_000):
            m = min(100_000, NE - s)
            gb.new_edges([rids[rng.randrange(NV)] for _ in range(m)], "E", [rids[rng.randrange(NV)] for _ in range(m)])
        del rids
    t2 = pc()
    return t2 - t0, t1 - t0, t2 - t1, vm("VmHWM"), pre, hw
def count(db, q): return int(db.query("sql", q).to_list()[0]["c"])
if WL == "build":
    out = sys.argv[2]; ND, NVEC, NV, NE = (int(os.environ.get(k, d)) for k, d in (("TPL_ND", 1_000_000), ("TPL_NVEC", 100_000), ("TPL_NV", 200_000), ("TPL_NE", 500_000))); DIM = 128
    os.makedirs(out, exist_ok=True); db = a.create_database(os.path.join(out, "db")); t = pc()
    docs_load(db, ND)[-1]; print(f"\nINFO build docs done {pc() - t:.1f}s", flush=True)
    cmd(db, "CREATE DOCUMENT TYPE P"); cmd(db, "CREATE PROPERTY P.id INTEGER"); cmd(db, "CREATE PROPERTY P.vec ARRAY_OF_FLOATS")
    VEC = np.random.default_rng(42).random((NVEC, DIM), dtype=np.float32)
    for lo in range(0, NVEC, 10_000): db.insert_many("P", [{"id": i, "vec": VEC[i].tolist()} for i in range(lo, min(NVEC, lo + 10_000))])
    cmd(db, f'CREATE INDEX ON P (vec) LSM_VECTOR METADATA {{"dimensions": {DIM}, "similarity": "EUCLIDEAN"}}'); print(f"\nINFO build vectors+index done {pc() - t:.1f}s", flush=True)
    graph_load(db, NV, NE); print(f"\nINFO build graph done {pc() - t:.1f}s", flush=True)
    c = (count(db, "SELECT count(*) AS c FROM D"), count(db, "SELECT count(*) AS c FROM P"), count(db, "SELECT count(*) AS c FROM V"), count(db, "SELECT count(*) AS c FROM E"))
    ok = c == (ND, NVEC, NV, NE); db.close()
    json.dump({"nd": ND, "nvec": NVEC, "nv": NV, "ne": NE, "dim": DIM, "vec_seed": 42, "version": a.__version__, "backend": a.__backend__, "counts": c}, open(os.path.join(out, "manifest.json"), "w") if ok else open(os.devnull, "w"))
    print(f"\nINFO build counts {c} ok={ok}", flush=True); print("\nCHECK ok build" if ok else "\nCHECK FAILED build", flush=True); sys.stdout.flush(); os._exit(0 if ok else 1)
if WL in ("docs", "graph"):
    root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True); path = os.path.join(root, f"gc_{WL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
    db = a.create_database(path); f = jvm_facts(); gok, gtxt = gc_ok(f)
    if WL == "docs":
        N = int(os.environ.get("DOCS_N", 1_000_000)); load, ins, peak, pre, hw, data = docs_load(db, N)
        cnt = count(db, "SELECT count(*) AS c FROM D"); r = db.query("sql", "SELECT FROM D WHERE id = 7").to_list()[0]
        ok = gok and cnt == N and r["cat"] == data["cat"][7] and r["txt"] == data["txt"][7] and np.array_equal(np.asarray(r["vec"], dtype=np.float32), data["vec"][7])
        res("docs_load_s", load, "s"); res("docs_insert_s", ins, "s"); res("docs_peak_rss_mib", peak, "MiB"); res("docs_rss_pre_mib", pre, "MiB"); info = f"docs n={N} count={cnt} hwm_reset={hw} backend={a.__backend__} version={a.__version__} {gtxt}"
    else:
        NV = int(os.environ.get("GRAPH_NV", 200_000)); NE = int(os.environ.get("GRAPH_NE", 500_000)); ph, vs, es, peak, pre, hw = graph_load(db, NV, NE)
        nv, ne = count(db, "SELECT count(*) AS c FROM V"), count(db, "SELECT count(*) AS c FROM E"); ok = gok and (nv, ne) == (NV, NE)
        res("graph_phase_s", ph, "s"); res("graph_vertices_s", vs, "s"); res("graph_edges_s", es, "s"); res("graph_peak_rss_mib", peak, "MiB"); res("graph_rss_pre_mib", pre, "MiB"); info = f"graph nv={nv} ne={ne} hwm_reset={hw} backend={a.__backend__} version={a.__version__} {gtxt}"
    res("jvm_heap_max_mib", f.get("heap_mib", 0), "MiB"); finish(ok, WL, info, db, path)
# ---- read ----
man = json.load(open(os.environ["TPL_MANIFEST"])); ND, NV, NVEC, DIM = man["nd"], man["nv"], man["nvec"], man["dim"]; K = 10
NPT, NHOP, NGRP, NQ = (int(os.environ[k]) for k in ("READ_NPT", "READ_NHOP", "READ_NGRP", "READ_NVEC")); path = os.environ["READ_DB"]
t = pc(); db = a.open_database(path); open_s = pc() - t; f = jvm_facts(); gok, gtxt = gc_ok(f)
lr = random.Random(11); keys = [lr.randrange(ND) for _ in range(NPT)]; starts = [lr.randrange(NV) for _ in range(NHOP)]; Q = np.random.default_rng(99).random((NQ, DIM), dtype=np.float32)
def op_pt(i): return int(db.query("sql", "SELECT FROM D WHERE id = ?", keys[i]).to_list()[0]["grp"])
def op_hop(i): return len(db.query("opencypher", "MATCH (a:V {id: %d})-[:E]->()-[:E]->(c) RETURN c.id AS cid" % starts[i]).to_list())
def op_grp(i):
    rows = db.query("sql", "SELECT grp, count(*) AS c, avg(val) AS m FROM D GROUP BY grp").to_list(); return len(rows) * 1_000_000_007 + sum(int(r["c"]) for r in rows)
def op_vec(i): return len(db.query("sql", f"SELECT vectorNeighbors('P[vec]', ?, {K}) AS r", Q[i]).to_list())
chk = {}; hw = reset_hwm(); t_all = pc()
for name, fn, n, warm in (("pt", op_pt, NPT, max(1, NPT // 4)), ("hop", op_hop, NHOP, max(1, NHOP // 4)), ("grp", op_grp, NGRP, 2), ("vec", op_vec, NQ, max(1, NQ // 4))):
    for i in range(warm): fn(i % n)
    lat = []; s = 0; t0 = pc()
    for i in range(n):
        t1 = pc(); v = fn(i); lat.append(pc() - t1); s += v
    tot = pc() - t0; lat.sort(); chk[name] = s
    res(f"read_{name}_p50_us", lat[n // 2] * 1e6, "us"); res(f"read_{name}_p99_us", lat[min(n - 1, math.ceil(0.99 * n) - 1)] * 1e6, "us"); res(f"read_{name}_total_s", tot, "s")
peak = vm("VmHWM"); res("read_open_s", open_s, "s"); res("read_peak_rss_mib", peak, "MiB"); res("jvm_heap_max_mib", f.get("heap_mib", 0), "MiB")
# untimed checks, after the clock and after the peak was read
ok = gok and chk["pt"] == sum(k % 1000 for k in keys) and chk["grp"] == (1000 * 1_000_000_007 + ND) * NGRP and chk["hop"] > 0 and chk["vec"] == NQ
VEC = np.random.default_rng(man["vec_seed"]).random((NVEC, DIM), dtype=np.float32); good = 0; mode = None
for qi in range(min(50, NQ)):
    r = db.query("sql", f"SELECT vectorNeighbors('P[vec]', ?, {K}) AS r", Q[qi]).to_list()[0]["r"][0]
    got = float(r["distance"] if isinstance(r, dict) else r.get("distance")); d2 = float(((VEC - Q[qi]) ** 2).sum(axis=1).min()); d1 = math.sqrt(d2)
    if mode is None: mode = "squared" if abs(got - d2) < abs(got - d1) else "plain"
    want = d2 if mode == "squared" else d1; good += (want * (1 - 1e-4) <= got <= want * 1.2)
ok = ok and good >= 0.9 * min(50, NQ)
info = f"read chk=pt:{chk['pt']},hop:{chk['hop']},grp:{chk['grp']},vec:{chk['vec']} top1_within_20pct={good}/{min(50, NQ)} mode={mode} hwm_reset={hw} backend={a.__backend__} version={a.__version__} {gtxt}"
print(f"\nINFO chk {chk['pt']} {chk['hop']} {chk['grp']} {chk['vec']}", flush=True)
finish(ok, "read", info, db, path)
