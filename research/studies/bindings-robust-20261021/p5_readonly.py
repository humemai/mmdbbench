# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 5: read-only open (PR #391) and isolation levels. Modes (run via OV=pr391 ./run.sh p5_readonly.py MODE):
#   inproc        refusals of writes, reads work
#   writer PATH   (child) creates PATH, inserts 1000, prints READY, then obeys stdin lines: add N | close
#   reader PATH   (child) read-only opens PATH, prints count; reads commands: count | quit
#   iso           REPEATABLE_READ vs READ_COMMITTED under a concurrent writer thread (Java API; the bindings expose no isolation argument)
#   orch          parent (plain python): drives writer + reader processes (2 JVMs of 256m at once, the one necessary exception to one-JVM-at-a-time)
#   killed        read-only open of a database whose writer was killed -9 mid-ingest
import os, sys, subprocess, threading, time, signal
from common import *
MODE = sys.argv[1]
def msg(e): return f"{type(e).__name__}: {str(e)[:200]}".replace("\n", " ")
if MODE == "inproc":
    import arcadedb_embedded as adb
    db = adb.create_database(fresh("p5in")); db.command("sql", "CREATE DOCUMENT TYPE A"); db.command("sql", "CREATE VERTEX TYPE V")
    with db.transaction():
        for i in range(10): db.command("sql", "INSERT INTO A SET id = ?", i)
    db.close(); ro = adb.open_database(os.path.join(SCRATCH, "p5in"), read_only=True)
    res("5.inproc.is_read_only", "PASS" if ro.is_read_only() else "FAIL", f"{ro.is_read_only()}")
    res("5.inproc.reads", "PASS" if count(ro, "A") == 10 else "FAIL", f"count={count(ro,'A')}")
    ops = {"sql_insert": lambda: ro.command("sql", "INSERT INTO A SET id = 99"), "create_type": lambda: ro.command("sql", "CREATE DOCUMENT TYPE Z"),
           "begin": lambda: ro.begin(), "with_transaction": lambda: ro.transaction().__enter__(), "new_document.save": lambda: ro.new_document("A").set("id", 1).save(),
           "insert_many": lambda: ro.insert_many("A", [{"id": 1}]), "insert_columns": lambda: ro.insert_columns("A", {"id": [1]}),
           "update": lambda: ro.command("sql", "UPDATE A SET z = 1"), "delete": lambda: ro.command("sql", "DELETE FROM A"),
           "graph_batch": lambda: ro.graph_batch().create_vertices("V", [{"i": 1}]), "register_function": lambda: ro.register_function("zz", lambda: 1),
           "on_event": lambda: ro.on("after_create", lambda r: None, "A"), "drop": lambda: ro.drop()}
    if hasattr(ro, "insert_arrow"):
        import pyarrow as pa; ops["insert_arrow"] = lambda: ro.insert_arrow("A", pa.table({"id": [1]}))
    for k, fn in ops.items():
        try: fn(); r, st = "NOT REFUSED", "FAIL" if k not in ("register_function", "on_event") else "OBSERVED"
        except BaseException as e: r, st = msg(e), "PASS" if isinstance(e, adb.ArcadeDBError) else "FAIL"
        try:
            if ro._java_db.isTransactionActive(): ro._java_db.rollbackAllNested()
        except Exception: pass
        res(f"5.inproc.refuse.{k}", st, r)
    res("5.inproc.count_unchanged", "PASS" if count(ro, "A") == 10 else "FAIL", f"count={count(ro,'A')}")
    try: ro.close(); res("5.inproc.close", "PASS", "closed")
    except BaseException as e: res("5.inproc.close", "FAIL", msg(e))
    db = adb.open_database(os.path.join(SCRATCH, "p5in")); res("5.inproc.reopen_rw_intact", "PASS" if count(db, "A") == 10 and db.query("sql", "SELECT count(*) AS c FROM schema:types WHERE name = 'Z'").first().get("c") == 0 else "FAIL", f"A={count(db,'A')}"); db.close()
