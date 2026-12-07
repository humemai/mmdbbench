"""Case 7: kill -9 during AsyncExecutor work with transaction(), reopen, verify. Rule: README.md.

  asyncx.py drive --unit U --par 0|N --kills K --out F [--t 6000 --r 20]       (par 0 = the executor's default parallel level)
  asyncx.py writer DB ACK PAR T R   |   asyncx.py verify DB ACK PAR T R
A transaction j inserts R rows (j, k) into AT and one row (j) into AT2; acked when its ok_callback ran (ack line fsync'd before it is printed).
"""
import json, os, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def pl(j, k):
    return "t%d-k%d-%s" % (j, k, "é漢" * (k % 3))


def writer(db_path, ack, par, T, R):
    from common import ab, L
    import faulthandler, signal as sg
    faulthandler.register(sg.SIGUSR1, all_threads=True)
    db = ab.create_database(db_path)
    for s in ("CREATE DOCUMENT TYPE AT", "CREATE PROPERTY AT.tx INTEGER", "CREATE PROPERTY AT.k INTEGER", "CREATE PROPERTY AT.pl STRING",
              "CREATE DOCUMENT TYPE AT2", "CREATE PROPERTY AT2.tx INTEGER", "CREATE INDEX ON AT2 (tx) UNIQUE"):
        db.command("sql", s)
    fd = os.open(ack, os.O_WRONLY | os.O_APPEND | os.O_CREAT); lock = threading.Lock()

    def ackw(doc):
        with lock:
            os.write(fd, (json.dumps(doc) + "\n").encode()); os.fsync(fd); L("ACK", doc)

    ex = db.async_executor()
    if par > 0: ex.set_parallel_level(par)
    L("READY parallel", ex.get_parallel_level())

    def make(j):
        def block():
            for k in range(R):
                db.command("sql", "INSERT INTO AT SET tx = ?, k = ?, pl = ?", j, k, pl(j, k))
            db.command("sql", "INSERT INTO AT2 SET tx = ?", j)
        return block

    for j in range(T):
        ex.transaction(make(j), retries=10, ok_callback=(lambda j=j: ackw({"tx": j})), error_callback=(lambda e, j=j: ackw({"err": j, "msg": str(e)[:100]})))
    ex.wait_completion(); ex.close(); db.close(); L("FINISHED")


def verify(db_path, ack, par, T, R):
    from common import ab, scalar, L
    from collections import defaultdict
    from graphbatch import check_graph
    out = {}
    try:
        t0 = time.time(); db = ab.open_database(db_path); out["reopen_s"] = round(time.time() - t0, 2)
        try:
            has = scalar(db, "SELECT count(*) AS c FROM schema:types WHERE name = 'AT2'") == 1
        except Exception:
            has = False
        if not has:
            out.update(no_schema=True, ok=True, count=0, acked_tx=0); db.close(); L("VERIFY " + json.dumps(out)); return
        flags, _ = check_graph(db)
        acks = [json.loads(l) for l in open(ack) if l.strip()]
        acked = {a["tx"] for a in acks if "tx" in a}; errored = {a["err"] for a in acks if "err" in a}
        rows = db.query("sql", "SELECT tx, k, pl FROM AT").to_list()
        by = defaultdict(set); seen = set(); dup = 0; torn = 0
        for r in rows:
            key = (r["tx"], r["k"])
            if key in seen: dup += 1
            seen.add(key); by[r["tx"]].add(r["k"])
            if r["pl"] != pl(r["tx"], r["k"]): torn += 1
        at2 = [r["tx"] for r in db.query("sql", "SELECT tx FROM AT2").to_list()]
        at2s = set(at2); dup += len(at2) - len(at2s)
        full = lambda j: by.get(j) == set(range(R))
        partial = sum(1 for j, ks in by.items() if ks != set(range(R)))
        cross = sum(1 for j in set(by) | at2s if full(j) != (j in at2s))
        acked_incomplete = sum(1 for j in acked if not full(j) or j not in at2s)
        errored_rows = sum(1 for j in errored if j in by or j in at2s)
        idx = scalar(db, "SELECT count(*) AS c FROM AT2 WHERE tx >= 0 AND tx < ?", T + 1)
        stored = len(at2s)
        with db.transaction():
            db.command("sql", "INSERT INTO AT2 SET tx = ?", 2_000_000_000)
        db.close()
        out.update(check_flags=flags, count=len(rows), acked_tx=len(acked), errored_tx=len(errored), acked_incomplete=acked_incomplete, partial_tx=partial, cross_partial=cross,
                   errored_with_rows=errored_rows, dup=dup, torn=torn, index_matches_scan=bool(idx == stored), stored_tx=stored, complete_tx=sum(1 for j in by if full(j)),
                   complete=bool(stored == T), writable_after_recovery=True)
        out["ok"] = bool(not flags and not acked_incomplete and not partial and not cross and not errored_rows and not dup and not torn and out["index_matches_scan"])
    except BaseException as e:
        out.update(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
    L("VERIFY " + json.dumps(out, default=str))


def drive(a):
    from harness import kill_runs, total, write_json
    runs, window = kill_runs(os.path.abspath(__file__), a.unit, [a.par, a.t, a.r], a.kills)
    n = len(runs); mid = sum(1 for r in runs if r["mid_load"])
    void = [f"only {mid}/{n} runs killed mid-load"] if mid < 0.9 * n else []
    s = {k: total(runs, k) for k in ("acked_incomplete", "partial_tx", "cross_partial", "errored_with_rows", "dup", "torn")}
    s.update(runs=n, runs_ok=sum(1 for r in runs if r.get("ok")), mid_load=mid, acked_tx=total(runs, "acked_tx"), errored_tx=total(runs, "errored_tx"), index_mismatch=sum(1 for r in runs if r.get("index_matches_scan") is False),
             check_flags=sorted({f for r in runs for f in r.get("check_flags", [])}), reopen_failed=sum(1 for r in runs if "error" in r), stored_tx=total(runs, "stored_tx"), complete_tx=total(runs, "complete_tx"))
    status = "VOID" if void else ("PASS" if s["runs_ok"] == n else "FAIL")
    write_json(a.out, {"case": "async", "unit": a.unit, "path": "native", "par": a.par, "status": status, "void": void, "kill_window_s": round(window, 3), "summary": s, "failures": [r for r in runs if not r.get("ok")][:3]})
    print("UNIT " + json.dumps({"unit": a.unit, "status": status, "void": void, **s}), flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "writer": writer(sys.argv[2], sys.argv[3], *map(int, sys.argv[4:7]))
    elif cmd == "verify": verify(sys.argv[2], sys.argv[3], *map(int, sys.argv[4:7]))
    else:
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument("cmd")
        for k in ("unit", "out"): ap.add_argument("--" + k, required=True)
        for k, v in (("par", 0), ("t", 6000), ("r", 20), ("kills", 20)): ap.add_argument("--" + k, type=int, default=v)
        drive(ap.parse_args())
