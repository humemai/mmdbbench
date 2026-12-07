#!/usr/bin/env python3
"""REMOVE WHEN: the savepoint-ab study (README in this folder) is finished.
probe.py ARM: ONE fresh process per call. ARM A = statement savepoints ON (engine default), ARM B = OFF (-Darcadedb.txStatementSavepointMaxEntries=0 passed through start_jvm(jvm_args=[...])); nothing else differs.
Prints `RESULT <figure>_{1st,warm}_ms <value> ms` (lower is better), `INFO ...`, and `CHECK ok figures` / `CHECK ok semantics` only when every answer matches the value computed in Python from the generators
(untimed, after each clock) and the arm really behaves as its label says (a failed statement in a kept transaction: A commits the rest, B refuses the commit). Env: SCALE (divide every size, smoke only, default 1),
PASSES (default 3: pass 1 = *_1st_ms, last pass = *_warm_ms; every pass uses fresh types), REQUIRE_SAVEPOINT (default 1: the jar must carry StatementSavepoint and the effective setting must be the arm's), SP_HEAP (default 4g).
Figures per pass, wall ms of the loop including its commit: insert1 (single-row INSERT x N in ONE transaction), update1 (indexed UPDATE x N, one transaction), select_tx (indexed SELECT x N inside a transaction: savepoint taken per query()),
select_auto (same SELECTs outside any transaction: CONTROL, no savepoint by construction), insertN (a 10,000-row INSERT ... VALUES statement x 5, one transaction each), and the bindings mix: mix_insert_many (db.insert_many, owns its
transaction: CONTROL), mix_graph_batch (graph_batch vertices+edges: CONTROL), mix_sql_tx (SQL UPDATE/SELECT/INSERT/CREATE EDGE inside one db.transaction()), mix_total (their sum)."""
import os, sys, time, json, random, shutil, tempfile, glob, hashlib
T = time.perf_counter
ARM = sys.argv[1]; assert ARM in ("A", "B"), ARM
SCALE = max(1, int(os.environ.get("SCALE", "1"))); PASSES = max(1, int(os.environ.get("PASSES", "3")))
REQ = os.environ.get("REQUIRE_SAVEPOINT", "1") == "1"; HEAP = os.environ.get("SP_HEAP", "4g")
WORK = os.environ.get("BENCH_WORK", os.path.expanduser("~/build-scratch/savepoint-ab-work")); os.makedirs(WORK, exist_ok=True)
N = 50_000 // SCALE; MROWS = 10_000 // SCALE; MSTMT = 5
MD, MV, ME, MU, MS, MI, MC = 20_000 // SCALE, 5_000 // SCALE, 10_000 // SCALE, 5_000 // SCALE, 2_000 // SCALE, 1_000 // SCALE, 500 // SCALE
d = tempfile.mkdtemp(prefix="spab-", dir=WORK); db = None
def res(name, v): print(f"\nRESULT {name} {v:.9g} ms", flush=True)
def info(s): print(f"\nINFO {s}", flush=True)
def ms(t): return (T() - t) * 1000.0
def close(x):
    try:
        if x is not None: x.close()
    except Exception: pass

