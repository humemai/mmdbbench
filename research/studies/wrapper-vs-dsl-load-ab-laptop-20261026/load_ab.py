#!/usr/bin/env python3
"""REMOVE WHEN: the wrapper-vs-dsl-load-ab-laptop study is finished. load_ab.py WL ARM: ONE fresh process, one bulk load through one LOAD API, on the wheel the caller put on PYTHONPATH (jvm or native; WANT_BACKEND says which).
WL docs : N "mixed" documents T(id INTEGER UNIQUE key, grp INTEGER, val DOUBLE, cat STRING, txt STRING, ok BOOLEAN, tags LIST of 3 strings), seed-free closed form of the row number.
          A = db.insert_many("T", rows) with commit_every unset (the wheel's own default: 10,000 JVM, 1,000 native), rows in slices of 100,000.
          B = SQL `INSERT INTO T CONTENT :rows` with the 10,000-row chunk as ONE named parameter (a list of dicts), inside one transaction per chunk.
          C = the naive loop: one db.command("sql", "INSERT INTO T SET id = :id, ... ", row) per row, a transaction per 10,000 rows. LOOP_N (env, default 0 = no cap) caps its row count (see README: per-row-normalised column).
          D = openCypher `UNWIND $rows AS r CREATE (:T {id: r.id, ...})`, 10,000 rows per statement and transaction. T is a VERTEX type here (documents as vertices; its files carry the edge-list heads).
          E = SQL `INSERT INTO T CONTENT [{json}, ...]`, the 10,000-row chunk as a JSON TEXT literal in the statement (json.dumps), one transaction per chunk (no parameter conversion).
          Z = A again (the A/A control).
WL graph: NV vertices V(id INTEGER UNIQUE key) + NE edges E(src, dst chosen by key; numpy default_rng(100), integers in [0, NV), self loops and repeats allowed), edges reference EXISTING keys.
          A = db.graph_batch(expected_edge_count=NE, parallel_flush=True): create_vertices in one call, then new_edges with the RIDs create_vertices returned (the key is the position, so Python resolves it: zero lookups); the commit-size studies' default pattern.
          B = SQL: `CREATE VERTEX V CONTENT :rows` (10,000-row chunks) + one `CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)` per edge, a transaction per 10,000 statements. LOOP_NE (env, default 0 = no cap) caps its edge count.
          C = openCypher: `UNWIND $rows AS r CREATE (:V {id: r.id})` + `UNWIND $edges AS e MATCH (a:V {id: e.s}), (b:V {id: e.d}) CREATE (a)-[:E]->(b)`, 10,000 per statement and transaction.
          Z = A again.
All arms: schema and the UNIQUE index on `id` are created BEFORE the timed phase (untimed, equal). Figures: total_s (the whole timed load: row generation + the load API calls; GATING), gen_s (row generation inside it, equal for the arms of a unit), lookup_s (the LOOK_N random
single-key SELECTs after the load; reported), adj_s (graph: neighbour checks; reported), peak_rss_mib (VmHWM reset to the current RSS right before the timed phase, read right after it), db_bytes (file sizes of the closed database directory), rows_loaded / rows_total.
CHECK ok <WL> only when: the backend is WANT_BACKEND, count(*) is right (graph: V and E), LOOK_N random stored records (+ id 0, 7, last) equal the generator in every property (graph: the vertex is found once; for 200 of them the out('E') and in('E') neighbour id lists equal the numpy edge list),
EXPLAIN of `id = 7` uses the index, a duplicate id is refused.
Env: BENCH_WORK (required), DOC_N (default 1,000,000), GRAPH_NV / GRAPH_NE (200,000 / 500,000), LOOP_N / LOOP_NE (0 = no cap), LOOK_N (2000), WANT_BACKEND (jvm|native)."""
import json, os, shutil, sys, time
import numpy as np
import arcadedb as a
WL, ARM = sys.argv[1], sys.argv[2]
KIND = ({"A": "wrapper", "Z": "wrapper", "B": "sql", "C": "loop", "D": "cypher", "E": "sqljson"} if WL == "docs" else {"A": "wrapper", "Z": "wrapper", "B": "sql", "C": "cypher"})[ARM]
pc = time.perf_counter
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"ld_{WL}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
CH = 10_000; SLICE = 100_000
LOOK_N = int(os.environ.get("LOOK_N", 2000)); ADJ_N = 200
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def vm(key):
    for l in open("/proc/self/status"):
        if l.startswith(key + ":"): return int(l.split()[1]) / 1024.0
