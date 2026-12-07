# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 3: Python functions (PR #391). python3 p3_functions.py CASE ; run via OV=pr391 ./run.sh p3_functions.py CASE
import os, sys, signal, threading, time, random, gc, tracemalloc, arcadedb_embedded as adb, pyarrow as pa
from common import *
CASE = sys.argv[1]
def mkdb(name, n):
    db = adb.create_database(fresh(name)); db.command("sql", "CREATE DOCUMENT TYPE T")
    import numpy as np
    db.insert_columns("T", {"n": np.arange(n, dtype=np.int64), "name": [f"r{i}" for i in range(n)]}, commit_every=50_000)
    return db
def in_thread(fn, timeout, label):
    box = {}
    def run():
        try: box["r"] = fn()
        except BaseException as e: box["e"] = e
    t = threading.Thread(target=run, daemon=True); t.start(); t.join(timeout)
    if t.is_alive():
        res(label, "FAIL", f"HANG: not finished after {timeout}s (deadlock)"); os._exit(0)
    return box
def msg(e): return f"{type(e).__name__}: {str(e)[:200]}".replace("\n", " ")

if CASE == "exc":
    db = mkdb("p3exc", 100)
    for label, exc in (("ValueError", ValueError("bad value")), ("SystemExit", SystemExit(3)), ("KeyboardInterrupt", KeyboardInterrupt()), ("ArcadeDBError", adb.ArcadeDBError("mine"))):
        def f(x, exc=exc): raise exc
        db.register_function("boom", f, replace=True)
        try:
            db.query("sql", "SELECT boom(n) AS v FROM T").to_list(); r = "no error"
        except BaseException as e: r = msg(e)
        ok = (isinstance(r, str) and "boom" in r and label in r) if r != "no error" else False
        usable = count(db, "T") == 100
        res(f"3.exc.{label}", "PASS" if ok and usable else "FAIL", f"{r} | names function and exception: {ok} | db usable: {usable}")
    db.register_function("bad_ret", lambda x: object(), replace=True)
    try: db.query("sql", "SELECT bad_ret(n) AS v FROM T").to_list(); r = "no error"
    except BaseException as e: r = msg(e)
    res("3.exc.unconvertible_return", "OBSERVED", r)
    db.register_function("dictret", lambda x: {"a": [1, 2, None], "b": {"c": 1.5}}, replace=True)
    try: r = repr(db.query("sql", "SELECT dictret(n) AS v FROM T LIMIT 1").first().get("v"))
    except BaseException as e: r = msg(e)
    res("3.ret.dict_roundtrip", "OBSERVED", r)
    db.close()

elif CASE == "sigint":
    db = mkdb("p3sig", 2_000_000); calls = [0]
    def f(x): calls[0] += 1; return x + 1
    db.register_function("f", f)
    random.seed(5); outs = []; bad = False
    for trial in range(6):
        calls[0] = 0; delay = random.uniform(0.2, 1.2)
        t = threading.Timer(delay, lambda: os.kill(os.getpid(), signal.SIGINT)); t0 = time.time(); t.start()
        try:
            db.query("sql", "SELECT sum(f(n)) AS s FROM T").first(); o = f"completed({calls[0]} calls, {time.time()-t0:.1f}s)"
            try: time.sleep(0.05)
            except KeyboardInterrupt: o += "+KI-late"
        except KeyboardInterrupt: o = f"KeyboardInterrupt@{time.time()-t0:.2f}s calls={calls[0]}"
        except BaseException as e: o = f"{msg(e)[:90]} @{time.time()-t0:.2f}s calls={calls[0]}"
        t.cancel()
        try: ok = count(db, "T") == 2_000_000
        except BaseException as e: ok = False; o += f" DB-UNUSABLE {msg(e)}"
        if not ok: bad = True
        outs.append(o)
    aborted = [o for o in outs if not o.startswith("completed")]
    res("3.sigint.query_aborts_db_usable", "FAIL" if bad or not aborted else "PASS", " | ".join(outs))
    res("3.sigint.KI_type_seen_by_caller", "OBSERVED", "caller sees: " + ("; ".join(sorted({o.split('@')[0].split(' ')[0] + ':' + o.split(':')[0][:30] for o in aborted}))))
    db.close()

