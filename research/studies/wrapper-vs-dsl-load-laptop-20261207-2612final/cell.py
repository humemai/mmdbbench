#!/usr/bin/env python3
"""cell.py UNIT ARM: ONE fresh process, one bulk load through one load API on the wheel unzipped in CELL_TREE (study.py starts it, never by hand
on a lane). The database CELL_DB is replaced by a new empty one; the schema and the UNIQUE index on id are made untimed, then the timed phase.

UNIT (j|n)docs: SIZE documents T(id INTEGER UNIQUE, grp INTEGER, val DOUBLE, cat STRING, txt STRING, ok BOOLEAN, tags LIST of 3 strings), rows a closed form of id.
  A, Z  db.insert_many("T", rows), commit_every unset (the wheel's default), rows in slices of 100,000
  B     INSERT INTO T CONTENT :rows, the 10,000-row chunk as ONE named parameter (a list of dicts), one transaction per chunk
  C     the naive loop: one db.command per row, INSERT INTO T SET id = :id, ..., a transaction per 10,000 rows
  D     openCypher UNWIND $rows AS r CREATE (:T {...}), 10,000 rows per statement and transaction (T is a VERTEX type in this arm)
  E     INSERT INTO T CONTENT [{json}, ...], the chunk as a JSON text literal, one transaction per chunk
UNIT (j|n)graph: NV vertices V(id INTEGER UNIQUE) and NE edges E chosen by key (numpy default_rng(100); self loops and repeats allowed).
  A, Z  db.graph_batch(expected_edge_count=NE, parallel_flush=True): create_vertices in one call, new_edges with the RIDs it returned
  B     CREATE VERTEX V CONTENT :rows in 10,000-row chunks, then one CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (...) per edge, a transaction per 10,000
  C     openCypher UNWIND $rows AS r CREATE (:V {id: r.id}) and UNWIND $edges AS e MATCH (a:V {id: e.s}), (b:V {id: e.d}) CREATE (a)-[:E]->(b), 10,000 per statement and transaction
Prints "RESULT name value unit" (total_s is the gating figure: row generation plus the load calls), "INFO identity {...}" and "CHECK ok UNIT" only when
the backend is the unit's, the counts are right, LOOK_N random stored records plus ids 0, 7 and the last equal the generator in every property
(graph: for 200 of them the out('E') and in('E') neighbour id lists equal the numpy edge list), EXPLAIN of id = 7 uses the index and a duplicate id is refused.
"""
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.abspath(os.environ["CELL_TREE"])
sys.path.insert(0, HERE)
sys.path.insert(0, TREE)
import numpy as np  # noqa: E402

import arcadedb as a  # noqa: E402
import plan  # noqa: E402

UNIT, ARM = sys.argv[1], sys.argv[2]
SHAPE = plan.shape(UNIT)
KIND = plan.KIND[SHAPE][ARM]
assert ARM in plan.arms(UNIT), (UNIT, ARM)
N_DOCS, N_V, N_E, LOOK_N = plan.sizes()
PC = time.perf_counter
CH, SLICE, ADJ_N = 10_000, 100_000, 200
PATH = os.environ["CELL_DB"]


def res(name, value, unit):
    print(f"\nRESULT {name} {value:.9g} {unit}", flush=True)


def vm(key):
    with open("/proc/self/status") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024.0
    return 0.0


def reset_hwm():
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


def heap_mib():
    if a.__backend__ == "jvm":
        import jpype
        return int(jpype.JClass("java.lang.Runtime").getRuntime().maxMemory()) / 1048576.0
    m = re.search(r"-Xmx(\d+)([mMgG])", os.environ.get("ARCADEDB_NATIVE_ISOLATE_ARGS", ""))
    return float(m.group(1)) * (1024 if m.group(2) in "gG" else 1) if m else 0.0


def run(lang, text, *args):
    """One command, its result closed (the same for every arm)."""
    r = db.command(lang, text, *args)
    if r is not None:
        try:
            r.close()
        except Exception:  # noqa: BLE001 - a result that cannot be closed is not a finding
            pass


def same(x, y):
    if isinstance(y, bool):
        return bool(x) == y
    if isinstance(y, float):
        return abs(float(x) - y) <= 1e-9 * max(1.0, abs(y))
    if isinstance(y, list):
        return list(x) == y
    return x == y


def rec_ok(r, exp):
    return r is not None and all(k in r and same(r[k], v) for k, v in exp.items())