def reset_hwm():  # Linux >= 4.0: writing 5 to clear_refs resets the peak RSS (VmHWM) to the current RSS
    try:
        with open("/proc/self/clear_refs", "w") as f: f.write("5")
        return True
    except OSError: return False
def heap_mib():
    if a.__backend__ != "jvm": return 0.0
    try:
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    except Exception: return -1.0
def run(lang, text, *args):   # one command, its result closed (the same for every arm)
    r = db.command(lang, text, *args)
    if r is not None:
        try: r.close()
        except Exception: pass
def same(x, y):
    if isinstance(y, float): return abs(float(x) - y) <= 1e-9 * max(1.0, abs(y))
    if isinstance(y, list): return list(x) == y
    if isinstance(y, bool): return bool(x) == y
    return x == y
def rec_ok(r, exp): return r is not None and all(k in r and same(r[k], v) for k, v in exp.items())
def rows_of(lo, hi):
    ids = np.arange(lo, hi, dtype=np.int64); idl = ids.tolist()
    cols = {"id": idl, "grp": (ids % 1000).tolist(), "val": ((ids * 37 % 10007) / 7.0).tolist(), "cat": ["c%d" % (k % 20) for k in idl],
            "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in idl], "ok": [k % 3 == 0 for k in idl], "tags": [["t%d" % (k % 7), "u%d" % (k % 11), "v%d" % (k % 13)] for k in idl]}
    names = list(cols)
    return [dict(zip(names, r)) for r in zip(*(cols[n] for n in names))]
SQL_SET = "INSERT INTO T SET id = :id, grp = :grp, val = :val, cat = :cat, txt = :txt, ok = :ok, tags = :tags"
CY_DOCS = "UNWIND $rows AS r CREATE (:T {id: r.id, grp: r.grp, val: r.val, cat: r.cat, txt: r.txt, ok: r.ok, tags: r.tags})"
EDGE_SQL = "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)"
CY_V = "UNWIND $rows AS r CREATE (:V {id: r.id})"
CY_E = "UNWIND $edges AS e MATCH (a:V {id: e.s}), (b:V {id: e.d}) CREATE (a)-[:E]->(b)"
db = a.create_database(path); gen = 0.0; adj_s = 0.0
if WL == "docs":
    N = int(os.environ.get("DOC_N", 1_000_000)); NL = N if ARM != "C" or not int(os.environ.get("LOOP_N", 0)) else min(N, int(os.environ["LOOP_N"])); TY = "T"; rows_total = N
    run("sql", "CREATE VERTEX TYPE T" if KIND == "cypher" else "CREATE DOCUMENT TYPE T")
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("ok", "BOOLEAN"), ("tags", "LIST")): run("sql", f"CREATE PROPERTY T.{p} {ty}")
    run("sql", "CREATE INDEX ON T (id) UNIQUE")
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); t0 = pc()
    for lo in range(0, NL, SLICE):
        t = pc(); rows = rows_of(lo, min(NL, lo + SLICE)); gen += pc() - t
        if KIND == "wrapper": db.insert_many("T", rows); continue
        for c in range(0, len(rows), CH):
            chunk = rows[c:c + CH]; db.begin()
            if KIND == "sql": run("sql", "INSERT INTO T CONTENT :rows", {"rows": chunk})
            elif KIND == "sqljson": run("sql", "INSERT INTO T CONTENT " + json.dumps(chunk))
            elif KIND == "cypher": run("opencypher", CY_DOCS, {"rows": chunk})
            else:
                for r in chunk: run("sql", SQL_SET, r)
            db.commit()
    total = pc() - t0; peak = vm("VmHWM"); rows_loaded = NL
    cnt = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]; cnt_ok = cnt == NL
    sample = sorted(set(np.random.default_rng(5).integers(0, NL, LOOK_N).tolist()) | {0, 7, NL - 1}); t = pc()
    got = {k: db.query("sql", "SELECT FROM T WHERE id = ?", k).to_list() for k in sample}; look_s = pc() - t
    recs_ok = all(len(got[k]) == 1 and rec_ok(got[k][0], rows_of(k, k + 1)[0]) for k in sample)
    dup_sql = "CREATE VERTEX T SET id = 7" if KIND == "cypher" else "INSERT INTO T SET id = 7"
