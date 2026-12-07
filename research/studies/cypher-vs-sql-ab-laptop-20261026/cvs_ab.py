#!/usr/bin/env python3
"""REMOVE WHEN: the cypher-vs-sql-ab-laptop study is finished. cvs_ab.py WHEEL ARM: ONE fresh process on ONE wheel (WHEEL jvm|native; both import as `arcadedb`); ARM A|Z = the SQL forms, B = the openCypher forms of the same 11 shapes.
Setup (untimed, seeded, identical for every arm): graph V (CV_NV vertices, id INTEGER UNIQUE, grp, val) with out-degree 1..9 (mean 5) distinct non-loop targets, edges E; 1M "documents" D (CV_ND vertices of type D without edges, so that Cypher can read
the same records: id, cat 0..99, score DOUBLE unique in practice, txt); empty vertex types W and B (id UNIQUE, grp, val) for the write shapes. Close and reopen. Python keeps the adjacency lists and the D columns: every check compares the answer with an
independent Python reference (truth), and run_ab/score.py compare the answers of the arms with each other (rows and an integer checksum).
Shapes (warm-up W + timed N queries each, counts in PLAN scaled by CV_SCALE; every timed call includes the result materialisation, `.to_list()`; mean ms per query is the gating figure `<shape>_ms`, p50 is reported):
 reads : point (indexed key, parameter), hop1, hop2 (distinct ids), varlen ([*1..3] count of distinct nodes), shortest (3 or 4 hops apart, OUT over E), scan (filter + ORDER BY + LIMIT 10 on D), groupby (D by cat);
 writes: create1 (one vertex per transaction), upsert (half existing keys, half new: SQL UPDATE .. UPSERT WHERE vs Cypher MERGE), update (small), batch (CV_BATCH_ROWS rows per call from a parameter list: INSERT .. CONTENT :rows vs UNWIND $rows CREATE).
A result that differs from the truth is NOT an error: it prints `FINDING <shape> <lang> mismatch ...` and `RESULT chk_<shape>_truth 0`; a statement that raises prints `FINDING <shape> <lang> error ...` (the run still ends with CHECK ok when it is the Cypher arm; an SQL arm with an error has no CHECK ok).
`CHECK ok <wheel>` needs: the backend is the wheel's, V/E/D counts right, every shape that ran timed exactly N queries, and (SQL arms) no shape error."""
import os, random, shutil, sys, time
import numpy as np
import arcadedb as a
WH, ARM = sys.argv[1], sys.argv[2]
LANG = {"A": "sql", "Z": "sql", "B": "cypher"}[ARM]
CY = LANG == "cypher"
pc = time.perf_counter
NV = int(os.environ.get("CV_NV", 100_000)); ND = int(os.environ.get("CV_ND", 1_000_000)); SC = float(os.environ.get("CV_SCALE", 1)); SEED = int(os.environ.get("CV_SEED", 2026)); ROWS = int(os.environ.get("CV_BATCH_ROWS", 1000))
PLAN = {"point": (2000, 20000), "hop1": (500, 5000), "hop2": (300, 3000), "varlen": (50, 500), "shortest": (20, 200), "scan": (3, 20), "groupby": (2, 10),
        "create1": (500, 5000), "upsert": (300, 3000), "update": (500, 5000), "batch": (3, 20)}   # (warm-up, timed) at CV_SCALE=1; dry_report.py reads this line
def cnt(x): return max(2, int(round(x * SC)))
P = {k: (cnt(w), cnt(n)) for k, (w, n) in PLAN.items()}
NCHK = 20; UPBASE = 1_000_000
root = os.environ["BENCH_WORK"]; os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"cv_{WH}_{ARM}"); shutil.rmtree(path, ignore_errors=True)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit}", flush=True)
def find(shape, kind, msg): print(f"\nFINDING {shape} {LANG} {kind} " + str(msg).replace("\n", " ")[:400], flush=True)
def jvm_heap():
    if a.__backend__ != "jvm": return 0.0
    import jpype
    return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
def cmd(sql):
    r = db.command("sql", sql)
    try: r.close()
    except Exception: pass
