"""The documents lane's client-side feed, per engine style, and two cheaper ArcadeDB feeds.

Same first N rows of the SF1 parquet, same iter_batches(122,880) + _prepare as l1_tpc.LineItems.
Feed-only arms (no database):
  tuples        LineItems.rows(): itertuples(name=None), consumed      (PostgreSQL COPY, SQLite executemany)
  tuples+dict   rows() + dict(zip(LI_COLS, t))                         (MongoDB insert_many, ArangoDB import_bulk)
  records+dict  LineItems.records() + ArcadeTPC.build's per-row dict    (ArcadeDB, today)
  frame_json    DataFrame.to_json(orient="records", double_precision=15) per parquet batch, no per-row Python
Load arms (fresh database each, count checked):
  load_today    records+dict, db.insert_many(LineItem, 10,000 rows, commit_every=10,000)   (the lane's call)
  load_zip      tuples+dict,  db.insert_many(LineItem, 10,000 rows, commit_every=10,000)   (same API, cheaper feed)
  load_json     frame_json,   DocumentBatcher.insertManyJson(db, LineItem, payload, 10,000, false) per parquet batch
                (the method insert_many calls after its json.dumps; the payload comes from pandas' C encoder)
  frames        LineItems.frames() alone: parquet -> pandas -> _prepare, no per-row work (the floor of any columnar feed)
  load_cols     PROTOTYPE columnar bridge: per parquet batch, each column crosses JPype as one Java array
                (long[] / double[] from the numpy buffer, String[] from a list), rows built Java-side with typed values,
                commit every 10,000 (perfdocs.ColumnBatcher, a jar added to a COPY of the package; needs PYTHONPATH to it)
  load_sqlite   SQLiteTPC.build's line-item loop: rows(), executemany 50,000 + commit, WAL, synchronous=NORMAL
                (the reference: the lane's SQLite arm, on the same rows and cores)
Usage: taskset -c 4-5 python py_feed.py N REPS DBROOT [arm,arm,...]
"""
import json
import os
import shutil
import sys
import time

import pyarrow.parquet as pq

import arcadedb_embedded as arcadedb

N = int(sys.argv[1])
REPS = int(sys.argv[2])
ROOT = sys.argv[3]
ARMS = (sys.argv[4] if len(sys.argv) > 4 else
        "tuples,tuples+dict,records+dict,frame_json,load_today,load_zip,load_json,load_sqlite").split(",")
BATCH = 10_000
PARQUET = os.path.expanduser("~/bench-data/tpch/sf1_lineitem.parquet")
LI_COLS = ["l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount",
           "l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode"]


def frames():
    """l1_tpc.LineItems.frames() (iter_batches + _prepare), cut at N rows."""
    pf = pq.ParquetFile(PARQUET)
    n = 0
    for b in pf.iter_batches(batch_size=122_880, columns=LI_COLS):
        li = b.to_pandas()
        li["l_shipdate"] = li["l_shipdate"].astype(str)
        for col in ("l_quantity", "l_extendedprice", "l_discount"):
            li[col] = li[col].astype("float64")
        if n + len(li) > N:
            li = li.iloc[:N - n]
        n += len(li)
        yield li
        if n >= N:
            return


def rows():
    for df in frames():
        yield from df[LI_COLS].itertuples(index=False, name=None)


def records():
    for df in frames():
        yield from df.itertuples(index=False)


def adapter_dict(t):
    return {"l_orderkey": int(t.l_orderkey), "l_partkey": int(t.l_partkey),
            "l_quantity": float(t.l_quantity),
            "l_extendedprice": float(t.l_extendedprice),
            "l_discount": float(t.l_discount),
            "l_returnflag": str(t.l_returnflag),
            "l_linestatus": str(t.l_linestatus),
            "l_shipdate": str(t.l_shipdate),
            "l_shipmode": str(t.l_shipmode)}


def make_db(tag):
    path = os.path.join(ROOT, f"feed_{tag}")
    shutil.rmtree(path, ignore_errors=True)
    db = arcadedb.create_database(path, jvm_kwargs={"heap_size": "2g", "jvm_args": "-Xms2g -Darcadedb.txWalFlush=0"})
    db.command("sql", "CREATE DOCUMENT TYPE LineItem")
    for c in LI_COLS:
        t = ("STRING" if c in ("l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode")
             else ("LONG" if c.endswith("key") else "DOUBLE"))
        db.command("sql", f"CREATE PROPERTY LineItem.{c} {t}")
    return db, path


def finish(db, path, n):
    landed = int(db._java_db.countType("LineItem", False))
    # one spot check that values crossed with their types and digits intact
    r = db.query("sql", "SELECT sum(l_extendedprice) AS s, sum(l_orderkey) AS k, count(*) AS c FROM LineItem").to_list()[0]
    db.close()
    shutil.rmtree(path, ignore_errors=True)
    assert landed == n, (landed, n)
    return f"sum_price {float(r['s']):.2f} sum_okey {int(r['k'])}"