elif CASE == "threads":
    N = 20_000; db = mkdb("p3thr", N); lock = threading.Lock(); calls = [0]
    def f(x):
        with lock: calls[0] += 1
        return x + 1
    db.register_function("f", f); want = sum(range(1, N + 1)); wrong = []; errs = []
    def worker():
        for _ in range(5):
            try:
                s = db.query("sql", "SELECT sum(f(n)) AS s FROM T").first().get("s")
                if s != want: wrong.append(s)
            except BaseException as e: errs.append(msg(e))
    ts = [threading.Thread(target=worker) for _ in range(8)]
    def go():
        for t in ts: t.start()
        for t in ts: t.join()
    box = in_thread(go, 180, "3.threads.8x")
    res("3.threads.8x_same_fn", "PASS" if not wrong and not errs and calls[0] == 8 * 5 * N else "FAIL", f"wrong={wrong[:3]} errors={errs[:2]} calls={calls[0]} expected={8*5*N}")
    db.close()

elif CASE == "reentrant":
    db = mkdb("p3re", 100)
    def q(x): return db.query("sql", "SELECT count(*) AS c FROM T").first().get("c")
    db.register_function("q", q)
    box = in_thread(lambda: db.query("sql", "SELECT q(n) AS v FROM T LIMIT 5").to_list(), 30, "3.reentrant.read")
    res("3.reentrant.read_query_in_fn", "PASS" if "r" in box and [r.get("v") for r in box["r"]] == [100] * 5 else "FAIL", repr(box.get("r") and [r.get("v") for r in box["r"]]) if "r" in box else msg(box["e"]))
    def w(x):
        db.command("sql", "INSERT INTO T SET n = -1"); return 1
    db.register_function("w", w)
    box = in_thread(lambda: db.query("sql", "SELECT w(n) AS v FROM T LIMIT 3").to_list(), 30, "3.reentrant.write")
    after = count(db, "T")
    res("3.reentrant.write_in_fn_during_select", "OBSERVED", (f"ok rows={len(box['r'])}" if "r" in box else msg(box["e"])) + f" | count after={after} (100 before)")
    depth = [0]
    def rec(x):
        depth[0] += 1
        if depth[0] > 20: return -1
        return db.query("sql", "SELECT rec(n) AS v FROM T LIMIT 1").first().get("v")
    db.register_function("rec", rec)
    box = in_thread(lambda: db.query("sql", "SELECT rec(n) AS v FROM T LIMIT 1").first(), 30, "3.reentrant.recursion")
    res("3.reentrant.recursive_sql", "OBSERVED", (f"ok depth={depth[0]}" if "r" in box else msg(box["e"]) + f" depth={depth[0]}"))
    # fn called from a non-main thread query which re-enters from another thread (cross-thread tx)
    db.close()

elif CASE == "leak":
    N = 100_000; db = mkdb("p3leak", N)
    db.register_function("f", lambda x: x + 1); db.register_function("g", lambda s: s + "x")
    tracemalloc.start(); rows = []
    for i in range(10):
        db.query("sql", "SELECT sum(f(n)) AS s FROM T").first(); db.query("sql", "SELECT count(g(name)) AS s FROM T").first()
        gc.collect(); cur, _ = tracemalloc.get_traced_memory(); rows.append((round(rss_mb()), round(cur / 1024)))
    res("3.leak.1M_calls_x2", "OBSERVED", f"(rss_mb, py_traced_KB) per 200k calls: {rows}")
    grow = rows[-1][0] - rows[2][0]; res("3.leak.rss_growth_runs3to10", "PASS" if grow < 25 else "FAIL", f"{grow} MB over 1.4M calls after warm-up; py traced {rows[2][1]} -> {rows[-1][1]} KB")
    db.close()