else:
    NV = int(os.environ.get("GRAPH_NV", 200_000)); NE = int(os.environ.get("GRAPH_NE", 500_000)); NEL = NE if ARM != "B" or not int(os.environ.get("LOOP_NE", 0)) else min(NE, int(os.environ["LOOP_NE"]))
    N = NV; TY = "V"; rows_total = NE
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE EDGE TYPE E", "CREATE INDEX ON V (id) UNIQUE"): run("sql", s)
    g = np.random.default_rng(100); SRC = g.integers(0, NV, NE, dtype=np.int64)[:NEL]; DST = g.integers(0, NV, NE, dtype=np.int64)[:NEL]
    ok_hwm = reset_hwm(); rss_pre = vm("VmRSS"); t0 = pc()
    if KIND == "wrapper":
        with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
            rows = [{"id": k} for k in range(NV)]; rids = gb.create_vertices("V", rows); del rows
            for s in range(0, NEL, 100_000):
                e = min(NEL, s + 100_000); gb.new_edges([rids[i] for i in SRC[s:e].tolist()], "E", [rids[i] for i in DST[s:e].tolist()])
            del rids
    else:
        for lo in range(0, NV, CH):
            rows = [{"id": k} for k in range(lo, min(NV, lo + CH))]; db.begin()
            run("sql", "CREATE VERTEX V CONTENT :rows", {"rows": rows}) if KIND == "sql" else run("opencypher", CY_V, {"rows": rows}); db.commit()
        sk, dk = SRC.tolist(), DST.tolist()
        for s in range(0, NEL, CH):
            e = min(NEL, s + CH); db.begin()
            if KIND == "sql":
                for i in range(s, e): run("sql", EDGE_SQL, sk[i], dk[i])
            else: run("opencypher", CY_E, {"edges": [{"s": sk[i], "d": dk[i]} for i in range(s, e)]})
            db.commit()
    total = pc() - t0; peak = vm("VmHWM"); rows_loaded = NEL
    cnt = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]; ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]; cnt_ok = cnt == NV and ne == NEL
    sample = sorted(set(np.random.default_rng(5).integers(0, NV, LOOK_N).tolist()) | {0, 7, NV - 1}); t = pc()
    got = {k: db.query("sql", "SELECT FROM V WHERE id = ?", k).to_list() for k in sample}; look_s = pc() - t
    recs_ok = all(len(got[k]) == 1 and got[k][0].get("id") == k for k in sample)
    t = pc(); adj_ok = True
    for k in sample[:ADJ_N]:
        eo = sorted(DST[SRC == k].tolist()); ei = sorted(SRC[DST == k].tolist())
        go = sorted(r["id"] for r in db.query("sql", "SELECT expand(out('E')) FROM V WHERE id = ?", k).to_list())
        gi = sorted(r["id"] for r in db.query("sql", "SELECT expand(in('E')) FROM V WHERE id = ?", k).to_list())
        adj_ok = adj_ok and go == eo and gi == ei
    adj_s = pc() - t; recs_ok = recs_ok and adj_ok; dup_sql = "CREATE VERTEX V SET id = 7"
plan = str(db.query("sql", f"EXPLAIN SELECT FROM {TY} WHERE id = 7").to_list()[0].get("executionPlanAsString", "")); uses_index = "FETCH FROM INDEX" in plan
try: run("sql", dup_sql); dup_refused = False
except Exception: dup_refused = True
hp = heap_mib(); backend_ok = a.__backend__ == os.environ.get("WANT_BACKEND", a.__backend__)
db.close()
nbytes = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(path) for f in fs)
res("total_s", total, "s"); res("gen_s", gen, "s"); res("lookup_s", look_s, "s"); res("adj_s", adj_s, "s"); res("peak_rss_mib", peak, "MiB"); res("rss_pre_mib", rss_pre, "MiB"); res("db_bytes", nbytes, "B")
res("rows_loaded", rows_loaded, "rows"); res("rows_total", rows_total, "rows"); res("jvm_heap_max_mib", hp, "MiB")
ok = backend_ok and cnt_ok and recs_ok and uses_index and dup_refused and nbytes > 0 and hp != -1.0
info = (f"{WL} arm={ARM} kind={KIND} rows_loaded={rows_loaded} rows_total={rows_total} count={cnt} lookups={len(sample)} recs_ok={recs_ok} uses_index={uses_index} dup_refused={dup_refused} "
        f"hwm_reset={ok_hwm} backend={a.__backend__} version={a.__version__} heap_max_mib={hp}")
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WL}" if ok else f"\nCHECK FAILED {WL} {info} plan={plan!r} cnt_ok={cnt_ok}", flush=True)
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
