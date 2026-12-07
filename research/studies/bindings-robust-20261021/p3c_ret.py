# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 3c: what the engine error says for return values the bridge cannot convert; function inside an explicit transaction.
import arcadedb_embedded as adb, numpy as np, datetime as dt, decimal
from common import *
def msg(e): return f"{type(e).__name__}: {str(e)[:300]}".replace("\n", " ")
db = adb.create_database(fresh("p3c")); db.command("sql", "CREATE DOCUMENT TYPE T"); db.insert_columns("T", {"n": np.arange(5, dtype=np.int64)})
for label, val in (("object()", object()), ("set", {1, 2}), ("tuple", (1, 2)), ("bytes", b"ab"), ("np.int64", np.int64(3)), ("np.float32", np.float32(1.5)), ("np.array", np.array([1, 2])), ("Decimal", decimal.Decimal("1.50")), ("datetime", dt.datetime(2026, 1, 2, 3, 4, 5, 6)), ("date", dt.date(2026, 1, 2)), ("nan", float("nan")), ("huge int", 2**70), ("lambda", lambda: 1)):
    db.register_function("r", lambda x, val=val: val, replace=True)
    try: v = db.query("sql", "SELECT r(n) AS v FROM T LIMIT 1").first().get("v"); res(f"3c.return.{label}", "OBSERVED", f"-> {v!r} ({type(v).__name__})")
    except BaseException as e: res(f"3c.return.{label}", "OBSERVED", "ERROR " + msg(e))
db.register_function("w", lambda x: (db.command("sql", "INSERT INTO T SET n = -1"), 1)[1], replace=True)
try:
    with db.transaction(): db.query("sql", "SELECT w(n) AS v FROM T LIMIT 2").to_list()
    res("3c.write_in_fn_inside_explicit_tx", "OBSERVED", f"ok; count now {count(db,'T')} (5 before; +2 expected)")
except BaseException as e: res("3c.write_in_fn_inside_explicit_tx", "OBSERVED", "ERROR " + msg(e))
db.close()
