"""Worker functions and the child entry points of probe 4. Run as `python p4_worker.py MODE ARGS` for the single-process modes."""
import json, os, signal, sys, time
from common import *

def own(path):
    db = create(path); schema_item(db)
    with db.transaction():
        for k in range(2000): insert_item(db, k, f"p{k}")
    n = scalar(db, "SELECT count(*) AS c FROM Item"); db.close()
    db = open_db(path); n2 = scalar(db, "SELECT count(*) AS c FROM Item"); chk = str(check_database(db))[:150]; db.close()
    return dict(pid=os.getpid(), count=n, reopened=n2, ok=(n == n2 == 2000), runtime=runtime_name(), check=chk)

_DB = None
def inherited_count():
    return scalar(_DB, "SELECT count(*) AS c FROM Item")

def cr(**kw): L("CHILDRESULT " + json.dumps(kw, default=str), flush=True)

def poll_exit(pid, limit):
    t0 = time.time()
    while time.time() - t0 < limit:
        p, status = os.waitpid(pid, os.WNOHANG)
        if p: return status
        time.sleep(0.05)
    return None

def describe(status):
    if status is None: return "hang"
    if os.WIFSIGNALED(status): return f"killed by signal {os.WTERMSIG(status)}"
    return f"exit {os.WEXITSTATUS(status)}"

def main(mode, args):
    global _DB
    if mode == "holder":
        path = args[0]; db = create(path); schema_item(db)
        with db.transaction():
            for k in range(100): insert_item(db, k, f"h{k}")
        L("READY", flush=True); nxt = 100
        for line in sys.stdin:
            if line.strip() == "write":
                with db.transaction():
                    for k in range(nxt, nxt + 10): insert_item(db, k, f"h{k}")
                nxt += 10; L(f"WROTE {nxt}", flush=True)
            elif line.strip() == "quit": break
        n = scalar(db, "SELECT count(*) AS c FROM Item"); db.close()
        cr(mode=mode, count=n, expected=nxt, ok=(n == nxt), runtime=runtime_name())
    elif mode == "intruder":
        path, how = args
        out = dict(mode=mode, how=how, opened=False)
        try:
            db = create(path) if how == "create" else open_db(path, read_only=(how == "ro"))
            out["opened"] = True; out["count_seen"] = scalar(db, "SELECT count(*) AS c FROM Item")
            if how == "rw":
                try:
                    with db.transaction(): insert_item(db, 10**6, "intruder")
                    out["wrote"] = True
                except Exception as e: out["write_error"] = exc_summary(e)
            db.close()
        except BaseException as e:
            out["error"] = exc_summary(e)
        cr(**out)
    elif mode == "spawn_pool":
        import multiprocessing
        with multiprocessing.get_context("spawn").Pool(4) as pool:
            res = pool.map(own, [f"{args[0]}/spawn{i}" for i in range(4)])
        cr(mode=mode, ok=all(r["ok"] for r in res), procs=res, parent_runtime_started=runtime_started())
    elif mode == "fork_after":
        variant, path = args[0], args[1]
        db = create(path); schema_item(db); _DB = db
        with db.transaction():
            for k in range(100): insert_item(db, k, f"f{k}")
        assert runtime_started(); rt = runtime_name()
        if variant == "mp_fork_process":
            import multiprocessing
            ctx = multiprocessing.get_context("fork"); rc_, wc_ = ctx.Pipe(False)
            def tgt(conn):
                try: conn.send(f"CHILD_OK count={inherited_count()}")
                except BaseException as e: conn.send("CHILD_EXC " + exc_summary(e))
            pr = ctx.Process(target=tgt, args=(wc_,)); pr.start(); pr.join(60)
            if pr.is_alive(): pr.kill(); pr.join(); status_txt = "hang"   # our own child
            else: status_txt = f"exit {pr.exitcode}"
            child_msg = rc_.recv() if rc_.poll(0.1) else ""
        else:
            r, w = os.pipe(); os.set_blocking(r, False); pid = os.fork()
            if pid == 0:
                try:
                    if variant == "inherited_handle": os.write(w, f"CHILD_OK count={inherited_count()}".encode())
                    elif variant == "new_database":
                        d2 = create(path + "-child"); schema_item(d2); os.write(w, f"CHILD_OK created count={scalar(d2, 'SELECT count(*) AS c FROM Item')}".encode())
                    else: os.write(w, b"CHILD_OK pure python only")
                except BaseException as e: os.write(w, ("CHILD_EXC " + exc_summary(e)).encode())
                finally: os._exit(0)
            status = poll_exit(pid, 60)
            if status is None:
                os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0)   # the child this probe forked
            status_txt = describe(status)
            try: child_msg = os.read(r, 4096).decode()
            except BlockingIOError: child_msg = ""
        try:
            with db.transaction(): insert_item(db, 100, "parent-after")
            n = scalar(db, "SELECT count(*) AS c FROM Item"); db.close()
            d3 = open_db(path); n2 = scalar(d3, "SELECT count(*) AS c FROM Item"); chk = str(check_database(d3))[:150]; d3.close()
            parent_ok = (n == 101 and n2 == 101)
        except BaseException as e:
            parent_ok = False; n = n2 = None; chk = exc_summary(e)
        cr(mode=mode, variant=variant, child_status=status_txt, child_message=child_msg, parent_ok=parent_ok, parent_count=n, reopened=n2, check=chk, runtime=rt)
    elif mode == "fork_before":
        variant, base = args
        pre = runtime_started(); dirs = [f"{base}/c{i}" for i in range(3)]; res = []
        os.makedirs(base, exist_ok=True)
        if variant == "mp_fork_pool":
            import multiprocessing
            with multiprocessing.get_context("fork").Pool(3) as pool:
                r = pool.map_async(own, dirs)
                try: res = r.get(timeout=180)
                except BaseException as e: res = [dict(ok=False, error=exc_summary(e))]
        else:
            kids = []
            for dd in dirs:
                rr, ww = os.pipe(); os.set_blocking(rr, False); pid = os.fork()
                if pid == 0:
                    try: os.write(ww, json.dumps(own(dd), default=str).encode())
                    except BaseException as e: os.write(ww, json.dumps(dict(ok=False, error=exc_summary(e))).encode())
                    finally: os._exit(0)
                kids.append((pid, rr))
            for pid, rr in kids:
                st = poll_exit(pid, 180)
                if st is None: os.kill(pid, signal.SIGKILL); os.waitpid(pid, 0)
                try: res.append(dict(json.loads(os.read(rr, 1 << 16).decode()), child_status=describe(st)))
                except Exception as e: res.append(dict(ok=False, child_status=describe(st), error="no child output " + exc_summary(e)))
        parent = own(base + "/parent")
        cr(mode=mode, variant=variant, runtime_started_before_fork=pre, children=res, parent=parent, ok=(all(c.get("ok") for c in res) and parent["ok"]))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
