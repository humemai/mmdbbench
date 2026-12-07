"""Where the documents lane's ArcadeDB ingest time goes, through the Python package.

Replicates ArcadeTPC.build's LineItem loop (benchmarks/experiments/l1_tpc.py) on the
first N rows of the real SF1 parquet, and times it in pieces, one fresh database per rep:

  feed     parquet -> pandas -> itertuples -> the adapter's per-row dict (no database)
  dumps    feed + json.dumps of each 10,000-row batch (what insert_many does first)
  parse    dumps + the Java JSONArray parse of each payload through JPype (no engine)
  harness  feed + db.insert_many(LineItem, batch, commit_every=10_000), the lane's call
  typed    feed + the same rows through the engine API from Python (begin/newDocument/set/save/commit),
           a control for the JSON detour

Every arm counts what it fed; the harness/typed arms check countType afterwards.
Usage: taskset -c 4-5 python py_split.py N REPS DBROOT
"""
import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/benchmarks/experiments"))
import pyarrow.parquet as pq  # noqa: E402

import arcadedb_embedded as arcadedb  # noqa: E402

N = int(sys.argv[1])
REPS = int(sys.argv[2])
ROOT = sys.argv[3]
BATCH = 10_000
PARQUET = os.path.expanduser("~/bench-data/tpch/sf1_lineitem.parquet")
LI_COLS = ["l_orderkey", "l_partkey", "l_quantity", "l_extendedprice", "l_discount",
           "l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode"]


def records():
    """l1_tpc.LineItems.records() + _prepare(), stopped after N rows."""
    pf = pq.ParquetFile(PARQUET)
    n = 0
    for b in pf.iter_batches(batch_size=122_880, columns=LI_COLS):
        li = b.to_pandas()
        li["l_shipdate"] = li["l_shipdate"].astype(str)
        for col in ("l_quantity", "l_extendedprice", "l_discount"):
            li[col] = li[col].astype("float64")
        for t in li.itertuples(index=False):
            yield t
            n += 1
            if n >= N:
                return


def row(t):
    """ArcadeTPC.build's per-row dict, verbatim."""
    return {"l_orderkey": int(t.l_orderkey), "l_partkey": int(t.l_partkey),
            "l_quantity": float(t.l_quantity),
            "l_extendedprice": float(t.l_extendedprice),
            "l_discount": float(t.l_discount),
            "l_returnflag": str(t.l_returnflag),
            "l_linestatus": str(t.l_linestatus),
            "l_shipdate": str(t.l_shipdate),
            "l_shipmode": str(t.l_shipmode)}


def batches():
    buf = []
    for t in records():
        buf.append(row(t))
        if len(buf) >= BATCH:
            yield buf
            buf = []
    if buf:
        yield buf


def make_db(tag):
    path = os.path.join(ROOT, f"py_{tag}")
    shutil.rmtree(path, ignore_errors=True)
    db = arcadedb.create_database(path, jvm_kwargs={"heap_size": "2g", "jvm_args": "-Xms2g -Darcadedb.txWalFlush=0"})
    db.command("sql", "CREATE DOCUMENT TYPE LineItem")
    for c in LI_COLS:
        t = ("STRING" if c in ("l_returnflag", "l_linestatus", "l_shipdate", "l_shipmode")
             else ("LONG" if c.endswith("key") else "DOUBLE"))
        db.command("sql", f"CREATE PROPERTY LineItem.{c} {t}")
    return db, path


def arm_feed():
    n = 0
    t0 = time.perf_counter()
    for b in batches():
        n += len(b)
    return time.perf_counter() - t0, n, {}


def arm_dumps():
    n = 0
    td = 0.0
    t0 = time.perf_counter()
    for b in batches():
        a = time.perf_counter()
        json.dumps(b)
        td += time.perf_counter() - a
        n += len(b)
    return time.perf_counter() - t0, n, {"dumps_s": td}


def arm_parse():
    import jpype
    JSONArray = jpype.JClass("com.arcadedb.serializer.json.JSONArray")
    n = 0
    td = tp = 0.0
    t0 = time.perf_counter()
    for b in batches():
        a = time.perf_counter()
        p = json.dumps(b)
        c = time.perf_counter()
        arr = JSONArray(p)
        assert arr.length() == len(b)
        tp += time.perf_counter() - c
        td += c - a
        n += len(b)
    return time.perf_counter() - t0, n, {"dumps_s": td, "jpype+parse_s": tp}


def arm_harness(tag):
    db, path = make_db(tag)
    n = 0
    ti = 0.0
    t0 = time.perf_counter()
    for b in batches():
        a = time.perf_counter()
        db.insert_many("LineItem", b, commit_every=BATCH)
        ti += time.perf_counter() - a
        n += len(b)
    dt = time.perf_counter() - t0
    landed = db.count_type("LineItem") if hasattr(db, "count_type") else db._java_db.countType("LineItem", False)
    db.close()
    shutil.rmtree(path, ignore_errors=True)
    assert int(landed) == n, (landed, n)
    return dt, n, {"insert_many_s": ti}


def arm_typed(tag):
    db, path = make_db(tag)
    jdb = db._java_db
    n = 0
    ti = 0.0
    t0 = time.perf_counter()
    for b in batches():
        a = time.perf_counter()
        jdb.begin()
        for r in b:
            d = jdb.newDocument("LineItem")
            for k, v in r.items():
                d.set(k, v)
            d.save()
        jdb.commit()
        ti += time.perf_counter() - a
        n += len(b)
    dt = time.perf_counter() - t0
    landed = jdb.countType("LineItem", False)
    db.close()
    shutil.rmtree(path, ignore_errors=True)
    assert int(landed) == n, (landed, n)
    return dt, n, {"engine_calls_s": ti}


print(f"arcadedb-embedded {arcadedb.__version__}, N={N:,}, batch {BATCH:,}, reps {REPS}, cpus {sorted(os.sched_getaffinity(0))}", flush=True)
arms = [("feed", lambda r: arm_feed()), ("dumps", lambda r: arm_dumps()), ("parse", lambda r: arm_parse()),
        ("harness", lambda r: arm_harness(f"h{r}")), ("typed", lambda r: arm_typed(f"t{r}"))]
only = os.environ.get("ARMS")
if only:
    arms = [a for a in arms if a[0] in only.split(",")]
# JVM up and warm before the first timed arm: one small harness-shaped load, discarded.
_db, _p = make_db("warm")
_db.insert_many("LineItem", [row(t) for _, t in zip(range(50_000), records())], commit_every=BATCH)
_db.close()
shutil.rmtree(_p, ignore_errors=True)
import jpype  # noqa: E402
print("engine build", str(jpype.JClass("com.arcadedb.Constants").getBuildNumber()), "from", arcadedb.__file__, flush=True)
for rep in range(REPS):
    for name, fn in arms:
        dt, n, extra = fn(rep)
        ex = "  ".join(f"{k} {v:7.2f}" for k, v in extra.items())
        print(f"RESULT rep {rep} {name:8s} {dt:7.2f} s  {n / dt:10,.0f} rows/s  n={n:,}  {ex}", flush=True)
