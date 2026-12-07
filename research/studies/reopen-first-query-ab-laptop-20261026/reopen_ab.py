#!/usr/bin/env python3
"""REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. reopen_ab.py UNIT ARM: ONE fresh process that OPENS AN EXISTING database (a copy of a template, DB_PATH; tpl.sh / tpl_build.py built it earlier) and runs its first queries on the wheel tree on PYTHONPATH
(ARM A|Z = native `arcadedb`, B = `arcadedb-jvm`; both import as `arcadedb`; the script refuses to score a process whose `arcadedb.__backend__` is not the arm's). Prints `RESULT <figure> <value> <unit>` lines, `INFO ...`, and `CHECK ok <UNIT>` only when every
count / answer is right AND the backend is the arm's. A run without the CHECK is left out of the score.
UNITS (sizes: shapes.py):
  d1   100k documents D(k UNIQUE): first query = `SELECT FROM D WHERE k = ?` (indexed point lookup), then 100 further ones (median).
  d2   1M documents, UNIQUE index on k and NOTUNIQUE index on g: the same, then the first query on the second index (`SELECT count(*) FROM D WHERE g = ?`) and 100 further ones.
  d3   100k vertices / 500k edges: first query = the 2-hop SQL MATCH (as the which-package SQL/graph unit), then 100 further ones.
  d4   100k x 768-d vectors with an LSM_VECTOR index (SQL defaults) + a 100k-row type D: handle = db.schema.get_vector_index, first query = the first `find_nearest` (k = 10; loads the persisted vector graph or builds it), then 100 further ones; then
       100 SQL `vectorNeighbors` (secondary), then the first point lookup on D and 100 further ones (secondary).
  d4w  as d4, but `warm_up()` of the loaded index is called (and timed) before the first find_nearest.
Timed figures (seconds): open_s = from just before `import arcadedb` to the return of open_database (import + runtime start + open); first_query_s; q_med_s = median of the 100 further queries; close_s; ready_s = from just before the import to the first answer (handle and
warm-up included); total_s = to the end of close. RSS (MiB): rss_open_mib (after open), rss_first_mib (after the first query), rss_end_mib (after the 100 further queries, before close), peak_rss_mib = VmHWM of the whole process read after close (it includes the interpreter
and the import: the cost of an application that opens the database). Files are hot in the OS page cache (the run script copies the template just before: no privilege to drop caches)."""
import json, os, statistics, sys, time
import shapes as S
T = time.perf_counter
UNIT, ARM = sys.argv[1], sys.argv[2]
WANT = {"A": "native", "B": "jvm", "Z": "native"}[ARM]
SHAPE = UNIT[:2]; WARM = UNIT == "d4w"
DBPATH = os.environ["DB_PATH"]
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def proc_age_ms():
    try:
        st = open("/proc/self/stat").read().rsplit(")", 1)[1].split()
        return (float(open("/proc/uptime").read().split()[0]) - int(st[19]) / os.sysconf("SC_CLK_TCK")) * 1000
    except Exception: return -1.0
# ---- prelude (untimed): the probes and the expected answers come from shapes.py, the d4 query vectors from the template's queries file
extra = []
if SHAPE in ("d1", "d2"): N = S.D1_N if SHAPE == "d1" else S.D2_N; ks = S.keys(N, 11)
elif SHAPE == "d3": NV = S.D3_NV; starts = S.keys(NV, 13)
else:
    N = S.D4_N; ks = S.keys(S.D4_DOCS, 11); Q = json.load(open(os.environ["QUERIES"])); pids, qv = Q["probes"], Q["vecs"]
ok = True
t0 = T()
import arcadedb as a
t_imp = T()
db = a.open_database(DBPATH)
t_open = T()
rss_open = vm("VmRSS")
ok = ok and a.__backend__ == WANT

def run_queries(fn, check, args):  # first query timed alone, then the rest; returns (first_s, median_of_rest_s, all answers right, RSS after the first, T() after the first)
    good = True; rest = []; first = rss1 = t_first_end = None
    for i, x in enumerate(args):
        t = T(); r = fn(x); d = T() - t
        if i == 0: first = d; t_first_end = T(); rss1 = vm("VmRSS")
        else: rest.append(d)
        good = good and bool(check(x, r))
    return first, statistics.median(rest), good, rss1, t_first_end
def cmd(sql, *args):
    r = db.command("sql", sql, *args)
    if r is not None:
        try: r.close()
        except Exception: pass
def count(sql): return int(db.query("sql", sql).to_list()[0]["c"])
def point(k): return db.query("sql", "SELECT FROM D WHERE k = ?", k).to_list()
def point_ok(k, r): return len(r) == 1 and r[0]["v"] == 7 * k
def explain_uses_index(sql): return "index" in str(db.query("sql", "EXPLAIN " + sql).to_list()).lower()

