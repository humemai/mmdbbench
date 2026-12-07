#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-readpath-glue-ab-laptop-20261103 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 214 and folded into DECISIONS. Copied from ../jvm-readpath-glue-ab-laptop-20261025/bench.py (2026-11-03); changes: the package is `arcadedb` (was arcadedb_embedded), count_us added, the INFO arm line.
bench.py: ONE fresh process on the JVM wheel (JPype), warm reads and small transactions, then the mixed window. Every phase runs twice (a full warm-up pass, then the timed pass) and reports the timed pass.
 1 lookup_by_key_us   RP_NLOOK (100,000) `db.lookup_by_key("D", ["id"], [i])`, random ids of the unique index
 2 select_first_us    RP_NFIRST (100,000) `db.query("sql", "SELECT FROM D WHERE id = ?", i).first()`
 3 select_one_us      RP_NONE (50,000) the same statement with `.one()`
 3b count_us          RP_NCOUNT (20,000) `db.query("sql", "SELECT FROM D WHERE id >= ? AND id < ?", i, i + RP_COUNTK).count()` on the unique index: RP_COUNTK (20) rows each; figure = per count() call (added 2026-11-03, see README amendment)
 4 docget_us          RP_NDOC (30,000) records fetched before the clock; per record `doc.get("grp")`, `doc.get("val")`, `doc.get("tag")` (3 gets); figure = per get
 5 tx_us              RP_NTX (20,000) `with db.transaction(): db.command("sql", "INSERT INTO W SET id = ?", i)`; figure = per transaction
 6 mixed_us_per_op    RP_MIX_S (30) seconds of 3 reader threads (Cypher 2-hop count / SELECT by id .first(), alternating) + 1 writer thread (a transaction of 10 x [vertex INSERT + CREATE EDGE]) on a graph
                      of RP_NV vertices and RP_NE edges: the window of ../bindings-profile-20261025/profile_workloads.py `mixed`. Figure = window_s * 1e6 / (reader ops + writer transactions); mixed_ops_s (the inverse) is reported as INFO.
