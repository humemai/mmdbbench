# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 4: record callbacks (PR #391). OV=pr391 ./run.sh p4_events.py CASE
import os, sys, threading, time, gc, tracemalloc, arcadedb_embedded as adb, pyarrow as pa, pandas as pd
from common import *
CASE = sys.argv[1]
def W(db, f):
    with db.transaction(): return f()
def msg(e): return f"{type(e).__name__}: {str(e)[:180]}".replace("\n", " ")
def mk(name=None, path=None):
    db = adb.create_database(fresh(name)) if name else adb.open_database(path)
    return db
def schema(db):
    db.command("sql", "CREATE DOCUMENT TYPE A"); db.command("sql", "CREATE DOCUMENT TYPE B"); db.command("sql", "CREATE VERTEX TYPE V")
    db.command("sql", "CREATE PROPERTY A.id LONG"); db.command("sql", "CREATE INDEX ON A (id) UNIQUE")
def in_thread(fn, timeout, label):
    box = {}
    def run():
        try: box["r"] = fn()
        except BaseException as e: box["e"] = e
    t = threading.Thread(target=run, daemon=True); t.start(); t.join(timeout)
    if t.is_alive(): res(label, "FAIL", f"HANG after {timeout}s"); os._exit(0)
    return box

if CASE == "exc":
    db = mk("p4exc"); schema(db)
    for ev in ("after_create", "before_create"):
        def cb(r, ev=ev): raise RuntimeError("cb-" + ev)
        h = db.on(ev, cb, "A")
        for how in ("tx_save", "sql_insert_in_tx"):
            c0 = count(db, "A"); err = None
            try:
                if how == "tx_save":
                    with db.transaction(): db.new_document("A").set("id", hash((ev, how)) % 10**9).save()
                elif how == "autocommit_save": db.new_document("A").set("id", hash((ev, how)) % 10**9).save()
                elif how == "sql_insert": db.command("sql", "INSERT INTO A SET id = ?", hash((ev, how)) % 10**9)
                else:
                    with db.transaction(): db.command("sql", "INSERT INTO A SET id = ?", hash((ev, how)) % 10**9)
            except BaseException as e: err = msg(e)
            c1 = count(db, "A")
            res(f"4.exc.{ev}.{how}", "OBSERVED", f"error surfaced: {err} | committed? count {c0}->{c1}")
        h.remove()
    # an exception in an after_update/after_delete callback and tx state afterwards
    h = db.on("after_update", lambda r: (_ for _ in ()).throw(RuntimeError("cb-upd")), "A")
    W(db, lambda: db.command("sql", "INSERT INTO A SET id = 9001"))
    try: W(db, lambda: db.command("sql", "UPDATE A SET z = 1 WHERE id = 9001")); r = "no error"
    except BaseException as e: r = msg(e)
    z = db.query("sql", "SELECT z FROM A WHERE id = 9001").first().get("z")
    res("4.exc.after_update.sql_update", "OBSERVED", f"{r} | z after = {z}")
    h.remove(); res("4.exc.db_usable_after", "PASS" if count(db, "A") >= 1 else "FAIL", f"count A={count(db,'A')}")
    db.close()

