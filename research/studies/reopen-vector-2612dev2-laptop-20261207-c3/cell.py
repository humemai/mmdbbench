#!/usr/bin/env python3
"""cell.py UNIT ARM: ONE fresh process that OPENS AN EXISTING database (CELL_DB, a fresh copy of a template) with the wheel unzipped in
CELL_TREE and runs its first queries (study.py starts it, never by hand on a lane). The timed code is that of reopen_ab.py of the study of
2026-10-26.

UNIT  d1   100k documents D(k UNIQUE): first query = SELECT FROM D WHERE k = ? (indexed point lookup), then 100 further ones (median).
      d2   1M documents, unique index on k and non-unique on g: the same, then the first query on the second index and 100 further ones.
      d3   100k vertices, 500k edges: first query = the 2-hop SQL MATCH, then 100 further ones.
      d4   100k x 768-d vectors with an LSM_VECTOR index + a 100k-row type D: handle = db.schema.get_vector_index, first query = the first
           find_nearest (k = 10; it loads the persisted vector graph or builds it), then 100 further ones; then 100 SQL vectorNeighbors and
           the first point lookup on D with 100 further ones (both secondary).
      d4w  as d4, but warm_up() of the index is called and timed before the first find_nearest.
Timed (seconds): open_s = from just before "import arcadedb" to the return of open_database; first_query_s; q_med_s = median of the 100
further queries; close_s; ready_s = from just before the import to the first answer; total_s. RSS (MiB) after open, after the first query,
after the further ones; peak_rss_mib = VmHWM of the whole process read after close. The files are warm in the page cache.
Prints "CHECK ok UNIT" only when the backend is the arm's and every count and answer is right.
"""
import json
import os
import re
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.abspath(os.environ["CELL_TREE"])
sys.path.insert(0, HERE)
sys.path.insert(0, TREE)
import gen as S  # noqa: E402

T = time.perf_counter
UNIT, ARM = sys.argv[1], sys.argv[2]
WANT = os.environ["CELL_BACKEND"]
SHAPE, WARM = UNIT[:2], UNIT == "d4w"
DBPATH = os.environ["CELL_DB"]


def res(name, value, unit):
    print(f"\nRESULT {name} {value:.9g} {unit}", flush=True)