def run(arm, rep):
    n = 0
    note = ""
    if arm == "tuples":
        t0 = time.perf_counter()
        for _ in rows():
            n += 1
    elif arm == "tuples+dict":
        t0 = time.perf_counter()
        for t in rows():
            dict(zip(LI_COLS, t))
            n += 1
    elif arm == "records+dict":
        t0 = time.perf_counter()
        for t in records():
            adapter_dict(t)
            n += 1
    elif arm == "frames":
        t0 = time.perf_counter()
        for df in frames():
            n += len(df)
    elif arm == "frame_json":
        t0 = time.perf_counter()
        for df in frames():
            df[LI_COLS].to_json(orient="records", double_precision=15)
            n += len(df)
    elif arm in ("load_today", "load_zip"):
        db, path = make_db(f"{arm}{rep}")
        src = ((adapter_dict(t) for t in records()) if arm == "load_today"
               else (dict(zip(LI_COLS, t)) for t in rows()))
        t0 = time.perf_counter()
        buf = []
        for d in src:
            buf.append(d)
            if len(buf) >= BATCH:
                db.insert_many("LineItem", buf, commit_every=BATCH)
                n += len(buf)
                buf = []
        if buf:
            db.insert_many("LineItem", buf, commit_every=BATCH)
            n += len(buf)
        dt = time.perf_counter() - t0
        note = finish(db, path, n)
        return dt, n, note
    elif arm == "load_json":
        import jpype
        db, path = make_db(f"{arm}{rep}")
        batcher = jpype.JClass("com.arcadedb.python.DocumentBatcher")
        t0 = time.perf_counter()
        for df in frames():
            payload = df[LI_COLS].to_json(orient="records", double_precision=15)
            n += int(batcher.insertManyJson(db._java_db, "LineItem", payload, BATCH, False))
        dt = time.perf_counter() - t0
        note = finish(db, path, n)
        return dt, n, note
    elif arm == "load_cols":
        import jpype
        db, path = make_db(f"{arm}{rep}")
        cb = jpype.JClass("perfdocs.ColumnBatcher")
        JLongA, JDoubleA, JStrA = jpype.JArray(jpype.JLong), jpype.JArray(jpype.JDouble), jpype.JArray(jpype.JString)
        names = JStrA(LI_COLS)
        kinds = [("L" if c.endswith("key") else "D" if c in ("l_quantity", "l_extendedprice", "l_discount") else "S")
                 for c in LI_COLS]
        t0 = time.perf_counter()
        for df in frames():
            cols = jpype.JArray(jpype.JObject)(len(LI_COLS))
            for j, (c, kd) in enumerate(zip(LI_COLS, kinds)):
                if kd == "L":
                    cols[j] = JLongA(df[c].to_numpy(dtype="int64"))
                elif kd == "D":
                    cols[j] = JDoubleA(df[c].to_numpy(dtype="float64"))
                else:
                    cols[j] = JStrA(df[c].tolist())
            n += int(cb.insertColumns(db._java_db, "LineItem", names, cols, len(df), BATCH))
        dt = time.perf_counter() - t0
        note = finish(db, path, n)
        return dt, n, note
    elif arm == "load_sqlite":
        import sqlite3
        path = os.path.join(ROOT, f"feed_sqlite{rep}.db")
        for suf in ("", "-wal", "-shm"):
            if os.path.exists(path + suf):
                os.remove(path + suf)
        cx = sqlite3.connect(path)
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("PRAGMA synchronous=NORMAL")
        cx.execute("CREATE TABLE lineitem (l_orderkey INTEGER, l_partkey INTEGER, "
                   "l_quantity REAL, l_extendedprice REAL, l_discount REAL, "
                   "l_returnflag TEXT, l_linestatus TEXT, l_shipdate TEXT, l_shipmode TEXT)")
        t0 = time.perf_counter()
        buf = []
        for r in rows():
            buf.append(r)
            if len(buf) >= 50_000:
                cx.executemany("INSERT INTO lineitem VALUES (?,?,?,?,?,?,?,?,?)", buf)
                cx.commit()
                n += len(buf)
                buf = []
        if buf:
            cx.executemany("INSERT INTO lineitem VALUES (?,?,?,?,?,?,?,?,?)", buf)
            cx.commit()
            n += len(buf)
        dt = time.perf_counter() - t0
        s_, k_, c_ = cx.execute("SELECT sum(l_extendedprice), sum(l_orderkey), count(*) FROM lineitem").fetchone()
        cx.close()
        for suf in ("", "-wal", "-shm"):
            if os.path.exists(path + suf):
                os.remove(path + suf)
        assert c_ == n, (c_, n)
        return dt, n, f"sum_price {s_:.2f} sum_okey {k_}"
    else:
        raise SystemExit(f"unknown arm {arm}")
    return time.perf_counter() - t0, n, note


print(f"arcadedb-embedded {arcadedb.__version__}, N={N:,}, reps {REPS}, cpus {sorted(os.sched_getaffinity(0))}, arms {ARMS}", flush=True)
_db, _p = make_db("warm")   # JVM up before any timed arm
_db.insert_many("LineItem", [adapter_dict(t) for _, t in zip(range(50_000), records())], commit_every=BATCH)
_db.close()
shutil.rmtree(_p, ignore_errors=True)
import jpype  # noqa: E402
print("engine build", str(jpype.JClass("com.arcadedb.Constants").getBuildNumber()), "from", arcadedb.__file__, flush=True)
for rep in range(REPS):
    for arm in ARMS:
        dt, n, note = run(arm, rep)
        assert n == N, (arm, n, N)
        print(f"RESULT rep {rep} {arm:13s} {dt:7.2f} s {n / dt:10,.0f} rows/s  {note}", flush=True)