elif MODE == "writer":
    import arcadedb_embedded as adb
    db = adb.create_database(sys.argv[2]); db.command("sql", "CREATE DOCUMENT TYPE A"); db.insert_columns("A", {"id": list(range(1000))})
    print("\nREADY", flush=True)
    for line in sys.stdin:
        cmd = line.split()
        if cmd[0] == "add": n = int(cmd[1]); c = count(db, "A"); db.insert_columns("A", {"id": list(range(c, c + n))}); print(f"\nADDED total={count(db,'A')}", flush=True)
        elif cmd[0] == "close": db.close(); print("\nCLOSED", flush=True)
        elif cmd[0] == "quit": break
    os._exit(0)
elif MODE == "reader":
    import arcadedb_embedded as adb
    try: db = adb.open_database(sys.argv[2], read_only=True); print(f"\nOPENED count={count(db,'A')}", flush=True)
    except BaseException as e: print("\nOPEN-FAILED " + msg(e), flush=True); os._exit(0)
    for line in sys.stdin:
        cmd = line.split()
        if cmd[0] == "count":
            try: print(f"\nCOUNT {count(db,'A')}", flush=True)
            except BaseException as e: print("\nCOUNT-FAILED " + msg(e), flush=True)
        elif cmd[0] == "reopen": db.close(); db = adb.open_database(sys.argv[2], read_only=True); print(f"\nOPENED count={count(db,'A')}", flush=True)
        elif cmd[0] == "closeit": db.close(); print("\nCLOSEDRO", flush=True)
        elif cmd[0] == "quit": break
    os._exit(0)
