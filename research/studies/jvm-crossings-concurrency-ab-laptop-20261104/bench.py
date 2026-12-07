#!/usr/bin/env python3
"""REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR 214, or the study is dropped by its probe.
bench.py: ONE fresh process on the JVM wheel (JPype), mixed windows of Python threads on one Database (TA-10: do fewer JPype crossings per read lower the lock cost under concurrency?). Also run, one unit per process, by ../jvm-crossings-concurrency-probe-20261104/run.sh under async-profiler.
Setup (untimed, main thread): graph V(id UNIQUE, grp)/E of CX_NV (20,000) vertices and CX_NE (40,000) edges, the shape and ids of the D-1 profile (../bindings-profile-20261025/profile_workloads.py `mixed`, copied by ../jvm-readpath-glue-ab-laptop-20261103/bench.py).
UNITS (env CX_UNITS, run in this order; every unit = an untimed warm-up window of CX_WARM_S seconds of the SAME unit, then the timed window of CX_S seconds). UNIT = <mix>_t<T>; T = Python threads in the window, all of them created per window (the main thread only does the setup):
  T = 1: one reader thread, no writer.   T >= 2: T-1 reader threads + ONE writer thread.
  mix `d1`: the D-1 profile's workload unchanged: a reader alternates the Cypher 2-hop count `MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c)` (.to_list()) and `SELECT FROM V WHERE id = ? .first()`; the writer does transactions of 10 x [vertex INSERT + CREATE EDGE].
  mix `cut`: the same writer; a reader rotates the four read calls that PR 214 changed or sits next to: `lookup_by_key("V", ["id"], [i])` + `rec.get("grp")` (3 crossings and the has()+get() pair on main, 1 + 1 on the PR), `SELECT ... WHERE id = ? .one()`, `SELECT ... WHERE id >= ? AND id < ? .count()` (K = CX_COUNTK ids),
            and `.first()` (not changed: stays a quarter of the mix). Cypher is left out on purpose: its engine time (about a millisecond) would hide the crossings. Every read of this mix is verified (the record, the id, the count K).
Figures (RESULT, us, lower is better): <unit>_us = window_s x 1e6 / (reader ops + writer transactions); for T >= 2 also <unit>_rd_us = window_s x 1e6 / reader ops and <unit>_wr_us = window_s x 1e6 / writer transactions (info). INFO unit=... lines carry the counts.
Every RESULT row ends with cfg=<new|main> read inside the process (the bridge jar has com.arcadedb.python.DbCalls.lookupFirstKey = the PR). `CHECK ok crossings` only when: the package was imported from the arm's tree (EXPECT_TREE), the JVM backend, every unit ran, no thread had an error or a wrong answer,
every window with a writer committed at least one transaction, and the graph still has NV + committed vertices at the end.
Env: CX_UNITS, CX_S, CX_WARM_S, CX_NV, CX_NE, CX_COUNTK, BENCH_WORK, EXPECT_TREE."""
import os, random, shutil, tempfile, threading, time
import arcadedb as a
import jpype
T = time.perf_counter
E = lambda k, d: int(os.environ.get(k, d))
NV, NE, K = E("CX_NV", 20_000), E("CX_NE", 40_000), E("CX_COUNTK", 20)
S_S, WARM_S = float(os.environ.get("CX_S", 20)), float(os.environ.get("CX_WARM_S", 5))
UNITS = os.environ.get("CX_UNITS", "cut_t1 cut_t2 d1_t2").split()
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/jvm-crossings-concurrency-ab-laptop-20261104/work/db")); os.makedirs(WORK, exist_ok=True)
d = tempfile.mkdtemp(prefix="cx-", dir=WORK); db = None; CFG = "unset"; ok = True
Q = "MATCH (a:V {id: $id})-[:E]->(b)-[:E]->(c) RETURN count(DISTINCT c) AS n"
NID = [NV]                                      # next vertex id of the writer, kept across windows (V.id is UNIQUE)
def res(name, v, unit): print(f"\nRESULT {name} {v:.9g} {unit} cfg={CFG}", flush=True)
def check(cond, what):
    global ok
    if not cond: ok = False; print(f"\nCHECK FAIL {what}", flush=True)
def parse(u):
    mix, _, t = u.rpartition("_t")
    assert mix in ("cut", "d1") and t.isdigit() and int(t) >= 1, f"bad unit {u}"
    return mix, int(t)