Every RESULT row ends with cfg=<new|main>, read inside the process: `new` when the bridge jar has DbCalls.lookupFirstKey (the branch), `main` when not. `CHECK ok readpath` is printed only when, untimed after the clock: every lookup / first() / one() found its
record, the sums of the 3 x RP_NDOC gets equal the generator's, W holds exactly RP_NTX rows, no reader thread had an error and the writer committed at least one transaction.
Env: RP_ND (200,000 documents in D), RP_NLOOK, RP_NFIRST, RP_NONE, RP_NCOUNT, RP_COUNTK, RP_NDOC, RP_NTX, RP_MIX_S, RP_NV (20,000), RP_NE (40,000), BENCH_WORK."""
import os, random, shutil, tempfile, threading, time
import arcadedb as a
import jpype
T = time.perf_counter
E = lambda k, d: int(os.environ.get(k, d))
ND, NLOOK, NFIRST, NONE_, NDOC, NTX = E("RP_ND", 200_000), E("RP_NLOOK", 100_000), E("RP_NFIRST", 100_000), E("RP_NONE", 50_000), E("RP_NDOC", 30_000), E("RP_NTX", 20_000)
NCOUNT, COUNTK = E("RP_NCOUNT", 20_000), E("RP_COUNTK", 20)
MIX_S, NV, NE = float(os.environ.get("RP_MIX_S", 30)), E("RP_NV", 20_000), E("RP_NE", 40_000)
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-readpath-glue-ab-laptop-20261103/work/db")); os.makedirs(WORK, exist_ok=True)
d = tempfile.mkdtemp(prefix="rp-", dir=WORK); db = None; CFG = "unset"; ok = True
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit} cfg={CFG}", flush=True)
def check(cond, what):
    global ok
    if not cond: ok = False; print(f"\nCHECK FAIL {what}", flush=True)
def phase(fn, n):
    fn(); t = T(); out = fn(); return (T() - t) / n * 1e6, out
try:
    rng = random.Random(7)
    db = a.create_database(os.path.join(d, "db"))   # starts the JVM (lazy)
    CFG = "new" if hasattr(jpype.JClass("com.arcadedb.python.DbCalls"), "lookupFirstKey") else "main"
    tree = os.path.dirname(a.__file__); want = os.environ.get("EXPECT_TREE", "")
    print(f"\nINFO arm tree={tree} backend={getattr(a, '__backend__', '?')} cfg={CFG}", flush=True)
    check(bool(want) and os.path.realpath(tree) == os.path.realpath(want + "/arcadedb"), f"package imported from {tree}, not from the arm's tree {want}")
    check(getattr(a, "__backend__", "jvm") == "jvm", "not the JVM backend")
    db.command("sql", "CREATE DOCUMENT TYPE D"); db.command("sql", "CREATE PROPERTY D.id INTEGER"); db.command("sql", "CREATE PROPERTY D.grp INTEGER")
    db.command("sql", "CREATE PROPERTY D.val DOUBLE"); db.command("sql", "CREATE PROPERTY D.tag STRING"); db.command("sql", "CREATE INDEX ON D (id) UNIQUE")
    db.command("sql", "CREATE DOCUMENT TYPE W"); db.command("sql", "CREATE PROPERTY W.id INTEGER")
    db.insert_many("D", [{"id": i, "grp": i % 100, "val": i * 0.5, "tag": f"t{i % 1000}"} for i in range(ND)])
    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id INTEGER"); db.command("sql", "CREATE PROPERTY V.grp INTEGER"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE"); db.command("sql", "CREATE EDGE TYPE E")
    with db.transaction():
        for i in range(NV): db.command("sql", "INSERT INTO V SET id = ?, grp = ?", i, i % 100)
    grng = random.Random(100)
    for lo in range(0, NE, 5000):
        with db.transaction():
            for _ in range(min(5000, NE - lo)):
                db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", grng.randrange(NV), grng.randrange(NV))
    ids = rng.sample(range(ND), max(NLOOK, NFIRST, NONE_, NDOC))
    def look():
        s = 0
        for i in ids[:NLOOK]: s += db.lookup_by_key("D", ["id"], [i]) is not None
        return s
    def first():
        s = 0
        for i in ids[:NFIRST]: s += db.query("sql", "SELECT FROM D WHERE id = ?", i).first() is not None
        return s
    def one():
        s = 0
        for i in ids[:NONE_]: s += db.query("sql", "SELECT FROM D WHERE id = ?", i).one() is not None
        return s
    cids = [r.randrange(ND - COUNTK) for r in (random.Random(11),) for _ in range(NCOUNT)]
    def counts():
        s = 0
        for i in cids: s += db.query("sql", "SELECT FROM D WHERE id >= ? AND id < ?", i, i + COUNTK).count()
        return s
    docs = [db.lookup_by_key("D", ["id"], [i]) for i in ids[:NDOC]]
    def gets():
        g = v = n = 0
        for doc in docs: g += doc.get("grp"); v += doc.get("val"); n += len(doc.get("tag"))
        return g, v, n
    def txs():
        for i in range(NTX):
            with db.transaction(): db.command("sql", "INSERT INTO W SET id = ?", i)
    us, out = phase(look, NLOOK); res("lookup_by_key_us", us, "us"); check(out == NLOOK, f"lookup found {out}/{NLOOK}")
    us, out = phase(first, NFIRST); res("select_first_us", us, "us"); check(out == NFIRST, f"first found {out}/{NFIRST}")
    us, out = phase(one, NONE_); res("select_one_us", us, "us"); check(out == NONE_, f"one found {out}/{NONE_}")
    us, out = phase(counts, NCOUNT); res("count_us", us, "us"); check(out == NCOUNT * COUNTK, f"count summed {out} != {NCOUNT * COUNTK}")
    us, out = phase(gets, 3 * NDOC); res("docget_us", us, "us")
    want = (sum(i % 100 for i in ids[:NDOC]), sum(i * 0.5 for i in ids[:NDOC]), sum(len(f"t{i % 1000}") for i in ids[:NDOC]))
    check(out == want, f"doc.get sums {out} != {want}")
    fn = lambda: None
    t = T(); txs(); warm = T() - t                 # warm pass, then the timed one (its rows are the second NTX of W)
    t = T(); txs(); us = (T() - t) / NTX * 1e6; res("tx_us", us, "us")
    check(db.query("sql", "SELECT count(*) AS n FROM W").first().get("n") == 2 * NTX, "W row count")
    stop = time.time() + MIX_S; counts = {"cy": 0, "pt": 0, "tx": 0}; errs = {"reader": 0, "writer": 0}; lock = threading.Lock()
    q = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
    def reader(seed):
        r = random.Random(seed); c1 = c2 = e = 0
        while time.time() < stop:
            try:
                i = r.randrange(NV)
                if (c1 + c2) % 2 == 0: db.query("opencypher", q, {"id": i}).to_list(); c1 += 1
                else: db.query("sql", "SELECT FROM V WHERE id = ?", i).first(); c2 += 1
            except Exception: e += 1; time.sleep(0.01)
        with lock: counts["cy"] += c1; counts["pt"] += c2; errs["reader"] += e
    def writer():
        r = random.Random(99); nid, n, e = NV, 0, 0
        while time.time() < stop:
            try:
                with db.transaction():
                    for _ in range(10):
                        db.command("sql", "INSERT INTO V SET id = ?, grp = ?", nid, nid % 100)
                        db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", r.randrange(NV), nid); nid += 1
                n += 1
            except Exception: e += 1; time.sleep(0.01)
        with lock: counts["tx"] += n; errs["writer"] += e
    ts = [threading.Thread(target=reader, args=(10 + k,)) for k in range(3)] + [threading.Thread(target=writer)]
    t0 = T()
    for th in ts: th.start()
    for th in ts: th.join()
    wall = T() - t0; ops = counts["cy"] + counts["pt"] + counts["tx"]
    res("mixed_us_per_op", wall * 1e6 / max(ops, 1), "us"); print(f"\nINFO mixed ops_s {ops / wall:.1f} counts {counts} errors {errs}", flush=True)
    check(errs["reader"] == 0 and counts["tx"] >= 1 and counts["cy"] > 0 and counts["pt"] > 0, f"mixed counts {counts} errors {errs}")
    if ok: print("\nCHECK ok readpath", flush=True)
finally:
    try:
        if db is not None: db.close()
    except Exception: pass
    shutil.rmtree(d, ignore_errors=True)
