# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 1g: nanosecond fidelity (what is stored vs what the readers return), failure inside a caller's transaction, parallel=True failure, argument validation.
import arcadedb_embedded as adb, pandas as pd, polars as pl, pyarrow as pa, numpy as np, datetime as dt
from common import *
def msg(e): return f"{type(e).__name__}: {str(e)[:260]}".replace("\n", " ")
db = adb.create_database(fresh("1g"))
ns = np.array(["2026-10-21T12:00:00.123456789", "2026-10-21T12:00:00.000000001"], dtype="datetime64[ns]")
for decl in ("DATETIME", "DATETIME_MICROS", "DATETIME_NANOS", None):
    T = "N_" + str(decl); db.command("sql", f"CREATE DOCUMENT TYPE {T}")
    if decl: db.command("sql", f"CREATE PROPERTY {T}.t {decl}")
    db.insert_arrow(T, pa.table({"id": [1, 2], "t": pa.array(ns, pa.timestamp("ns"))}))
    jd = db._java_db.query("sql", f"SELECT FROM {T} ORDER BY id")
    stored = []
    while jd.hasNext():
        r = jd.next(); stored.append(str(r.getProperty("t")))
    jd.close()
    got = db.query("sql", f"SELECT FROM {T} ORDER BY id").to_arrow()
    res(f"1g.ns.declared_{decl}", "OBSERVED", f"stored (Java) {stored}; get() {[r.get('t') for r in db.query('sql', f'SELECT FROM {T} ORDER BY id')]}; to_arrow type {got.schema.field('t').type} values {[str(v) for v in got.column('t').to_pylist()]}")
# failure inside the caller's transaction
db.command("sql", "CREATE DOCUMENT TYPE C"); db.command("sql", "CREATE PROPERTY C.id LONG"); db.command("sql", "CREATE INDEX ON C (id) UNIQUE")
ids = list(range(300)); ids[250] = 7
db.begin()
try: db.insert_arrow("C", pa.table({"id": ids}), batch_size=100); r = "no error"
except Exception as e: r = msg(e)
active = db._java_db.isTransactionActive(); inside = count(db, "C")
try: db.rollback() if active else None
except Exception: pass
res("1g.caller_tx.failure", "OBSERVED", f"{r} | caller tx still active after error: {active}; count inside tx: {inside}; count after rollback: {count(db,'C')}")
db.begin()
try: n = db.insert_arrow("C", pa.table({"id": list(range(1000, 1300))}), batch_size=100)
except Exception as e: n = msg(e)
db.rollback(); res("1g.caller_tx.success_then_rollback", "OBSERVED", f"returned {n}; count after the caller's rollback: {count(db,'C')} (0 = insert joined the caller's transaction; 300 = it committed on its own)")
# parallel=True failure
db.command("sql", "DELETE FROM C")
try: n = db.insert_arrow("C", pa.table({"id": ids}), batch_size=100, parallel=True); r = f"no error, returned {n}"
except Exception as e: r = msg(e)
res("1g.parallel_true.failure", "OBSERVED", f"{r} | stored {count(db,'C')} of 300 rows (the duplicate is row 250)")
# argument validation
for label, fn in (("batch_size=0", lambda: db.insert_arrow("C", pa.table({"id": [1]}), batch_size=0)), ("batch_size=True", lambda: db.insert_arrow("C", pa.table({"id": [1]}), batch_size=True)),
                  ("empty frame", lambda: db.insert_dataframe("C", pd.DataFrame({"id": pd.Series([], dtype="int64")}))),
                  ("LazyFrame", lambda: db.insert_dataframe("C", pl.DataFrame({"id": [1]}).lazy())), ("uint64 > 2^63", lambda: db.insert_arrow("C", pa.table({"id": pa.array([2**63 + 5], pa.uint64())}))),
                  ("missing type", lambda: db.insert_arrow("Nope", pa.table({"id": [1]}))), ("null-only column", lambda: db.insert_arrow("C", pa.table({"id": [5001], "z": pa.nulls(1)}))),
                  ("reader raising midstream", lambda: db.insert_arrow("C", pa.RecordBatchReader.from_batches(pa.schema([("id", pa.int64())]), (b for b in [pa.record_batch([pa.array([6001, 6002])], names=["id"])] + [1 // 0])))),
                  ("closed db", lambda: (lambda d: (d.close(), d.insert_arrow("C", pa.table({"id": [1]}))))(adb.create_database(fresh("1g2"))))):
    c0 = count(db, "C")
    try: r = f"ok -> {fn()}"
    except Exception as e: r = msg(e)
    res(f"1g.args.{label}", "OBSERVED", f"{r} | rows added {count(db,'C') - c0}")
db.close()