try:
    from arcadedb_embedded.jvm import start_jvm
    start_jvm(heap_size=HEAP, jvm_args=(["-Darcadedb.txStatementSavepointMaxEntries=0"] if ARM == "B" else None))
    import jpype, arcadedb_embedded as adb
    jar = glob.glob(os.path.join(os.path.dirname(adb.__file__), "jars", "arcadedb-engine-*.jar"))[0]
    sha = hashlib.sha256(open(jar, "rb").read()).hexdigest(); want = os.environ.get("PROBE_EXPECT_ENGINE_SHA", "")
    assert not want or sha == want, f"engine jar {sha} is not the pinned {want}"
    try: jpype.JClass("com.arcadedb.database.StatementSavepoint"); has_sp = True
    except Exception: has_sp = False
    try: cfg = int(jpype.JClass("com.arcadedb.GlobalConfiguration").valueOf("TX_STATEMENT_SAVEPOINT_MAX_ENTRIES").getValueAsInteger())
    except Exception: cfg = None
    ja = list(jpype.JClass("java.lang.management.ManagementFactory").getRuntimeMXBean().getInputArguments())
    info(f"arm={ARM} engine_sha256={sha[:16]} has_StatementSavepoint={has_sp} effective_max_entries={cfg} heap={HEAP} SCALE={SCALE} PASSES={PASSES} jvm_args=" + " ".join(map(str, ja)))
    if REQ:
        assert has_sp, "the engine jar has no StatementSavepoint: not a PR-head build (REQUIRE_SAVEPOINT=0 only for the laptop smoke)"
        assert cfg == (100000 if ARM == "A" else 0), f"effective txStatementSavepointMaxEntries is {cfg} in arm {ARM}"
    db = adb.create_database(os.path.join(d, "db"))
    def cmd(sql, *a):
        r = db.command("sql", sql, *a)
        if r is not None: r.close()
    def scalar(sql, col):
        return db.query("sql", sql).to_list()[0][col]
    def doc_type(t):
        for s in (f"CREATE DOCUMENT TYPE {t}", f"CREATE PROPERTY {t}.k INTEGER", f"CREATE PROPERTY {t}.v INTEGER", f"CREATE PROPERTY {t}.s STRING", f"CREATE INDEX ON {t} (k) UNIQUE"): cmd(s)
    figs = {}; ok = True
    def rec(p, name, v): figs.setdefault(name, []).append(v)
    def check(what, got, want):
        global ok
        if int(got) != int(want): ok = False; print(f"\nCHECKFAIL {what}: got {got}, want {want}", flush=True)
    for p in range(1, PASSES + 1):
        t_ = f"T{p}"; doc_type(t_)
        rng = random.Random(100 + p); perm = list(range(N)); rng.shuffle(perm); sel = list(range(N)); random.Random(200 + p).shuffle(sel)
        ins = f"INSERT INTO {t_} SET k = ?, v = ?, s = ?"; upd = f"UPDATE {t_} SET v = ? WHERE k = ?"; sq = f"SELECT FROM {t_} WHERE k = ?"
        t = T()
        with db.transaction():
            for i in range(N): db.command("sql", ins, i, i * 7, f"row-{i}").close()
        rec(p, "insert1", ms(t)); check("insert1 count", scalar(f"SELECT count(*) AS c FROM {t_}", "c"), N)
        t = T()
        with db.transaction():
            for k in perm: db.command("sql", upd, (k % 5) + 1, k).close()
        rec(p, "update1", ms(t)); want_sv = sum((k % 5) + 1 for k in range(N)); check("update1 sum", scalar(f"SELECT sum(v) AS s FROM {t_}", "s"), want_sv)
        t = T(); tot = 0
        with db.transaction():
            for k in sel: tot += int(db.query("sql", sq, k).to_list()[0]["v"])
        rec(p, "select_tx", ms(t)); check("select_tx sum", tot, want_sv)
        t = T(); tot = 0
        for k in sel: tot += int(db.query("sql", sq, k).to_list()[0]["v"])
        rec(p, "select_auto", ms(t)); check("select_auto sum", tot, want_sv)
        stm = [f"INSERT INTO {t_} (k, v, s) VALUES " + ",".join(f"({N + r * MROWS + j}, {j}, 'm')" for j in range(MROWS)) for r in range(MSTMT)]   # built before the clock
        t = T()
        for s in stm:
            with db.transaction(): cmd(s)
        rec(p, "insertN", ms(t)); check("insertN count", scalar(f"SELECT count(*) AS c FROM {t_}", "c"), N + MSTMT * MROWS)
        m_, v_, e_ = f"M{p}", f"V{p}", f"E{p}"; doc_type(m_); cmd(f"CREATE VERTEX TYPE {v_}"); cmd(f"CREATE EDGE TYPE {e_}")
        docs = [{"k": i, "v": i * 3, "s": f"mix-{i}"} for i in range(MD)]; vprops = [{"id": i} for i in range(MV)]
        es = [random.Random(300 + p).randrange(MV) for _ in range(ME)]; ed = [random.Random(400 + p).randrange(MV) for _ in range(ME)]
        t = T(); db.insert_many(m_, docs); a = ms(t); rec(p, "mix_insert_many", a)
        t = T()
        with db.graph_batch(batch_size=max(1000, ME // 2)) as gb:
            rids = gb.create_vertices(v_, vprops); gb.new_edges([rids[i] for i in es], e_, [rids[i] for i in ed])
        b = ms(t); rec(p, "mix_graph_batch", b)
        mperm = list(range(MD)); random.Random(500 + p).shuffle(mperm); mperm = mperm[:MU]
        ce = [(rids[random.Random(600 + p).randrange(MV)], rids[random.Random(700 + p).randrange(MV)]) for _ in range(MC)]
        t = T(); sv = 0
        with db.transaction():
            for k in mperm: db.command("sql", f"UPDATE {m_} SET v = ? WHERE k = ?", (k % 5) + 1, k).close()
            for k in mperm[:MS]: sv += int(db.query("sql", f"SELECT FROM {m_} WHERE k = ?", k).to_list()[0]["v"])
            for i in range(MI): db.command("sql", f"INSERT INTO {m_} SET k = ?, v = ?, s = ?", MD + i, 1, "tail").close()
            for s_, d_ in ce: db.command("sql", f"CREATE EDGE {e_} FROM {s_} TO {d_}").close()
        c = ms(t); rec(p, "mix_sql_tx", c); rec(p, "mix_total", a + b + c)
        check("mix select sum", sv, sum((k % 5) + 1 for k in mperm[:MS])); check("mix M count", scalar(f"SELECT count(*) AS c FROM {m_}", "c"), MD + MI)
        want_m = sum(i * 3 for i in range(MD) if i not in set(mperm)) + sum((k % 5) + 1 for k in mperm) + MI
        check("mix M sum", scalar(f"SELECT sum(v) AS s FROM {m_}", "s"), want_m)
        check("mix V count", scalar(f"SELECT count(*) AS c FROM {v_}", "c"), MV); check("mix E count", scalar(f"SELECT count(*) AS c FROM {e_}", "c"), ME + MC)
        info(f"pass {p} " + " ".join(f"{k}={v[-1]:.1f}" for k, v in figs.items()))
    for name, vals in figs.items():
        res(name + "_1st_ms", vals[0]); res(name + "_warm_ms", vals[-1])
    info("passes_ms " + " ".join(f"{k}:" + "/".join(f"{x:.0f}" for x in v) for k, v in figs.items()))
    if ok: print("\nCHECK ok figures", flush=True)
    # semantics (untimed): a statement that fails inside a transaction the caller keeps. ON: it is undone, the rest commits. OFF: the transaction is refused (a statement, or its commit, raises) and nothing of it stays.
    doc_type("S")
    with db.transaction():
        for k in (1, 2, 3): cmd("INSERT INTO S SET k = ?, v = 0, s = 'base'", k)
    refused = []; db.begin()
    cmd("INSERT INTO S SET k = 10, v = 0, s = 'tx'")
    # fails in its middle row at statement time (a value that cannot convert to INTEGER; a duplicate key would only fail at commit): row 30 is written first, then the statement raises
    try: cmd("INSERT INTO S (k, v, s) VALUES (30, 0, 'x'), (31, 'abc', 'x'), (32, 0, 'x')"); refused.append("failing statement did NOT fail")
    except Exception: pass
    try: cmd("INSERT INTO S SET k = 11, v = 0, s = 'tx'")
    except Exception as e: refused.append("insert: " + str(e)[:60])
    try: db.commit()
    except Exception as e:
        refused.append("commit: " + str(e)[:60])
        try:
            if db.is_transaction_active(): db.rollback()
        except Exception: pass
    cnt = int(scalar("SELECT count(*) AS c FROM S", "c")); keys = sorted(int(r["k"]) for r in db.query("sql", "SELECT k FROM S").to_list())
    info(f"semantics arm={ARM} refused={refused} keys_after={keys}")
    if not has_sp: print("\nCHECK skip semantics: this engine jar has no StatementSavepoint (laptop smoke only)", flush=True)
    elif ARM == "A" and not any("did NOT" in r for r in refused) and not [r for r in refused if r.startswith(("insert", "commit"))] and keys == [1, 2, 3, 10, 11]: print("\nCHECK ok semantics", flush=True)
    elif ARM == "B" and not any("did NOT" in r for r in refused) and refused and keys == [1, 2, 3]: print("\nCHECK ok semantics", flush=True)
    else: print(f"\nCHECKFAIL semantics arm {ARM}: refused={refused} keys={keys}", flush=True)
finally:
    close(db)
    shutil.rmtree(d, ignore_errors=True)