elif CASE == "bulk":   # which write paths fire the events, and what a veto does
    for veto in (False, True):
        db = mk("p4bulk"); schema(db); seen = []; lock = threading.Lock()
        def before(r):
            with lock: seen.append(r.get("id"))
            return not (veto and r.get("id") == 5)
        h = db.on("before_create", before, "A"); db.on("after_create", lambda r: None, "A")
        rows = [{"id": i} for i in range(20)]; tag = "veto5" if veto else "noveto"
        def paths():
            out = {}
            def run(label, fn):
                seen.clear(); W(db, lambda: db.command("sql", "DELETE FROM A"))
                try: fn(); err = ""
                except BaseException as e: err = " ERR " + msg(e)[:140]
                out[label] = f"callbacks={len(seen)} stored={count(db,'A')}{err}"
            run("insert_many(commit_every=10)", lambda: db.insert_many("A", rows, commit_every=10))
            run("insert_columns", lambda: db.insert_columns("A", {"id": list(range(20))}, commit_every=10))
            if hasattr(db, "insert_arrow"): run("insert_arrow", lambda: db.insert_arrow("A", pa.table({"id": list(range(20))}), batch_size=10))
            run("insert_dataframe", lambda: db.insert_dataframe("A", pd.DataFrame({"id": list(range(20))}), batch_size=10)) if hasattr(db, "insert_dataframe") else None
            def sv():
                for i in range(20): W(db, lambda: db.new_document("A").set("id", i).save())
            run("save() one tx per record", sv)
            def sv2():
                with db.transaction():
                    for i in range(20): db.new_document("A").set("id", i).save()
            run("save() in one tx", sv2)
            def sqli():
                for i in range(20): W(db, lambda: db.command("sql", "INSERT INTO A SET id = ?", i))
            run("SQL INSERT one tx per record", sqli)
            def asyn():
                a = db.async_executor()
                for i in range(20): a.create_record(db.new_document("A").set("id", i))
                a.wait_completion()
            run("async create_record", asyn)
            run("insert_many(parallel=True)", lambda: db.insert_many("A", rows, commit_every=10, parallel=True))
            return out
        out = paths()
        for k, v in out.items(): res(f"4.bulk.{tag}.{k}", "OBSERVED", v)
        db.close()
    db = mk("p4bulkv"); schema(db); seen = []
    db.on("before_create", lambda r: seen.append(1) or True, "V")
    try:
        with db.graph_batch() as gb: gb.create_vertices("V", [{"i": i} for i in range(20)])
    except BaseException as e: res("4.bulk.graph_batch_vertices", "OBSERVED", msg(e))
    res("4.bulk.graph_batch_vertices", "OBSERVED", f"callbacks={len(seen)} stored={count(db,'V')}")
    db.close()

elif CASE == "reentrant":
    db = mk("p4re"); schema(db)
    # different type
    h = db.on("after_create", lambda r: db.new_document("B").set("from", r.get("id")).save(), "A")
    box = in_thread(lambda: W(db, lambda: db.new_document("A").set("id", 1).save()), 30, "4.reentrant.other_type")
    res("4.reentrant.after_create_writes_other_type", "OBSERVED", (msg(box["e"]) if "e" in box else "ok") + f" | A={count(db,'A')} B={count(db,'B')}")
    h.remove()
    # same type, guarded depth
    depth = [0]
    def rec(r):
        depth[0] += 1
        if depth[0] < 5: db.new_document("B").set("n", depth[0]).save()
    h = db.on("after_create", rec, "B")
    box = in_thread(lambda: W(db, lambda: db.new_document("B").set("n", 0).save()), 30, "4.reentrant.same_type")
    res("4.reentrant.after_create_writes_same_type_depth5", "OBSERVED", (msg(box["e"]) if "e" in box else "ok") + f" | B={count(db,'B')} callbacks={depth[0]}")
    h.remove()
    # before_create writes another record in the same tx
    h = db.on("before_create", lambda r: db.new_document("B").set("pre", 1).save() or True, "A")
    nb0 = count(db, "B")
    box = in_thread(lambda: W(db, lambda: db.new_document("A").set("id", 2).save()), 30, "4.reentrant.before_writes")
    res("4.reentrant.before_create_writes", "OBSERVED", (msg(box["e"]) if "e" in box else "ok") + f" | A={count(db,'A')} B={count(db,'B')} (B before {nb0})")
    h.remove()
    # callback queries the database, and updates the very record
    h = db.on("after_create", lambda r: db.query("sql", "SELECT count(*) AS c FROM A").first().get("c"), "A")
    box = in_thread(lambda: W(db, lambda: db.new_document("A").set("id", 3).save()), 30, "4.reentrant.cb_query")
    res("4.reentrant.after_create_queries", "OBSERVED", msg(box["e"]) if "e" in box else "ok")
    db.close()