elif MODE == "orch":
    path = fresh("p5two"); env = dict(os.environ, ARCADEDB_JVM_ARGS="-Xmx256m")
    def spawn(*a): return subprocess.Popen([os.path.join(HERE, "run.sh"), "p5_readonly.py", *a], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    def expect(p, key, timeout=90):
        end = time.time() + timeout;
        while time.time() < end:
            l = p.stdout.readline()
            if not l: return "EOF"
            for key_ in l.split("\n"):
                if key_.startswith(key): return key_
        return "TIMEOUT"
    def tell(p, s): p.stdin.write(s + "\n"); p.stdin.flush()
    w = spawn("writer", path); print(expect(w, "READY"))
    r = spawn("reader", path); o = expect(r, ("OPENED" if True else "")) if False else None
    lines = []; end = time.time() + 90
    first = ""
    while time.time() < end:
        l = r.stdout.readline()
        if "OPENED" in l or "OPEN-FAILED" in l: first = l[l.index("OPEN"):].strip(); break
        if not l: first = "EOF"; break
    res("5.two_process.open_ro_while_writer_open", "OBSERVED", first)
    if first.startswith("OPENED"):
        tell(w, "add 500"); expect(w, "ADDED"); tell(r, "count"); c1 = expect(r, "COUNT").strip()
        res("5.two_process.reader_sees_writer_commit_without_reopen", "OBSERVED", f"writer total 1500; reader says: {c1}")
        tell(r, "reopen"); c2 = expect(r, "OPENED").strip()
        res("5.two_process.reader_after_reopen", "OBSERVED", f"reader says: {c2} (writer still open)")
        tell(w, "close"); expect(w, "CLOSED"); tell(r, "count"); c3 = expect(r, "COUNT").strip()
        res("5.two_process.reader_after_writer_closed", "OBSERVED", c3)
    tell(w, "quit"); tell(r, "quit")
    for p in (w, r):
        try: p.wait(30)
        except Exception: p.kill()
    # reverse: a read-only reader first, then a read-write open of the same path from the other process
    r = spawn("reader", path); first = ""; end = time.time() + 90
    while time.time() < end:
        l = r.stdout.readline()
        if "OPENED" in l or "OPEN-FAILED" in l: first = l[l.index("OPEN"):].strip(); break
        if not l: first = "EOF"; break
    w2 = spawn("rw", path); o2 = ""; end = time.time() + 90
    while time.time() < end:
        l = w2.stdout.readline()
        if "RWOPENED" in l or "RW-FAILED" in l: o2 = l[l.index("RW"):].strip(); break
        if not l: o2 = "EOF"; break
    res("5.two_process.rw_open_while_ro_reader_open", "OBSERVED", f"reader: {first}; read-write open by a second process: {o2}")
    for p in (r, w2):
        try: tell(p, "quit"); p.wait(30)
        except Exception: p.kill()
elif MODE == "rw2":
    import arcadedb_embedded as adb
    try: db = adb.open_database(sys.argv[2]); print(f"\nRWOPENED count={count(db,'A')}", flush=True)
    except BaseException as e: print("\nRW-FAILED " + msg(e), flush=True); os._exit(0)
    for line in sys.stdin:
        cmd = line.split()
        if cmd[0] == "add": n = int(cmd[1]); c = count(db, "A"); db.insert_columns("A", {"id": list(range(c, c + n))}); print(f"\nADDED total={count(db,'A')}", flush=True)
        elif cmd[0] == "close": db.close(); print("\nCLOSED", flush=True)
        elif cmd[0] == "quit":
            try: db.close()
            except BaseException: pass
            break
    os._exit(0)
elif MODE == "orch2":
    path = fresh("p5two2"); env = dict(os.environ, ARCADEDB_JVM_ARGS="-Xmx256m")
    def spawn(*a): return subprocess.Popen([os.path.join(HERE, "run.sh"), "p5_readonly.py", *a], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    def expect(p, keys, timeout=90):
        end = time.time() + timeout
        while time.time() < end:
            l = p.stdout.readline()
            if not l: return "EOF"
            for part in l.split("\n"):
                if part.startswith(keys): return part.strip()
        return "TIMEOUT"
    def tell(p, s_): p.stdin.write(s_ + "\n"); p.stdin.flush()
    w = spawn("writer", path); expect(w, "READY"); tell(w, "close"); expect(w, "CLOSED")          # clean database, writer process alive but closed
    r = spawn("reader", path); o1 = expect(r, ("OPENED", "OPEN-FAILED"))
    res("5.two_process.ro_open_after_clean_close", "PASS" if o1.startswith("OPENED count=1000") else "FAIL", o1)
    w2 = spawn("rw2", path); o2 = expect(w2, ("RWOPENED", "RW-FAILED"))
    res("5.two_process.rw_open_while_ro_reader_open_clean_db", "OBSERVED", o2)
    if o2.startswith("RWOPENED"):
        tell(w2, "add 500"); a = expect(w2, "ADDED"); tell(r, "count"); c1 = expect(r, ("COUNT", "COUNT-FAILED"))
        res("5.two_process.ro_reader_vs_concurrent_rw_writer", "OBSERVED", f"writer {a}; the open read-only reader says: {c1}")
        tell(w2, "close"); expect(w2, "CLOSED"); tell(r, "count"); c2 = expect(r, ("COUNT", "COUNT-FAILED"))
        res("5.two_process.ro_reader_after_writer_clean_close", "OBSERVED", c2)
        tell(r, "reopen"); c3 = expect(r, ("OPENED", "OPEN-FAILED", "COUNT"))
        res("5.two_process.ro_reader_after_reopen", "OBSERVED", c3)
    w3 = spawn("rw2", path); o3 = expect(w3, ("RWOPENED", "RW-FAILED")); w4 = spawn("rw2", path); o4 = expect(w4, ("RWOPENED", "RW-FAILED"))
    res("5.two_process.second_rw_open_while_rw_open", "OBSERVED", f"first: {o3}; second: {o4}")
    tell(w3, "add 10"); a3 = expect(w3, ("ADDED",)); tell(w4, "add 10"); a4 = expect(w4, ("ADDED",))
    res("5.two_process.two_rw_writers_interleaved", "OBSERVED", f"w3 {a3}; w4 {a4}")
    for p in (w, r, w2, w3, w4):
        try: tell(p, "quit"); p.wait(20)
        except Exception: p.kill()
elif MODE == "orch3":
    path = fresh("p5two3"); env = dict(os.environ, ARCADEDB_JVM_ARGS="-Xmx256m")
    def spawn(*a): return subprocess.Popen([os.path.join(HERE, "run.sh"), "p5_readonly.py", *a], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    def expect(p, keys, timeout=90):
        end = time.time() + timeout
        while time.time() < end:
            l = p.stdout.readline()
            if not l: return "EOF"
            for part in l.split("\n"):
                if part.startswith(keys): return part.strip()
        return "TIMEOUT"
    def tell(p, s_): p.stdin.write(s_ + "\n"); p.stdin.flush()
    w = spawn("writer", path); expect(w, "READY"); tell(w, "close"); print(expect(w, "CLOSED")); tell(w, "quit")
    r = spawn("reader", path); print(expect(r, ("OPENED", "OPEN-FAILED")))
    w2 = spawn("rw2", path); print(expect(w2, ("RWOPENED", "RW-FAILED"))); tell(w2, "add 500"); print(expect(w2, "ADDED")); tell(w2, "close"); c = expect(w2, "CLOSED"); print(c)
    tell(r, "count"); c1 = expect(r, ("COUNT",)); tell(r, "reopen"); c2 = expect(r, ("OPENED", "OPEN-FAILED"))
    r2 = spawn("reader", path); c3 = expect(r2, ("OPENED", "OPEN-FAILED"))
    res("5.two_process.long_lived_ro_reader_staleness", "OBSERVED", f"writer committed 1000 -> 1500 and closed cleanly ({c}); the long-lived read-only process: count {c1}; after its own close+reopen: {c2}; a brand new read-only process: {c3}")
    for p in (r, r2, w2):
        try: tell(p, "quit"); p.wait(20)
        except Exception: p.kill()
elif MODE == "orch4":
    env = dict(os.environ, ARCADEDB_JVM_ARGS="-Xmx256m")
    def spawn(*a): return subprocess.Popen([os.path.join(HERE, "run.sh"), "p5_readonly.py", *a], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    def expect(p, keys, timeout=90):
        end = time.time() + timeout
        while time.time() < end:
            l = p.stdout.readline()
            if not l: return "EOF"
            for part in l.split("\n"):
                if part.startswith(keys): return part.strip()
        return "TIMEOUT"
    def tell(p, s_): p.stdin.write(s_ + "\n"); p.stdin.flush()
    def stop(p):
        try: tell(p, "quit"); p.wait(20)
        except Exception: p.kill()
    for variant in ("no_reader", "ro_reader_alive", "ro_reader_closed_cleanly_first", "ro_reader_closed_after_write"):
        path = fresh("p5two4_" + variant)
        w = spawn("writer", path); expect(w, "READY"); tell(w, "close"); expect(w, "CLOSED"); stop(w)
        r = None
        if variant != "no_reader":
            r = spawn("reader", path); o = expect(r, ("OPENED", "OPEN-FAILED"))
            if variant == "ro_reader_closed_cleanly_first": tell(r, "closeit"); stop(r); r = None
        w2 = spawn("rw2", path); expect(w2, ("RWOPENED", "RW-FAILED")); tell(w2, "add 500"); a = expect(w2, "ADDED"); tell(w2, "close"); c = expect(w2, "CLOSED"); stop(w2)
        if variant == "ro_reader_closed_after_write": tell(r, "closeit"); print(expect(r, "CLOSEDRO"), flush=True)
        r4 = spawn("reader", path); ro_first = expect(r4, ("OPENED", "OPEN-FAILED")); stop(r4)
        w3 = spawn("rw2", path); fin = expect(w3, ("RWOPENED", "RW-FAILED")); stop(w3)
        if r: stop(r)
        r3 = spawn("reader", path); ro_fresh = expect(r3, ("OPENED", "OPEN-FAILED")); stop(r3)
        res(f"5.two_process.durability.{variant}", "PASS" if fin == "RWOPENED count=1500" and ro_fresh == "OPENED count=1500" and ro_first == "OPENED count=1500" else "FAIL", f"writer 1000 -> {a}, close: {c}; a fresh read-write open says: {fin}; a fresh READ-ONLY open BEFORE any rw reopen said: {ro_first}; after it: {ro_fresh}")
elif MODE == "inspect":
    import arcadedb_embedded as adb
    db = adb.open_database(sys.argv[2]); c = count(db, "A"); scan = len(db.query("sql", "SELECT id FROM A").to_list()); mx = db.query("sql", "SELECT max(id) AS m FROM A").first().get("m"); ok, txt = check(db)
    print(f"\nINSPECT count(*)={c} scan_rows={scan} max_id={mx} check={txt}", flush=True); db.close(); os._exit(0)
elif MODE == "orch5":
    import hashlib, glob
    env = dict(os.environ, ARCADEDB_JVM_ARGS="-Xmx256m")
    def spawn(*a): return subprocess.Popen([os.path.join(HERE, "run.sh"), "p5_readonly.py", *a], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    def expect(p, keys, timeout=90):
        end = time.time() + timeout
        while time.time() < end:
            l = p.stdout.readline()
            if not l: return "EOF"
            for part in l.split("\n"):
                if part.startswith(keys): return part.strip()
        return "TIMEOUT"
    def tell(p, s_): p.stdin.write(s_ + "\n"); p.stdin.flush()
    def stop(p):
        try: tell(p, "quit"); p.wait(20)
        except Exception: p.kill()
    def snap(path): return {os.path.basename(f): (os.path.getsize(f), hashlib.md5(open(f, "rb").read()).hexdigest()[:8]) for f in sorted(glob.glob(path + "/*")) if os.path.isfile(f)}
    path = fresh("p5two5")
    w = spawn("writer", path); expect(w, "READY"); tell(w, "close"); expect(w, "CLOSED"); stop(w)
    r = spawn("reader", path); print(expect(r, ("OPENED", "OPEN-FAILED")))
    w2 = spawn("rw2", path); expect(w2, ("RWOPENED", "RW-FAILED")); tell(w2, "add 500"); expect(w2, "ADDED"); tell(w2, "close"); expect(w2, "CLOSED"); stop(w2)
    before = snap(path); tell(r, "closeit"); expect(r, "CLOSEDRO"); after = snap(path); stop(r)
    changed = {k: (before.get(k), after.get(k)) for k in set(before) | set(after) if before.get(k) != after.get(k)}
    p = subprocess.run([os.path.join(HERE, "run.sh"), "p5_readonly.py", "inspect", path], capture_output=True, text=True, env=env, timeout=120)
    ins = [l for l in p.stdout.split("\n") if "INSPECT" in l]
    res("5.two_process.ro_close_after_foreign_commit", "FAIL" if changed else "PASS", f"files changed by the read-only process's close(): {changed}; a read-write open then reports: {ins[0][ins[0].index('INSPECT'):] if ins else p.stdout[-200:]}")
elif MODE == "iso":
    import arcadedb_embedded as adb, jpype
    db = adb.create_database(fresh("p5iso")); db.command("sql", "CREATE DOCUMENT TYPE A"); db.command("sql", "CREATE PROPERTY A.id LONG"); db.command("sql", "CREATE INDEX ON A (id) UNIQUE")
    with db.transaction():
        for i in range(100): db.command("sql", "INSERT INTO A SET id = ?, v = 0", i)
    L = jpype.JClass("com.arcadedb.database.Database$TRANSACTION_ISOLATION_LEVEL")
    jdb = db._java_db
    for level in ("READ_COMMITTED", "REPEATABLE_READ"):
        out = {}
        go, done = threading.Event(), threading.Event()
        def writer():
            go.wait();
            with db.transaction():
                for i in range(100, 150): db.command("sql", "INSERT INTO A SET id = ?, v = 0", i)
                db.command("sql", "UPDATE A SET v = 1 WHERE id = 5")
                db.command("sql", "DELETE FROM A WHERE id = 6")
            done.set()
        t = threading.Thread(target=writer); t.start()
        jdb.begin(getattr(L, level))
        try:
            out["count1"] = count(db, "A"); out["v5_1"] = db.query("sql", "SELECT v FROM A WHERE id = 5").first().get("v"); out["has6_1"] = db.query("sql", "SELECT count(*) AS c FROM A WHERE id = 6").first().get("c")
            go.set(); done.wait(30)
            out["count2"] = count(db, "A"); out["v5_2"] = db.query("sql", "SELECT v FROM A WHERE id = 5").first().get("v"); out["has6_2"] = db.query("sql", "SELECT count(*) AS c FROM A WHERE id = 6").first().get("c")
            out["idx_lookup_new"] = db.query("sql", "SELECT count(*) AS c FROM A WHERE id = 120").first().get("c")
        except BaseException as e: out["error"] = msg(e)
        finally:
            try: jdb.rollback()
            except Exception: pass
        t.join()
        stable = out.get("count1") == out.get("count2") and out.get("v5_1") == out.get("v5_2") and out.get("has6_1") == out.get("has6_2")
        res(f"5.iso.{level}", "OBSERVED", f"{out} | reads stable inside tx: {stable}")
        with db.transaction():
            db.command("sql", "DELETE FROM A WHERE id >= 100"); db.command("sql", "UPDATE A SET v = 0")
            db.command("sql", "INSERT INTO A SET id = 6, v = 0") if db.query("sql", "SELECT count(*) AS c FROM A WHERE id = 6").first().get("c") == 0 else None
    db.close()
elif MODE == "rw":
    import arcadedb_embedded as adb
    try: db = adb.open_database(sys.argv[2]); print(f"\nRWOPENED count={count(db,'A')}", flush=True)
    except BaseException as e: print("\nRW-FAILED " + msg(e), flush=True); os._exit(0)
    for line in sys.stdin: break
    os._exit(0)
elif MODE in ("rocheck", "rwcheck"):
    import arcadedb_embedded as adb
    try:
        db = adb.open_database(sys.argv[2], read_only=(MODE == "rocheck")); c = count(db, "T"); ok, txt = check(db)
        print(f"\nOUT {MODE} count={c} check={txt}", flush=True)
    except BaseException as e: print(f"\nOUT {MODE} FAILED {msg(e)}", flush=True)
    os._exit(0)
elif MODE == "killed":
    import random; random.seed(9)
    def child(*a): return subprocess.run([os.path.join(HERE, "run.sh"), "p5_readonly.py", *a], capture_output=True, text=True, timeout=180)
    for trial in range(4):
        api = ["many", "columns", "many", "columns"][trial]; path = fresh(f"p5k{trial}")
        p = subprocess.Popen([os.path.join(HERE, "run.sh"), "ingest_child.py", "ingest", path, api, "5000", "1500000", "raw"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for l in p.stdout:
            if "START" in l: break
        time.sleep(random.uniform(1.0, 3.0)); os.kill(int(open(path + ".pid").read()), signal.SIGKILL); p.wait()
        outs = []
        for m in ("rocheck", "rwcheck", "rocheck"):
            o = [x for x in child(m, path).stdout.split("\n") if x.startswith("OUT")]
            outs.append(o[0][4:] if o else "no output")
        ok = len({x.split(" ")[1] for x in outs if "FAILED" not in x}) == 1
        res(f"5.killed.ro_vs_rw_open.{api}.{trial}", "OBSERVED", " || ".join(outs))
        import shutil; shutil.rmtree(path, ignore_errors=True)
