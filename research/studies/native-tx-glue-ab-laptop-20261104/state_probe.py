#!/usr/bin/env python3
"""REMOVE WHEN: the native-tx-glue-ab-laptop-20261104 study is finished. state_probe.py ARM (A|B): the behaviour differential, untimed. Prints `DIFF <json>`: every observable result of the transaction API on this tree: is_transaction_active and the stack mark after begin/commit/rollback and nested begins, begin_state/rollback_state fields, a rollback and a commit with no transaction open
(error class and text, `.native` keys), the closed-database error text on every entry, run_in_transaction (happy path, a retried need_retry, a failure that unwinds, nested inside a caller's transaction), `with db.transaction()` that raises, rows stored. Also `decodes`: json.loads calls per operation (A decodes, B does not). diff_check.py: everything except `decodes` identical on A and B."""
import json, os, shutil, sys
import arcadedb as a
from arcadedb import ArcadeDBError

ARM = sys.argv[1]
root = os.environ["BENCH_WORK"]
os.makedirs(root, exist_ok=True)
path = os.path.join(root, f"state_{ARM}")
shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path)
out, dec = {}, {}
n = [0]
real = json.loads


def counting(*args, **kw):
    n[0] += 1
    return real(*args, **kw)


def rec(key, fn):
    n[0] = 0
    json.loads = counting
    try:
        try:
            v = fn()
            r = {"value": v}
        except BaseException as e:  # noqa: BLE001 - the error is the observation
            r = {"error": type(e).__name__, "text": str(e), "native": sorted((getattr(e, "native", None) or {}).keys()), "chain": getattr(e, "java_chain", None)}
    finally:
        json.loads = real
    out[key] = r
    dec[key] = n[0]


for s in ("CREATE DOCUMENT TYPE R", "CREATE PROPERTY R.k INTEGER"):
    db.command("sql", s).close()
mark = db._transaction_stack_mark
rec("active_idle", db.is_transaction_active)
rec("mark_idle", lambda: list(mark()))
rec("commit_without_begin", db.commit)
rec("rollback_without_begin", db.rollback)
rec("begin", db.begin)
rec("active_in_tx", db.is_transaction_active)
rec("mark_depth1", lambda: list(mark()))
rec("begin_nested", db.begin)
rec("mark_depth2", lambda: list(mark()))
rec("rollback_nested", db.rollback)
rec("mark_after_nested_rollback", lambda: list(mark()))
rec("commit", db.commit)
rec("active_after_commit", db.is_transaction_active)
rec("begin_state", lambda: db._begin_state())
rec("rollback_state", lambda: db._rollback_state())
rec("commit_mark_idle", lambda: db._transaction_commit_mark())


def raises():
    try:
        with db.transaction():
            db.command("sql", "INSERT INTO R SET k = 1").close()
            raise ValueError("boom")
    except ValueError as e:
        return str(e)


rec("with_raises", raises)


def with_ok():
    with db.transaction():
        db.command("sql", "INSERT INTO R SET k = 3").close()
    return db.is_transaction_active()


rec("with_ok2", with_ok)
rec("rit_ok", lambda: db.run_in_transaction(lambda: (db.command("sql", "INSERT INTO R SET k = 4").close(), 42)[1]))
tries = []


def need_retry():
    tries.append(1)
    if len(tries) == 1:
        e = ArcadeDBError("Failed to commit transaction: ConcurrentModificationException")
        e.native = {"retry": "need_retry", "retry_ms": 0}
        raise e
    db.command("sql", "INSERT INTO R SET k = 5").close()
    return "done"


rec("rit_retry", lambda: db.run_in_transaction(need_retry, backoff_s=0))
rec("rit_tries", lambda: len(tries))
rec("rit_fails", lambda: db.run_in_transaction(lambda: (_ for _ in ()).throw(ValueError("x"))))
rec("active_after_rit_fails", db.is_transaction_active)


def nested_in_caller():
    db.begin()
    db.command("sql", "INSERT INTO R SET k = 6").close()
    try:
        db.run_in_transaction(lambda: (db.command("sql", "INSERT INTO R SET k = 7").close(), (_ for _ in ()).throw(ValueError("y")))[0])
    except ValueError:
        pass
    still = db.is_transaction_active()
    db.commit()
    return still


rec("rit_nested_in_caller", nested_in_caller)
rec("rows", lambda: sorted(r.get("k") for r in db.query("sql", "SELECT k FROM R").to_list()))
db.close()
for name in ("begin", "commit", "rollback", "is_transaction_active", "_begin_state", "_rollback_state", "_transaction_stack_mark", "_transaction_commit_mark"):
    fn = getattr(db, name)
    args = ()
    rec(f"closed.{name}", (lambda f=fn: f()))
shutil.rmtree(path, ignore_errors=True)
print("DIFF " + json.dumps({"kinds": out, "decodes": dec}, sort_keys=True, default=repr), flush=True)