def rows_of(lo, hi):
    ids = np.arange(lo, hi, dtype=np.int64)
    idl = ids.tolist()
    cols = {"id": idl, "grp": (ids % 1000).tolist(), "val": ((ids * 37 % 10007) / 7.0).tolist(), "cat": ["c%d" % (k % 20) for k in idl],
            "txt": ["row-%d-%s" % (k, "x" * (k % 24)) for k in idl], "ok": [k % 3 == 0 for k in idl],
            "tags": [["t%d" % (k % 7), "u%d" % (k % 11), "v%d" % (k % 13)] for k in idl]}
    names = list(cols)
    return [dict(zip(names, r)) for r in zip(*(cols[n] for n in names))]


SQL_SET = "INSERT INTO T SET id = :id, grp = :grp, val = :val, cat = :cat, txt = :txt, ok = :ok, tags = :tags"
CY_DOCS = "UNWIND $rows AS r CREATE (:T {id: r.id, grp: r.grp, val: r.val, cat: r.cat, txt: r.txt, ok: r.ok, tags: r.tags})"
EDGE_SQL = "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)"
CY_V = "UNWIND $rows AS r CREATE (:V {id: r.id})"
CY_E = "UNWIND $edges AS e MATCH (a:V {id: e.s}), (b:V {id: e.d}) CREATE (a)-[:E]->(b)"

shutil.rmtree(PATH, ignore_errors=True)
db = a.create_database(PATH)
try:
    from arcadedb._build_info import SOURCE_COMMIT
except ImportError:
    SOURCE_COMMIT = ""
identity = {"backend": a.__backend__, "version": a.__version__, "engine": str(db.query("sql", "SELECT version() AS v").to_list()[0]["v"]),
            "source_commit": SOURCE_COMMIT, "from_tree": os.path.abspath(a.__file__).startswith(TREE + os.sep)}
print("INFO identity " + json.dumps(identity, sort_keys=True), flush=True)
gen = adj_s = 0.0
if SHAPE == "docs":
    TY, rows_total = "T", N_DOCS
    run("sql", "CREATE VERTEX TYPE T" if KIND == "cypher" else "CREATE DOCUMENT TYPE T")
    for p, ty in (("id", "INTEGER"), ("grp", "INTEGER"), ("val", "DOUBLE"), ("cat", "STRING"), ("txt", "STRING"), ("ok", "BOOLEAN"), ("tags", "LIST")):
        run("sql", f"CREATE PROPERTY T.{p} {ty}")
    run("sql", "CREATE INDEX ON T (id) UNIQUE")
    ok_hwm, rss_pre, t0 = reset_hwm(), vm("VmRSS"), PC()
    for lo in range(0, N_DOCS, SLICE):
        t = PC()
        rows = rows_of(lo, min(N_DOCS, lo + SLICE))
        gen += PC() - t
        if KIND == "wrapper":
            db.insert_many("T", rows)
            continue
        for c in range(0, len(rows), CH):
            chunk = rows[c:c + CH]
            db.begin()
            if KIND == "sql":
                run("sql", "INSERT INTO T CONTENT :rows", {"rows": chunk})
            elif KIND == "sqljson":
                run("sql", "INSERT INTO T CONTENT " + json.dumps(chunk))
            elif KIND == "cypher":
                run("opencypher", CY_DOCS, {"rows": chunk})
            else:
                for r in chunk:
                    run("sql", SQL_SET, r)
            db.commit()
    total, peak = PC() - t0, vm("VmHWM")
    cnt = db.query("sql", "SELECT count(*) AS c FROM T").to_list()[0]["c"]
    cnt_ok = cnt == N_DOCS
    sample = sorted(set(np.random.default_rng(5).integers(0, N_DOCS, LOOK_N).tolist()) | {0, 7, N_DOCS - 1})
    t = PC()
    got = {k: db.query("sql", "SELECT FROM T WHERE id = ?", k).to_list() for k in sample}
    look_s = PC() - t
    recs_ok = all(len(got[k]) == 1 and rec_ok(got[k][0], rows_of(k, k + 1)[0]) for k in sample)
    dup_sql, rows_loaded = ("CREATE VERTEX T SET id = 7" if KIND == "cypher" else "INSERT INTO T SET id = 7"), N_DOCS