main_first = main_med = None
if SHAPE in ("d1", "d2"):
    main_first, main_med, g, rss_first, t_ready = run_queries(point, point_ok, ks); ok = ok and g
    if SHAPE == "d2":
        gq = lambda k: db.query("sql", "SELECT count(*) AS c FROM D WHERE g = ?", k % S.G_MOD).to_list()
        gok = lambda k, r: int(r[0]["c"]) == (N - k % S.G_MOD + S.G_MOD - 1) // S.G_MOD
        f2, m2, g2, _, _ = run_queries(gq, gok, ks); ok = ok and g2; res("first_g_s", f2, "s"); res("g_med_s", m2, "s")
    try:  # secondary: lookup_by_key on the indexed key
        lat = []
        for k in ks[1:]:
            t = T(); r = db.lookup_by_key("D", ["k"], [k]); v = r.get("v"); lat.append(T() - t); ok = ok and v == 7 * k
        res("lookup_by_key_med_s", statistics.median(lat), "s")
    except Exception as e: extra.append("lookup_by_key_error=" + type(e).__name__)
elif SHAPE == "d3":
    def hop(i): return db.query("sql", "MATCH {type: V, as: a, where: (id = %d)}.out('E'){as: b}.out('E'){as: c} RETURN c.id AS cid" % i).to_list()
    def hop_ok(i, rows): return {int(x["cid"]) for x in rows} == {S.tgt(S.tgt(i, j1, NV), j2, NV) for j1 in range(S.D3_DEG) for j2 in range(S.D3_DEG)}
    main_first, main_med, g, rss_first, t_ready = run_queries(hop, hop_ok, starts); ok = ok and g
else:  # d4, d4w
    K = S.D4_K; t = T(); idx = db.schema.get_vector_index("Chunk", "embedding"); handle_s = T() - t; ok = ok and idx is not None; res("handle_s", handle_s, "s")
    if WARM:
        t = T(); idx.warm_up(); res("warm_up_s", T() - t, "s"); res("rss_warm_mib", vm("VmRSS"), "MiB")
    top1 = [0]
    def vq(i): return idx.find_nearest(qv[i], k=K)
    def vq_ok(i, hits):
        if hits: top1[0] += int(int(hits[0][0].get("id")) == pids[i])
        return len(hits) == K
    main_first, main_med, g, rss_first, t_ready = run_queries(vq, vq_ok, range(len(qv))); ok = ok and g and top1[0] >= 0.95 * len(qv)
    extra.append(f"top1={top1[0]}/{len(qv)}")
    try:  # secondary: the documented SQL surface on the loaded index
        f32 = a.to_java_float_array
        sq = lambda i: db.query("sql", "SELECT vectorNeighbors('Chunk[embedding]', ?, %d) AS res" % K, f32(qv[i])).to_list()
        _, ms, gs, _, _ = run_queries(sq, lambda i, rows: len(rows[0]["res"]) == K, range(len(qv))); res("vec_sql_med_s", ms, "s"); extra.append(f"vec_sql_ok={int(gs)}")
    except Exception as e: extra.append("vec_sql_error=" + type(e).__name__)
    lf, lm, lg, _, _ = run_queries(point, point_ok, ks); ok = ok and lg; res("lookup_first_s", lf, "s"); res("lookup_med_s", lm, "s")
rss_end = vm("VmRSS")
# ---- untimed answer checks (counts, a stored record, EXPLAIN uses the index), then the timed close
if SHAPE in ("d1", "d2"): ok = ok and count("SELECT count(*) AS c FROM D") == N and explain_uses_index("SELECT FROM D WHERE k = 5") and (SHAPE == "d1" or explain_uses_index("SELECT FROM D WHERE g = 5"))
elif SHAPE == "d3": ok = ok and count("SELECT count(*) AS c FROM V") == NV and count("SELECT count(*) AS c FROM E") == S.D3_NE
else: ok = ok and count("SELECT count(*) AS c FROM Chunk") == N and count("SELECT count(*) AS c FROM D") == S.D4_DOCS and explain_uses_index("SELECT FROM D WHERE k = 5")
t = T(); db.close(); close_s = T() - t; t_end = T()
peak = vm("VmHWM"); rss_close = vm("VmRSS"); age = proc_age_ms()
def facts():  # (max heap MiB, GC names) of the runtime the wheel started; after the close, so the probe cannot disturb a timed or RSS figure
    try:
        if a.__backend__ == "jvm":
            import jpype
            mx = int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
            return mx, "+".join(str(g.getName()) for g in jpype.JClass("java.lang.management.ManagementFactory").getGarbageCollectorMXBeans())
        from arcadedb._native import lib as L
        mx = 0.0
        for k, v in L.diag().items():
            if "heap" in k.lower() and "max" in k.lower() and isinstance(v, (int, float)): mx = v / 1048576.0 if v > 1e6 else float(v)
        return mx, "native-isolate"
    except Exception as e: return 0.0, "?" + type(e).__name__
heap, gcs = facts()
res("open_s", t_open - t0, "s"); res("import_s", t_imp - t0, "s"); res("open_only_s", t_open - t_imp, "s"); res("first_query_s", main_first, "s"); res("q_med_s", main_med, "s"); res("ready_s", t_ready - t0, "s")
res("close_s", close_s, "s"); res("total_s", t_end - t0, "s"); res("process_age_ms", age, "ms")
res("rss_open_mib", rss_open, "MiB"); res("rss_first_mib", rss_first, "MiB"); res("rss_end_mib", rss_end, "MiB"); res("rss_close_mib", rss_close, "MiB"); res("peak_rss_mib", peak, "MiB")
print(f"\nINFO unit={UNIT} arm={ARM} backend={a.__backend__} heap_max_mib={heap:.1f} gc={gcs} {' '.join(extra)}", flush=True)
if ok: print(f"\nCHECK ok {UNIT}", flush=True)