def scalar(sql, col="c"): return db.query("sql", sql).to_list()[0][col]
# ---- setup (untimed) ----
T0 = pc(); rng = np.random.default_rng(SEED)
deg = rng.integers(1, 10, size=NV); cand = rng.integers(0, NV, size=(NV, 9)).tolist(); adj = []
for i in range(NV):
    seen = {i}; s = []
    for t in cand[i][:int(deg[i])]:
        if t not in seen: seen.add(t); s.append(t)
    adj.append(s)
del cand
NE = sum(len(x) for x in adj)
dcat = rng.integers(0, 100, size=ND); dscore = rng.random(ND)
db = a.create_database(path)
for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE PROPERTY V.grp INTEGER", "CREATE PROPERTY V.val DOUBLE", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E",
          "CREATE VERTEX TYPE D", "CREATE PROPERTY D.id INTEGER", "CREATE PROPERTY D.cat INTEGER", "CREATE PROPERTY D.score DOUBLE", "CREATE PROPERTY D.txt STRING"):
    cmd(s)
for ty in ("W", "B"):
    for s in (f"CREATE VERTEX TYPE {ty}", f"CREATE PROPERTY {ty}.id INTEGER", f"CREATE PROPERTY {ty}.grp INTEGER", f"CREATE PROPERTY {ty}.val DOUBLE", f"CREATE INDEX ON {ty} (id) UNIQUE"): cmd(s)
t_graph = pc() - T0; T1 = pc()
with db.graph_batch(expected_edge_count=NE, parallel_flush=True) as gb:
    rids = gb.create_vertices("V", [{"id": k, "grp": k % 100, "val": float(k % 1000)} for k in range(NV)])
    src = [rids[i] for i in range(NV) for _ in adj[i]]; dst = [rids[j] for i in range(NV) for j in adj[i]]
    for s in range(0, NE, 100_000): gb.new_edges(src[s:s + 100_000], "E", dst[s:s + 100_000])
    del rids, src, dst
    t_g2 = pc() - T1; T2 = pc()
    for s in range(0, ND, 100_000):
        e = min(ND, s + 100_000); cs = dcat[s:e].tolist(); ss = dscore[s:e].tolist()
        gb.create_vertices("D", [{"id": s + j, "cat": cs[j], "score": ss[j], "txt": "doc%d" % (s + j)} for j in range(e - s)])
t_docs = pc() - T2; T3 = pc()
db.close(); db = a.open_database(path)
setup_ok = scalar("SELECT count(*) AS c FROM V") == NV and scalar("SELECT count(*) AS c FROM E") == NE and scalar("SELECT count(*) AS c FROM D") == ND
t_reopen = pc() - T3; heap_mib = jvm_heap()
# ---- query inputs (seeded, identical for every arm) ----
r = random.Random(SEED + 1)
def reach(i, depth):  # nodes at the end of a walk of 1..depth edges (the root only if it lies on a cycle of that length)
    cur = set(adj[i]); allr = set(cur)
    for _ in range(depth - 1):
        nx = set()
        for u in cur: nx.update(adj[u])
        allr |= nx; cur = nx
    return allr
def layers(s, depth):
    seen = {s}; fr = [s]; L = []
    for _ in range(depth):
        nx = []
        for u in fr:
            for v in adj[u]:
                if v not in seen: seen.add(v); nx.append(v)
        L.append(nx); fr = nx
    return L
def tot(sh): return P[sh][0] + P[sh][1]
IN = {sh: [r.randrange(NV) for _ in range(tot(sh))] for sh in ("point", "hop1", "hop2")}
roots = []
while len(roots) < tot("varlen"):
    x = r.randrange(NV)
    if x not in reach(x, 3): roots.append(x)   # the SQL TRAVERSE counts the root itself, Cypher only if it lies on a cycle: roots on a cycle of length <= 3 are left out
IN["varlen"] = roots; pairs = []
while len(pairs) < tot("shortest"):
    s0 = r.randrange(NV); d = r.choice((3, 4)); L = layers(s0, d)
    if L[d - 1]: pairs.append((s0, r.choice(L[d - 1]), d))
