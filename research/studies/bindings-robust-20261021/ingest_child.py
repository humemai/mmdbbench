# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# ingest_child.py ingest DB API BATCH TOTAL CATCH | verify DB API BATCH   (driven by p1b_signals.py; p1d/p1e import make_frame)
import sys, os, json, signal
import arcadedb_embedded as adb
from common import *

def make_frame(api, total, strlen=50):
    import numpy as np, pandas as pd, polars as pl, pyarrow as pa
    ids = np.arange(total, dtype=np.int64)
    s = ["x" * strlen] * total if strlen > 200 else [f"{i:0{strlen}d}" for i in range(total)]
    x = np.random.default_rng(1).random(total)
    if api == "pandas": return pd.DataFrame({"id": ids, "s": s, "x": x})
    if api == "polars": return pl.DataFrame({"id": ids, "s": s, "x": x})
    if api in ("arrow", "vertex"): return pa.table({"id": ids, "s": s, "x": x})
    if api == "columns": return {"id": ids, "s": s, "x": x}
    if api == "many": return {"id": ids, "s": s, "x": x}
    raise SystemExit("api")

def setup(db, api):
    kind = "VERTEX" if api == "vertex" else "DOCUMENT"
    db.command("sql", f"CREATE {kind} TYPE T"); db.command("sql", "CREATE PROPERTY T.id LONG")
    db.command("sql", "CREATE INDEX ON T (id) UNIQUE")

def do_ingest(db, api, frame, batch):
    if api in ("pandas", "polars"): return db.insert_dataframe("T", frame, batch_size=batch)
    if api in ("arrow", "vertex"): return db.insert_arrow("T", frame, batch_size=batch)
    if api == "columns": return db.insert_columns("T", frame, commit_every=batch)
    if api == "many":
        n = len(frame["id"]); ids, s, x = frame["id"], frame["s"], frame["x"]
        return db.insert_many("T", ({"id": int(ids[i]), "s": s[i], "x": float(x[i])} for i in range(n)), commit_every=batch)

if __name__ != "__main__":
    pass
elif sys.argv[1] == "ingest":
    _, _, path, api, batch, total, catch = sys.argv
    batch, total = int(batch), int(total)
    db = adb.create_database(path); setup(db, api)
    frame = make_frame(api, total)
    open(path + ".pid", "w").write(str(os.getpid()))
    print("\nSTART", flush=True)
    if catch == "catch":
        try:
            do_ingest(db, api, frame, batch)
            print("\nDONE", flush=True)
        except KeyboardInterrupt:
            print("\nINTERRUPTED count=%d" % count(db, "T"), flush=True)
        db.close(); print("\nCLOSED", flush=True)
    else:
        do_ingest(db, api, frame, batch); print("\nDONE", flush=True)   # raw: uncaught KeyboardInterrupt, no close()
else:
    _, _, path, api, batch = sys.argv; batch = int(batch)
    db = adb.open_database(path)
    c = count(db, "T"); ok, txt = check(db)
    mx = db.query("sql", "SELECT max(id) AS m, min(id) AS n FROM T").first()
    scan = db.query("sql", "SELECT count(*) AS c FROM T WHERE x + 0 >= 0 OR id < 0").first().get("c")  # full scan path
    idx = db.query("sql", "SELECT count(*) AS c FROM T WHERE id >= 0").first().get("c")               # index path
    contiguous = (c == 0) or (mx.get("n") == 0 and mx.get("m") == c - 1)
    print("\nVERIFY " + json.dumps(dict(count=c, check=txt, ok=ok, contiguous=contiguous, aligned=(c % batch == 0), scan=scan, idx=idx)), flush=True)
    db.close()