elif CASE == "async":
    db = mk("p4async"); schema(db); names = {}; lock = threading.Lock(); errs = []
    def cb(r):
        with lock: names[threading.current_thread().name] = names.get(threading.current_thread().name, 0) + 1
    db.on("after_create", cb, "B")
    a = db.async_executor(); a.on_error(lambda e: errs.append(msg(e)))
    for i in range(2000): a.create_record(db.new_document("B").set("i", i))
    a.wait_completion()
    res("4.async.after_create_from_executor_threads", "PASS" if count(db, "B") == 2000 and sum(names.values()) == 2000 else "FAIL", f"stored={count(db,'B')} callbacks={sum(names.values())} threads={sorted(names)[:6]} errors={errs[:2]}")
    # exception in callback on async path
    W(db, lambda: db.command("sql", "DELETE FROM B")); hs = db.on("after_create", lambda r: (_ for _ in ()).throw(RuntimeError("async-cb")) if r.get("i") == 7 else None, "B")
    errs.clear(); got = []
    for i in range(20): a.create_record(db.new_document("B").set("i", i), error_callback=lambda e: got.append(msg(e)[:100]))
    box = in_thread(lambda: a.wait_completion(), 60, "4.async.exc")
    res("4.async.exception_in_callback", "OBSERVED", f"wait err={msg(box['e']) if 'e' in box else None} | stored={count(db,'B')}/20 | error_callback={got[:2]} on_error={errs[:2]}")
    db.close()

elif CASE == "close":
    db = mk("p4close"); schema(db); path = db.get_database_path() if hasattr(db, "get_database_path") else fresh("p4close") if False else None
    hits = [0]; h = db.on("after_create", lambda r: hits.__setitem__(0, hits[0] + 1), "A"); hall = db.on("after_create", lambda r: hits.__setitem__(0, hits[0] + 1))
    W(db, lambda: db.new_document("A").set("id", 1).save()); before = hits[0]
    p = os.path.join(SCRATCH, "p4close"); db.close()
    res("4.close.handle_active_flag_after_close", "OBSERVED", f"h.active={h.active} (listener removed by close? see next)")
    db2 = adb.open_database(p)
    W(db2, lambda: db2.new_document("A").set("id", 2).save())
    res("4.close.no_callback_after_reopen", "PASS" if hits[0] == before else "FAIL", f"hits before close {before}, after reopen+insert {hits[0]}")
    try: h.remove(); r = "remove() after close: ok"
    except BaseException as e: r = "remove() after close: " + msg(e)
    res("4.close.remove_after_close", "OBSERVED", r)
    # same Database object closed and a callback fires from a leftover result? n/a. Drop with live handle:
    h2 = db2.on("after_create", lambda r: None, "A")
    try: db2.drop(); r = "drop with live handle ok"
    except BaseException as e: r = msg(e)
    res("4.close.drop_with_live_handle", "OBSERVED", r)

elif CASE == "leak":
    db = mk("p4leak"); schema(db); tracemalloc.start(); rows = []
    for k in range(10):
        for i in range(1000):
            h = db.on("after_create", lambda r: None, "A"); h2 = db.on("before_update", lambda r: True); h.remove(); h2.remove()
        gc.collect(); cur, _ = tracemalloc.get_traced_memory(); rows.append((round(rss_mb()), round(cur / 1024)))
    pro = sum(1 for o in gc.get_objects() if type(o).__name__ in ("_PythonListener", "_PythonFunction"))
    listeners = None
    try: listeners = int(str(db.get_java_database().getEvents()).count("PythonRecordEvents"))
    except Exception: pass
    W(db, lambda: db.new_document("A").set("id", 1).save())
    res("4.leak.10k_register_remove", "PASS" if rows[-1][0] - rows[2][0] < 25 else "FAIL", f"(rss_mb, py_KB) per 1k cycles: {rows} | live proxy objects in gc: {pro}")
    # per-type events of a dropped and recreated type
    db.close()