elif CASE == "twodb":
    d1 = mkdb("p3a", 10); d2 = mkdb("p3b", 10)
    d1.register_function("f", lambda x: ("db1", x))
    try: d2.register_function("f", lambda x: ("db2", x)); r = "second register accepted"
    except Exception as e: r = msg(e)
    res("3.twodb.same_name_other_db", "OBSERVED", r)
    try: v = d2.query("sql", "SELECT f(n) AS v FROM T LIMIT 1").first().get("v")
    except Exception as e: v = msg(e)
    res("3.twodb.function_visible_in_other_db", "OBSERVED", f"db2 calls db1's function: {v}")
    d2.register_function("f", lambda x: ("db2-replaced", x), replace=True)
    v1 = d1.query("sql", "SELECT f(n) AS v FROM T LIMIT 1").first().get("v")
    res("3.twodb.replace_steals_from_db1", "OBSERVED", f"db1 now gets {v1}")
    try: d1.unregister_function("f"); r = "db1.unregister ok"
    except Exception as e: r = msg(e)
    try: v = d2.query("sql", "SELECT f(n) AS v FROM T LIMIT 1").first().get("v")
    except Exception as e: v = msg(e)
    res("3.twodb.db1_unregister_kills_db2_fn", "OBSERVED", f"{r}; db2 then: {v}")
    d3 = d2.register_function("h", lambda x: x); d2.close()
    d1_ok = count(d1, "T") == 10
    try: d1.query("sql", "SELECT h(n) FROM T LIMIT 1").to_list(); r = "h still callable after db2.close (fail)"
    except Exception as e: r = "h gone after close: " + msg(e)[:90]
    res("3.twodb.close_removes_own_functions", "PASS" if "gone" in r else "FAIL", r)
    d1.close()

elif CASE == "race":
    N = 300_000; db = mkdb("p3race", N); db.register_function("f", lambda x: x + 1); outs = {}
    stop_msgs = []
    for trial in range(12):
        db.register_function("f", lambda x: x + 1, replace=True); box = {}
        def runq():
            try: db.query("sql", "SELECT sum(f(n)) AS s FROM T").first(); box["r"] = "completed"
            except BaseException as e: box["r"] = msg(e)[:110]
        t = threading.Thread(target=runq); t.start(); time.sleep(random.uniform(0.02, 0.3)); db.unregister_function("f"); t.join(60)
        if t.is_alive(): res("3.race.unregister_while_query", "FAIL", "HANG"); os._exit(0)
        outs[box["r"]] = outs.get(box["r"], 0) + 1
    res("3.race.unregister_while_query", "PASS" if all(k == "completed" or "unregistered" in k or "unknown" in k.lower() or "not found" in k.lower() for k in outs) else "OBSERVED", str(outs))
    # register new names while 4 threads resolve names in queries (documented as unsafe)
    db.register_function("f", lambda x: x + 1, replace=True); errs = {}; stop = threading.Event()
    def qloop():
        while not stop.is_set():
            try: db.query("sql", "SELECT sum(f(n)) AS s FROM T WHERE n < 2000").first()
            except BaseException as e: k = msg(e)[:100]; errs[k] = errs.get(k, 0) + 1
    ts = [threading.Thread(target=qloop) for _ in range(4)]
    for t in ts: t.start()
    for i in range(300): db.register_function(f"h{i}", lambda x: x)
    stop.set()
    for t in ts: t.join(60)
    alive = any(t.is_alive() for t in ts)
    res("3.race.register_while_4_threads_query", "FAIL" if alive else ("OBSERVED" if errs else "PASS"), f"hang={alive} errors={errs}")
    db.close()