def window(mix, nthreads, secs):
    """one window: nthreads Python threads (T=1: one reader; T>=2: T-1 readers + one writer) on `db`; returns the counts and the wall clock"""
    stop = time.time() + secs; lock = threading.Lock(); tot = {"rd": 0, "tx": 0, "err": 0, "bad": 0}
    def reader(seed):
        r = random.Random(seed); n = e = bad = 0
        while time.time() < stop:
            try:
                if mix == "d1":
                    i = r.randrange(NV)
                    if n % 2 == 0: db.query("opencypher", Q, {"id": i}).to_list()
                    else: db.query("sql", "SELECT FROM V WHERE id = ?", i).first()
                else:
                    i = r.randrange(NV - K); k = n % 4            # ids below NV are never written by the writer (it uses ids >= NV): every answer is known
                    if k == 0:
                        rec = db.lookup_by_key("V", ["id"], [i])
                        if rec is None or rec.get("grp") != i % 100: bad += 1
                    elif k == 1:
                        row = db.query("sql", "SELECT FROM V WHERE id = ?", i).one()
                        if row.get("id") != i: bad += 1
                    elif k == 2:
                        if db.query("sql", "SELECT FROM V WHERE id >= ? AND id < ?", i, i + K).count() != K: bad += 1
                    else:
                        row = db.query("sql", "SELECT FROM V WHERE id = ?", i).first()
                        if row is None or row.get("id") != i: bad += 1
                n += 1
            except Exception: e += 1; time.sleep(0.01)
        with lock: tot["rd"] += n; tot["err"] += e; tot["bad"] += bad
    def writer():
        r = random.Random(99); nid = NID[0]; n = e = 0
        while time.time() < stop:
            try:
                with db.transaction():
                    for _ in range(10):
                        db.command("sql", "INSERT INTO V SET id = ?, grp = ?", nid, nid % 100)
                        db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", r.randrange(NV), nid); nid += 1
                n += 1; NID[0] = nid
            except Exception: e += 1; time.sleep(0.01)
        with lock: tot["tx"] += n; tot["err"] += e
    nrd = 1 if nthreads == 1 else nthreads - 1
    ts = [threading.Thread(target=reader, args=(10 + k,)) for k in range(nrd)] + ([threading.Thread(target=writer)] if nthreads >= 2 else [])
    t0 = T()
    for th in ts: th.start()
    for th in ts: th.join()
    tot["wall"] = T() - t0
    return tot
try:
    ids = [parse(u) for u in UNITS]
    rng = random.Random(7)
    db = a.create_database(os.path.join(d, "db"))   # starts the JVM (lazy)
    CFG = "new" if hasattr(jpype.JClass("com.arcadedb.python.DbCalls"), "lookupFirstKey") else "main"
    tree = os.path.dirname(a.__file__); want = os.environ.get("EXPECT_TREE", "")
    print(f"\nINFO arm tree={tree} backend={getattr(a, '__backend__', '?')} cfg={CFG}", flush=True)
    check(bool(want) and os.path.realpath(tree) == os.path.realpath(want + "/arcadedb"), f"package imported from {tree}, not from the arm's tree {want}")
    check(getattr(a, "__backend__", "jvm") == "jvm", "not the JVM backend")
    db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id INTEGER"); db.command("sql", "CREATE PROPERTY V.grp INTEGER"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE"); db.command("sql", "CREATE EDGE TYPE E")
    with db.transaction():
        for i in range(NV): db.command("sql", "INSERT INTO V SET id = ?, grp = ?", i, i % 100)
    grng = random.Random(100)
    for lo in range(0, NE, 5000):
        with db.transaction():
            for _ in range(min(5000, NE - lo)):
                db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", grng.randrange(NV), grng.randrange(NV))
    for u, (mix, nth) in zip(UNITS, ids):
        w = window(mix, nth, WARM_S)                 # untimed warm-up of the same unit
        check(w["err"] == 0 and w["bad"] == 0, f"{u} warm-up errors {w['err']} wrong answers {w['bad']}")
        m = window(mix, nth, S_S)
        ops = m["rd"] + m["tx"]
        res(f"{u}_us", m["wall"] * 1e6 / max(ops, 1), "us")
        if nth >= 2: res(f"{u}_rd_us", m["wall"] * 1e6 / max(m["rd"], 1), "us"); res(f"{u}_wr_us", m["wall"] * 1e6 / max(m["tx"], 1), "us")
        print(f"\nINFO unit={u} mix={mix} threads={nth} warm_ops={w['rd'] + w['tx']} ops={ops} rd_ops={m['rd']} tx={m['tx']} wall_s={m['wall']:.3f} ops_s={ops / m['wall']:.1f} errors={m['err']} wrong={m['bad']}", flush=True)
        check(m["err"] == 0 and m["bad"] == 0 and m["rd"] > 0, f"{u} errors {m['err']} wrong answers {m['bad']} reader ops {m['rd']}")
        if nth >= 2: check(m["tx"] >= 1 and w["tx"] >= 1, f"{u} writer committed {w['tx']} (warm-up) and {m['tx']} transactions")
    nv = db.query("sql", "SELECT count(*) AS n FROM V").first().get("n")
    check(nv == NID[0], f"V holds {nv} vertices, the writer's next id is {NID[0]}")
    if ok: print("\nCHECK ok crossings", flush=True)
finally:
    try:
        if db is not None: db.close()
    except Exception: pass
    shutil.rmtree(d, ignore_errors=True)