def vm(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0
    return 0.0


# prelude (untimed): the probes and the expected answers come from gen.py, the d4 query vectors from the template's queries file
extra = []
N = NV = 0
ks = starts = pids = qv = None
if SHAPE in ("d1", "d2"):
    N = S.D1_N if SHAPE == "d1" else S.D2_N
    ks = S.keys(N, 11)
elif SHAPE == "d3":
    NV = S.D3_NV
    starts = S.keys(NV, 13)
else:
    N = S.D4_N
    ks = S.keys(S.D4_DOCS, 11)
    with open(os.path.join(os.environ["CELL_TEMPLATES"], "d4.queries.json")) as f:
        Q = json.load(f)
    pids, qv = Q["probes"], Q["vecs"]
ok = True
t0 = T()
import arcadedb as a  # noqa: E402
t_imp = T()
db = a.open_database(DBPATH)
t_open = T()
rss_open = vm("VmRSS")
ok = ok and a.__backend__ == WANT


def run_queries(fn, check, args):
    """(first query s, median of the rest s, all answers right, RSS after the first, T() after the first)"""
    good, rest, first, rss1, t_first_end = True, [], None, 0.0, 0.0
    for i, x in enumerate(args):
        t = T()
        r = fn(x)
        d = T() - t
        if i == 0:
            first, t_first_end, rss1 = d, T(), vm("VmRSS")
        else:
            rest.append(d)
        good = good and bool(check(x, r))
    return first, statistics.median(rest), good, rss1, t_first_end


def count(sql):
    return int(db.query("sql", sql).to_list()[0]["c"])


def point(k):
    return db.query("sql", "SELECT FROM D WHERE k = ?", k).to_list()


def point_ok(k, r):
    return len(r) == 1 and r[0]["v"] == 7 * k


def explain_uses_index(sql):
    return "index" in str(db.query("sql", "EXPLAIN " + sql).to_list()).lower()


if SHAPE in ("d1", "d2"):
    main_first, main_med, g, rss_first, t_ready = run_queries(point, point_ok, ks)
    ok = ok and g
    if SHAPE == "d2":
        def group_query(k):
            return db.query("sql", "SELECT count(*) AS c FROM D WHERE g = ?", k % S.G_MOD).to_list()

        def group_ok(k, r):
            return int(r[0]["c"]) == (N - k % S.G_MOD + S.G_MOD - 1) // S.G_MOD

        f2, m2, g2, _, _ = run_queries(group_query, group_ok, ks)
        ok = ok and g2
        res("first_g_s", f2, "s")
        res("g_med_s", m2, "s")
    try:  # secondary: lookup_by_key on the indexed key
        lat = []
        for k in ks[1:]:
            t = T()
            r = db.lookup_by_key("D", ["k"], [k])
            v = r.get("v")
            lat.append(T() - t)
            ok = ok and v == 7 * k
        res("lookup_by_key_med_s", statistics.median(lat), "s")
    except Exception as e:
        extra.append("lookup_by_key_error=" + type(e).__name__)
elif SHAPE == "d3":
    def hop(i):
        return db.query("sql", "MATCH {type: V, as: a, where: (id = %d)}.out('E'){as: b}.out('E'){as: c} RETURN c.id AS cid" % i).to_list()

    def hop_ok(i, rows):
        return {int(x["cid"]) for x in rows} == {S.tgt(S.tgt(i, j1, NV), j2, NV) for j1 in range(S.D3_DEG) for j2 in range(S.D3_DEG)}

    main_first, main_med, g, rss_first, t_ready = run_queries(hop, hop_ok, starts)
    ok = ok and g
else:  # d4, d4w
    K = S.D4_K
    t = T()
    idx = db.schema.get_vector_index("Chunk", "embedding")
    handle_s = T() - t
    ok = ok and idx is not None
    res("handle_s", handle_s, "s")
    if WARM:
        t = T()
        idx.warm_up()
        res("warm_up_s", T() - t, "s")
        res("rss_warm_mib", vm("VmRSS"), "MiB")
    top1 = [0]
    top10 = [0]

    def vector_query(i):
        return idx.find_nearest(qv[i], k=K)

    def vector_ok(i, hits):
        if hits:
            top1[0] += int(int(hits[0][0].get("id")) == pids[i])
            top10[0] += int(any(int(h[0].get("id")) == pids[i] for h in hits[:K]))
        return len(hits) == K

    main_first, main_med, g, rss_first, t_ready = run_queries(vector_query, vector_ok, range(len(qv)))
    # amendment of study c3 (PREREG.md, 2026-12-07): the check is the stored vector among the top K = 10 hits in at least 95% of the answers; it was the first hit (top1)
    ok = ok and g and top10[0] >= 0.95 * len(qv)
    extra.append(f"top1={top1[0]}/{len(qv)} top10={top10[0]}/{len(qv)}")
    try:  # secondary: the documented SQL surface on the loaded index
        f32 = a.to_java_float_array

        def sql_query(i):
            return db.query("sql", "SELECT vectorNeighbors('Chunk[embedding]', ?, %d) AS res" % K, f32(qv[i])).to_list()

        _, ms, gs, _, _ = run_queries(sql_query, lambda i, rows: len(rows[0]["res"]) == K, range(len(qv)))
        res("vec_sql_med_s", ms, "s")
        extra.append(f"vec_sql_ok={int(gs)}")
    except Exception as e:
        extra.append("vec_sql_error=" + type(e).__name__)
    lf, lm, lg, _, _ = run_queries(point, point_ok, ks)
    ok = ok and lg
    res("lookup_first_s", lf, "s")
    res("lookup_med_s", lm, "s")
rss_end = vm("VmRSS")
# untimed answer checks (counts, EXPLAIN uses the index) and the identity, then the timed close
if SHAPE in ("d1", "d2"):
    ok = ok and count("SELECT count(*) AS c FROM D") == N and explain_uses_index("SELECT FROM D WHERE k = 5")
    ok = ok and (SHAPE == "d1" or explain_uses_index("SELECT FROM D WHERE g = 5"))
elif SHAPE == "d3":
    ok = ok and count("SELECT count(*) AS c FROM V") == NV and count("SELECT count(*) AS c FROM E") == S.D3_NE
else:
    ok = ok and count("SELECT count(*) AS c FROM Chunk") == N and count("SELECT count(*) AS c FROM D") == S.D4_DOCS
    ok = ok and explain_uses_index("SELECT FROM D WHERE k = 5")
engine = str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"])
t = T()
db.close()
close_s = T() - t
t_end = T()
peak = vm("VmHWM")
rss_close = vm("VmRSS")
try:
    from arcadedb._build_info import SOURCE_COMMIT
except ImportError:
    SOURCE_COMMIT = ""
identity = {"backend": a.__backend__, "version": a.__version__, "engine": engine, "source_commit": SOURCE_COMMIT,
            "from_tree": os.path.abspath(a.__file__).startswith(TREE + os.sep)}
print("\nINFO identity " + json.dumps(identity, sort_keys=True), flush=True)


def heap_mib():
    """The maximum heap of the run: asked of the JVM after the close, so the probe cannot disturb a figure; the native flag as passed."""
    if a.__backend__ == "jvm":
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    m = re.search(r"-Xmx(\d+)([mMgG])", os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""))
    return float(m.group(1)) * (1024 if m.group(2) in "gG" else 1) if m else 0.0


res("heap_max_mib", heap_mib(), "MiB")
res("open_s", t_open - t0, "s")
res("import_s", t_imp - t0, "s")
res("open_only_s", t_open - t_imp, "s")
res("first_query_s", main_first, "s")
res("q_med_s", main_med, "s")
res("ready_s", t_ready - t0, "s")
res("close_s", close_s, "s")
res("total_s", t_end - t0, "s")
res("rss_open_mib", rss_open, "MiB")
res("rss_first_mib", rss_first, "MiB")
res("rss_end_mib", rss_end, "MiB")
res("rss_close_mib", rss_close, "MiB")
res("peak_rss_mib", peak, "MiB")
print(f"\nINFO unit={UNIT} arm={ARM} {' '.join(extra)}", flush=True)
if ok:
    print(f"\nCHECK ok {UNIT}", flush=True)
sys.stdout.flush()
