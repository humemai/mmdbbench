# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 1a: a bad value in batch k. What is committed? Batches before k stay (PR claim). Four paths: dataframe(pandas, polars), arrow, columns, many.
import arcadedb_embedded as adb, pandas as pd, polars as pl, pyarrow as pa, numpy as np
from common import *
N, B, K = 5000, 1000, 2   # bad row is in batch index 2 (rows 2000-2999), at row 2500
def mk(name):
    db = adb.create_database(fresh(name))
    db.command("sql", "CREATE DOCUMENT TYPE T"); db.command("sql", "CREATE PROPERTY T.id LONG")
    db.command("sql", "CREATE INDEX ON T (id) UNIQUE")
    db.command("sql", "CREATE PROPERTY T.b BYTE")
    return db
ids = list(range(N)); ids[2500] = 7   # duplicate key of row 7, which is committed in batch 0
bs = [1] * N
def run(label, fn, db):
    try:
        n = fn(); res(f"1a.{label}", "OBSERVED", f"no error, returned {n}")
    except Exception as e:
        c = count(db, "T")
        msg = str(e).replace("\n", " ")[:600]
        claim = "committed" in msg
        status = "PASS" if c == 2000 else "FAIL"
        res(f"1a.{label}", status, f"{type(e).__name__}; committed={c} (expected 2000 = batches 0,1); error says committed count: {claim}; msg={msg}")
    ok, txt = check(db)
    if not ok: res(f"1a.{label}.check", "FAIL", txt)
    db.close()
db = mk("1a_pd"); run("pandas", lambda: db.insert_dataframe("T", pd.DataFrame({"id": ids, "b": bs}), batch_size=B), db)
db = mk("1a_pl"); run("polars", lambda: db.insert_dataframe("T", pl.DataFrame({"id": ids, "b": bs}), batch_size=B), db)
db = mk("1a_ar"); run("arrow", lambda: db.insert_arrow("T", pa.table({"id": ids, "b": bs}), batch_size=B), db)
db = mk("1a_co"); run("columns", lambda: db.insert_columns("T", {"id": np.array(ids), "b": np.array(bs)}, commit_every=B), db)
db = mk("1a_ma"); run("many", lambda: db.insert_many("T", ({"id": i, "b": 1} for i in ids), commit_every=B), db)
# out-of-range value for declared BYTE (engine conversion failure) in batch 2
bs2 = [1] * N; bs2[2500] = 1000; ids2 = list(range(N))
db = mk("1a_pd2"); run("pandas.byte_overflow", lambda: db.insert_dataframe("T", pd.DataFrame({"id": ids2, "b": bs2}), batch_size=B), db)
db = mk("1a_ma2"); run("many.byte_overflow", lambda: db.insert_many("T", ({"id": i, "b": bs2[i]} for i in ids2), commit_every=B), db)
# vertex type
for lab, fn in (("vertex.pandas", lambda db: db.insert_dataframe("V", pd.DataFrame({"id": ids}), batch_size=B)),
                ("vertex.arrow", lambda db: db.insert_arrow("V", pa.table({"id": ids}), batch_size=B))):
    db = adb.create_database(fresh("1a_v")); db.command("sql", "CREATE VERTEX TYPE V"); db.command("sql", "CREATE PROPERTY V.id LONG"); db.command("sql", "CREATE INDEX ON V (id) UNIQUE")
    class W:  # count helper on V
        pass
    try:
        n = fn(db); res(f"1a.{lab}", "OBSERVED", f"no error {n}")
    except Exception as e:
        c = count(db, "V"); msg = str(e).replace("\n", " ")[:200]
        res(f"1a.{lab}", "PASS" if c == 2000 else "FAIL", f"{type(e).__name__}; committed={c} (expected 2000); msg={msg}")
    ok, txt = check(db)
    if not ok: res(f"1a.{lab}.check", "FAIL", txt)
    db.close()
# inside a caller's transaction (documents): the failing batch commits the caller's transaction?
db = mk("1a_tx")
try:
    with db.transaction():
        db.insert_dataframe("T", pd.DataFrame({"id": ids, "b": bs}), batch_size=B)
except Exception as e:
    res("1a.pandas.in_caller_tx", "OBSERVED", f"{type(e).__name__}: {str(e)[:150]}; committed after outer rollback={count(db,'T')}")
db.close()
