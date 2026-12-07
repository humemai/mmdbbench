"""Probe 2: W writers on K overlapping keys. Conflicts happen; with a retry helper every intended write lands exactly once."""
import os, random, threading, time
from common import *

W = int(os.environ.get("WRITERS", "8")); T = int(os.environ.get("OPS", "1500")); K = int(os.environ.get("KEYS", "4"))
PROBE = "p2_overlap"; watchdog(1800, PROBE)
def key_of(w, i): return random.Random(w * 1000003 + i).randrange(K)
def run(mode):
    d = workdir("p2-" + mode); db = create(d + "/db")
    db.command("sql", "CREATE DOCUMENT TYPE Counter"); db.command("sql", "CREATE PROPERTY Counter.id INTEGER"); db.command("sql", "CREATE INDEX ON Counter (id) UNIQUE")
    db.command("sql", "CREATE DOCUMENT TYPE Ledger"); db.command("sql", "CREATE PROPERTY Ledger.op LONG"); db.command("sql", "CREATE INDEX ON Ledger (op) UNIQUE")
    with db.transaction():
        for k in range(K): db.command("sql", "INSERT INTO Counter SET id = ?, n = 0", k)
    st = Stats(); other = []; lock = threading.Lock(); landed = []
    def op(w, i):
        k = key_of(w, i)
        def fn():
            if mode.endswith("rmw"):
                n = scalar(db, "SELECT n FROM Counter WHERE id = ?", k)   # read-modify-write: a lost update would need the conflict check to fail
                db.command("sql", "UPDATE Counter SET n = ? WHERE id = ?", n + 1, k)
            else:
                db.command("sql", "UPDATE Counter SET n = n + 1 WHERE id = ?", k)
            db.command("sql", "INSERT INTO Ledger SET op = ?", w * 10**6 + i)
        if mode.startswith("noretry"):
            try:
                with db.transaction(): fn()
                return True
            except Exception as e:
                kd = conflict_kind(e)
                if kd: st.add("conflict:" + kd); return False
                with lock: other.append(exc_summary(e))
                return False
        if mode.startswith("helper"): retry_tx(db, fn, st, isolation="REPEATABLE_READ" if "_rr_" in mode else None)
        else: db.run_in_transaction(fn, retries=60)   # the bindings' own helper
        return True
    def worker(w):
        for i in range(T):
            try:
                if op(w, i):
                    with lock: landed.append(w * 10**6 + i)
                    st.add("landed")
            except Exception as e:
                with lock: other.append(exc_summary(e))
    t0 = time.time(); ths = [threading.Thread(target=worker, args=(w,)) for w in range(W)]
    for t in ths: t.start()
    for t in ths: t.join()
    el = time.time() - t0
    n_total = sum(scalar(db, "SELECT n FROM Counter WHERE id = ?", k) for k in range(K))
    ledger = set(r["op"] for r in db.query("sql", "SELECT op FROM Ledger").to_list())
    per_key = {k: scalar(db, "SELECT n FROM Counter WHERE id = ?", k) for k in range(K)}
    exp_keys = {k: 0 for k in range(K)}
    for op_id in landed: exp_keys[key_of(op_id // 10**6, op_id % 10**6)] += 1
    db.close()
    intended = W * T
    exact = len(landed) == intended and ledger == set(w * 10**6 + i for w in range(W) for i in range(T)) and n_total == intended and per_key == exp_keys
    consistent = ledger == set(landed) and n_total == len(landed) and per_key == exp_keys   # no silent loss: what was acknowledged is what is stored
    conflicts = sum(v for kk, v in st.c.items() if kk.startswith("conflict:"))
    required = mode in ("noretry_sql", "helper_sql", "bindings_sql", "helper_rr_rmw")   # the others document a hazard and are informational
    ok = (not other) and (not required or (exact if not mode.startswith("noretry") else (consistent and conflicts > 0 and len(landed) + conflicts == intended)))
    return dict(mode=mode, ok=ok, required=required, lost_updates=len(landed) - n_total, isolation="REPEATABLE_READ" if "_rr_" in mode else "READ_COMMITTED (default)", intended=intended, landed=len(landed), stored_ledger=len(ledger), counter_sum=n_total, exactly_once=exact,
                no_silent_loss=consistent, conflicts=conflicts, conflict_kinds={k: v for k, v in st.c.items() if k.startswith("conflict:")},
                other_errors=other[:3], n_other=len(other), seconds=round(el, 1))
rows = [run(m) for m in ("noretry_sql", "helper_sql", "bindings_sql", "helper_rmw", "bindings_rmw", "helper_rr_rmw")]
emit(PROBE, all(r["ok"] for r in rows), writers=W, ops_per_writer=T, keys=K, modes=rows)