IN["shortest"] = pairs; IN["scan"] = [r.randrange(100) for _ in range(tot("scan"))]; IN["groupby"] = [0] * tot("groupby")
NC = tot("create1"); IN["create1"] = list(range(NC))
ups = []; exp = {i: i * 0.5 for i in range(NC)}   # exp = the expected val of every row of W after each write shape
for k in range(tot("upsert")): ups.append((((k // 2) % NC) if k % 2 == 0 else UPBASE + k // 2, float(k) + 0.25))
IN["upsert"] = ups; IN["update"] = [(r.randrange(NC), float(k) + 0.125) for k in range(tot("update"))]
NB = tot("batch"); IN["batch"] = [[{"id": j * ROWS + q, "grp": (j * ROWS + q) % 100, "val": (j * ROWS + q) * 0.25} for q in range(ROWS)] for j in range(NB)]
# ---- the statements: shape -> (sql text, sql args builder, cypher text, cypher params builder) ----
Q = {
 "point": ("SELECT id, grp, val FROM V WHERE id = ?", lambda x: (x,), "MATCH (n:V {id: $id}) RETURN n.id AS id, n.grp AS grp, n.val AS val", lambda x: {"id": x}),
 "hop1": ("SELECT id FROM (SELECT expand(out('E')) FROM V WHERE id = ?)", lambda x: (x,), "MATCH (a:V {id: $id})-[:E]->(b) RETURN b.id AS id", lambda x: {"id": x}),
 "hop2": ("SELECT DISTINCT id FROM (SELECT expand(out('E').out('E')) FROM V WHERE id = ?)", lambda x: (x,), "MATCH (a:V {id: $id})-[:E]->()-[:E]->(c) RETURN DISTINCT c.id AS id", lambda x: {"id": x}),
 "varlen": ("SELECT count(*) AS n FROM (TRAVERSE out('E') FROM (SELECT FROM V WHERE id = ?) MAXDEPTH 3)", lambda x: (x,), "MATCH (a:V {id: $id})-[:E*1..3]->(b) RETURN count(DISTINCT b) AS n", lambda x: {"id": x}),
 "shortest": ("SELECT shortestPath((SELECT FROM V WHERE id = :a), (SELECT FROM V WHERE id = :b), 'OUT', 'E', { maxDepth: 6 }) AS path", lambda x: ({"a": x[0], "b": x[1]},),
              "MATCH p = shortestPath((a:V {id: $a})-[:E*..6]->(b:V {id: $b})) RETURN [n IN nodes(p) | n.id] AS ids", lambda x: {"a": x[0], "b": x[1]}),
 "scan": ("SELECT id, score FROM D WHERE cat = ? ORDER BY score DESC LIMIT 10", lambda x: (x,), "MATCH (d:D) WHERE d.cat = $cat RETURN d.id AS id, d.score AS score ORDER BY score DESC LIMIT 10", lambda x: {"cat": x}),
 "groupby": ("SELECT cat, count(*) AS n, sum(score) AS s FROM D GROUP BY cat", lambda x: (), "MATCH (d:D) RETURN d.cat AS cat, count(*) AS n, sum(d.score) AS s", lambda x: {}),
 "create1": ("INSERT INTO W SET id = ?, grp = ?, val = ?", lambda k: (k, k % 100, k * 0.5), "CREATE (n:W {id: $id, grp: $grp, val: $val})", lambda k: {"id": k, "grp": k % 100, "val": k * 0.5}),
 "upsert": ("UPDATE W SET id = :id, grp = :grp, val = :val UPSERT WHERE id = :id", lambda u: ({"id": u[0], "grp": u[0] % 100, "val": u[1]},),
            "MERGE (n:W {id: $id}) SET n.grp = $grp, n.val = $val", lambda u: {"id": u[0], "grp": u[0] % 100, "val": u[1]}),
 "update": ("UPDATE W SET val = ? WHERE id = ?", lambda u: (u[1], u[0]), "MATCH (n:W {id: $id}) SET n.val = $val", lambda u: {"id": u[0], "val": u[1]}),
 "batch": ("INSERT INTO B CONTENT :rows", lambda rows: ({"rows": rows},), "UNWIND $rows AS r CREATE (:B {id: r.id, grp: r.grp, val: r.val})", lambda rows: {"rows": rows}),
}
READS = ("point", "hop1", "hop2", "varlen", "shortest", "scan", "groupby"); WRITES = ("create1", "upsert", "update", "batch")
def rd(sh):  # the read call of this arm's language: statement run + every row fetched
    sq, sa, cq, ca = Q[sh]
    if CY: return lambda x: (db.query("opencypher", cq, ca(x)) if ca(x) else db.query("opencypher", cq)).to_list()   # groupby has no parameter: no empty map is passed
    return lambda x: db.query("sql", sq, *sa(x)).to_list()
def wr(sh):  # the write call of this arm's language, one transaction per call
    sq, sa, cq, ca = Q[sh]
    if CY: return lambda x: db.run_in_transaction(lambda: db.command("opencypher", cq, ca(x)))
    return lambda x: db.run_in_transaction(lambda: db.command("sql", sq, *sa(x)))
# ---- truth (Python reference) per read shape: (rows, integer checksum, equal to the reference) ----
dgrp = np.bincount(dcat, minlength=100); dsum = np.bincount(dcat, weights=dscore, minlength=100)
def canon(sh, x, rows):
    if sh == "point":
        ok = len(rows) == 1 and rows[0]["id"] == x and rows[0]["grp"] == x % 100 and abs(rows[0]["val"] - float(x % 1000)) < 1e-9
        return len(rows), sum(int(q["id"]) + int(q["grp"]) for q in rows), ok
    if sh == "hop1":
        ids = sorted(int(q["id"]) for q in rows); return len(ids), sum(ids), ids == sorted(adj[x])
    if sh == "hop2":
        ids = sorted(int(q["id"]) for q in rows); want = set()
        for k in adj[x]: want.update(adj[k])
        return len(ids), sum(ids), ids == sorted(want)
    if sh == "varlen":
        n = int(rows[0]["n"]) - (0 if CY else 1)   # TRAVERSE returns the root as well (a root on no short cycle is not in the Cypher count)
        return 1, n, len(rows) == 1 and n == len(reach(x, 3))
    if sh == "shortest":
        if CY: hops = len(rows[0]["ids"]) - 1 if rows else -1
        else: hops = len(list(rows[0]["path"])) - 1 if rows and rows[0].get("path") is not None else -1
        return 1, hops, hops == x[2]
    if sh == "scan":
        ids = [int(q["id"]) for q in rows]; idx = np.flatnonzero(dcat == x); want = idx[np.argsort(-dscore[idx], kind="stable")[:10]].tolist()
        return len(ids), sum(ids), ids == want
    if sh == "groupby":
        got = {int(q["cat"]): (int(q["n"]), float(q["s"])) for q in rows}
        ok = len(got) == 100 and all(got[c][0] == int(dgrp[c]) and abs(got[c][1] - dsum[c]) <= 1e-6 * max(1.0, abs(dsum[c])) for c in got if c < 100)
        return len(rows), sum(c * v[0] for c, v in got.items()), ok
errs, ran, nres = {}, [], {}
def measure(sh, fn):
    warm, n = P[sh]; inp = IN[sh]; lat = []; t_all = pc()
    for k, x in enumerate(inp):
        t = pc(); fn(x); d = pc() - t
        if k >= warm: lat.append(d)
    t_tot = pc() - t_all; arr = np.asarray(lat, dtype=np.float64); nres[sh] = len(lat)
    res(f"{sh}_ms", float(arr.mean()) * 1e3, "ms"); res(f"{sh}_p50_ms", float(np.percentile(arr, 50)) * 1e3, "ms"); res(f"{sh}_n", len(lat), "count"); res(f"{sh}_cnt", len(inp), "count"); res(f"{sh}_total_s", t_tot, "s")
def chk(sh, rows_, csum, ok): res(f"chk_{sh}_rows", rows_, "count"); res(f"chk_{sh}_sum", csum, "int"); res(f"chk_{sh}_truth", 1 if ok else 0, "flag")
def run_read(sh):
    fn = rd(sh); R = nr = cs = 0; ok = True; bad = 0
    for x in IN[sh][:(3 if sh == "scan" else 1 if sh == "groupby" else NCHK)]:
        rows = fn(x); n_, c_, o_ = canon(sh, x, rows); nr += n_; cs += c_; ok = ok and o_
        if not o_ and bad < 2: bad += 1; find(sh, "mismatch", f"input={x} rows={n_} sum={c_} sample={str(rows[:3])[:200]}")
    chk(sh, nr, cs, ok); measure(sh, fn)
def wstate(ty, sample_ids, expv):  # (count, sum of grp + sum of int(val*8) over the sample) read back with SQL in every arm
    c = scalar(f"SELECT count(*) AS c FROM {ty}"); g = int(scalar(f"SELECT sum(grp) AS g FROM {ty}", "g") or 0); sv = 0; sok = True
    for i in sample_ids:
        rr = db.query("sql", f"SELECT val FROM {ty} WHERE id = ?", i).to_list()
        if len(rr) != 1 or abs(rr[0]["val"] - expv[i]) > 1e-9: sok = False; continue
        sv += int(round(rr[0]["val"] * 8))
    return c, g + sv, sok
def run_write(sh):
    fn = wr(sh); measure(sh, fn)
    if sh == "create1": pass
    elif sh == "upsert":
        for i, v in IN["upsert"]: exp[i] = v
    elif sh == "update":
        for i, v in IN["update"]: exp[i] = v
    if sh in ("create1", "upsert", "update"):
        smp = sorted(random.Random(SEED + 9).sample(sorted(exp), min(NCHK, len(exp)))); c, cs, sok = wstate("W", smp, exp)
        ok = sok and c == len(exp) and cs == sum(i % 100 for i in exp) + sum(int(round(exp[i] * 8)) for i in smp)
    else:
        bexp = {q["id"]: q["val"] for b in IN["batch"] for q in b}; smp = sorted(random.Random(SEED + 10).sample(sorted(bexp), min(NCHK, len(bexp)))); c, cs, sok = wstate("B", smp, bexp)
        ok = sok and c == len(bexp) and cs == sum(i % 100 for i in bexp) + sum(int(round(bexp[i] * 8)) for i in smp)
    chk(sh, c, cs, ok)
    if not ok: find(sh, "mismatch", f"count={c} checksum={cs} sample_ok={sok}")
def plan(sh):  # untimed diagnostics, one PLAN line per read statement: does its EXPLAIN plan mention an index (any failure is only reported, never an error)
    sq, sa, cq, ca = Q[sh]; x = IN[sh][0]
    try:
        rs = db.query("opencypher", "EXPLAIN " + cq, ca(x)) if CY else db.query("sql", "EXPLAIN " + sq, *sa(x))
        txt = str(rs.to_list()).replace("\n", " ")
        print(f"\nPLAN {sh} {LANG} index={'index' in txt.lower()} {txt[:200]}", flush=True)
    except Exception as e: print(f"\nPLAN {sh} {LANG} unavailable {type(e).__name__}", flush=True)
for sh in ("point", "hop1", "scan"): plan(sh)
T4 = pc()
for sh in READS + WRITES:
    try:
        (run_read if sh in READS else run_write)(sh); ran.append(sh)
    except Exception as e:
        errs[sh] = f"{type(e).__name__}: {e}"; find(sh, "error", errs[sh])
t_measure = pc() - T4
res("jvm_heap_max_mib", heap_mib, "MiB"); res("t_graph_s", t_graph + t_g2, "s"); res("t_docs_s", t_docs, "s"); res("t_reopen_s", t_reopen, "s"); res("t_measure_s", t_measure, "s"); res("t_total_s", pc() - T0, "s"); res("nv", NV, "count"); res("nd", ND, "count")
count_ok = all(nres.get(sh) == P[sh][1] for sh in ran)
ok = setup_ok and a.__backend__ == WH and count_ok and (CY or not errs) and len(ran) + len(errs) == len(READS) + len(WRITES) and len(ran) >= 1
info = f"{WH} arm={ARM} lang={LANG} backend={a.__backend__} version={a.__version__} nv={NV} ne={NE} nd={ND} scale={SC} heap_max_mib={heap_mib} ran={','.join(ran)} errors={sorted(errs)} setup_ok={setup_ok}"
print(f"\nINFO {info}", flush=True)
print(f"\nCHECK ok {WH}" if ok else f"\nCHECK FAILED {WH} {info}", flush=True)
try: db.close()
except Exception: pass
shutil.rmtree(path, ignore_errors=True); sys.stdout.flush(); os._exit(0 if ok else 1)