else:
    TY, rows_total, rows_loaded = "V", N_E, N_E
    for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE EDGE TYPE E", "CREATE INDEX ON V (id) UNIQUE"):
        run("sql", s)
    g = np.random.default_rng(100)
    SRC, DST = g.integers(0, N_V, N_E, dtype=np.int64), g.integers(0, N_V, N_E, dtype=np.int64)
    ok_hwm, rss_pre, t0 = reset_hwm(), vm("VmRSS"), PC()
    if KIND == "wrapper":
        with db.graph_batch(expected_edge_count=N_E, parallel_flush=True) as gb:
            rows = [{"id": k} for k in range(N_V)]
            rids = gb.create_vertices("V", rows)
            del rows
            for s in range(0, N_E, SLICE):
                e = min(N_E, s + SLICE)
                gb.new_edges([rids[i] for i in SRC[s:e].tolist()], "E", [rids[i] for i in DST[s:e].tolist()])
            del rids
    else:
        for lo in range(0, N_V, CH):
            rows = [{"id": k} for k in range(lo, min(N_V, lo + CH))]
            db.begin()
            if KIND == "sql":
                run("sql", "CREATE VERTEX V CONTENT :rows", {"rows": rows})
            else:
                run("opencypher", CY_V, {"rows": rows})
            db.commit()
        sk, dk = SRC.tolist(), DST.tolist()
        for s in range(0, N_E, CH):
            e = min(N_E, s + CH)
            db.begin()
            if KIND == "sql":
                for i in range(s, e):
                    run("sql", EDGE_SQL, sk[i], dk[i])
            else:
                run("opencypher", CY_E, {"edges": [{"s": sk[i], "d": dk[i]} for i in range(s, e)]})
            db.commit()
    total, peak = PC() - t0, vm("VmHWM")
    cnt = db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"]
    ne = db.query("sql", "SELECT count(*) AS c FROM E").to_list()[0]["c"]
    cnt_ok = cnt == N_V and ne == N_E
    sample = sorted(set(np.random.default_rng(5).integers(0, N_V, LOOK_N).tolist()) | {0, 7, N_V - 1})
    t = PC()
    got = {k: db.query("sql", "SELECT FROM V WHERE id = ?", k).to_list() for k in sample}
    look_s = PC() - t
    recs_ok = all(len(got[k]) == 1 and got[k][0].get("id") == k for k in sample)
    t, adj_ok = PC(), True
    for k in sample[:ADJ_N]:
        eo, ei = sorted(DST[SRC == k].tolist()), sorted(SRC[DST == k].tolist())
        go = sorted(r["id"] for r in db.query("sql", "SELECT expand(out('E')) FROM V WHERE id = ?", k).to_list())
        gi = sorted(r["id"] for r in db.query("sql", "SELECT expand(in('E')) FROM V WHERE id = ?", k).to_list())
        adj_ok = adj_ok and go == eo and gi == ei
    adj_s, recs_ok, dup_sql = PC() - t, recs_ok and adj_ok, "CREATE VERTEX V SET id = 7"
plan_text = str(db.query("sql", f"EXPLAIN SELECT FROM {TY} WHERE id = 7").to_list()[0].get("executionPlanAsString", ""))
uses_index = "FETCH FROM INDEX" in plan_text
try:
    run("sql", dup_sql)
    dup_refused = False
except Exception:  # noqa: BLE001 - the refusal is the check
    dup_refused = True
hp = heap_mib()
db.close()
nbytes = sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(PATH) for f in fs)
for name, value, unit in (("total_s", total, "s"), ("gen_s", gen, "s"), ("lookup_s", look_s, "s"), ("adj_s", adj_s, "s"), ("peak_rss_mib", peak, "MiB"),
                          ("rss_pre_mib", rss_pre, "MiB"), ("db_bytes", nbytes, "B"), ("rows_loaded", rows_loaded, "rows"), ("rows_total", rows_total, "rows"),
                          ("heap_max_mib", hp, "MiB")):
    res(name, value, unit)
ok = a.__backend__ == os.environ["CELL_BACKEND"] and cnt_ok and recs_ok and uses_index and dup_refused and nbytes > 0 and hp > 0
print(f"INFO {UNIT} arm={ARM} kind={KIND} rows_loaded={rows_loaded} count={cnt} lookups={len(sample)} recs_ok={recs_ok} uses_index={uses_index} "
      f"dup_refused={dup_refused} cnt_ok={cnt_ok} hwm_reset={ok_hwm}", flush=True)
if not ok:
    print(f"INFO problem plan={plan_text!r}", flush=True)
else:
    print(f"CHECK ok {UNIT}", flush=True)
shutil.rmtree(PATH, ignore_errors=True)
sys.stdout.flush()
sys.stderr.flush()
os._exit(0 if ok else 1)
