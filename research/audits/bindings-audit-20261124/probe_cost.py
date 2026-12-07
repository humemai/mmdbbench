"""Cost of autocommit against one transaction on one wheel (JVM or native). Laptop, noisy, not a claim.

Usage: PYTHONPATH=<unpacked wheel dir> uv run --no-project --with ... python probe_cost.py <label> <outfile.jsonl> [repeats]
Protocol follows raw/BRIEF.md: file database on disk, t(id INTEGER, name STRING, score DOUBLE), 5 repeats, median.
Arms (rows per second, from the wall time of the loop only):
  tx1      N rows in ONE transaction                      (the documented idiom today)
  auto     N rows, each a bare write with auto-transaction on
  txrow    N rows, each in its own `with db.transaction():` (what a strict-mode user writes in a loop today)
  save_*   the same with the record API new_document().set().save()
  upd_*    one SQL UPDATE over 20,000 rows, auto against in one transaction
repeated per WAL flush mode for the per-row arms. Plus: import time, open + first query (fresh processes),
100,000-row read to list of dicts and to Arrow.
"""

import json
import os
import shutil
import statistics
import subprocess  # nosec B404
import sys
import time

label = sys.argv[1]
outfile = sys.argv[2]
repeats = int(sys.argv[3]) if len(sys.argv) > 3 else 5
work = f"$BUILD_SCRATCH/audit-20261124-wheels/cost-{label}"
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)


def emit(**kw):
    kw["label"] = label
    with open(outfile, "a") as f:
        f.write(json.dumps(kw) + "\n")
    print(kw, flush=True)


# ---- fresh-process timings (import, open + first query)
CODE = (
    "import time,sys,os;t0=time.perf_counter();import arcadedb;t1=time.perf_counter();"
    "db=arcadedb.create_database(sys.argv[1]);t2=time.perf_counter();"
    "r=db.query('sql','SELECT 1 AS x').to_list();t3=time.perf_counter();db.close();"
    "print(t1-t0,t2-t1,t3-t2)"
)
imp, opn, first = [], [], []
for i in range(repeats):
    p = os.path.join(work, f"fresh{i}")
    res = subprocess.run(  # nosec B603
        [sys.executable, "-c", CODE, p], capture_output=True, text=True, check=True
    )
    a, b, c = (float(x) for x in res.stdout.strip().splitlines()[-1].split())
    imp.append(a * 1000)
    opn.append(b * 1000)
    first.append(c * 1000)
emit(
    what="fresh_process_ms",
    import_median=statistics.median(imp),
    create_db_median=statistics.median(opn),
    first_query_median=statistics.median(first),
    import_range=[min(imp), max(imp)],
    create_range=[min(opn), max(opn)],
    first_range=[min(first), max(first)],
)

import arcadedb  # noqa: E402

N_PLAN = {"no": 10000, "yes_nometadata": 2000, "yes_full": 500}


def fresh_db(tag):
    p = os.path.join(work, tag)
    db = arcadedb.create_database(p)
    db.command("sql", "CREATE DOCUMENT TYPE t")
    db.command("sql", "CREATE PROPERTY t.id INTEGER")
    db.command("sql", "CREATE PROPERTY t.name STRING")
    db.command("sql", "CREATE PROPERTY t.score DOUBLE")
    return db


INS = "INSERT INTO t SET id = ?, name = ?, score = ?"

for wal, n in N_PLAN.items():
    results = {k: [] for k in ("tx1", "auto", "txrow", "save_tx1", "save_auto")}
    for rep in range(repeats):
        db = fresh_db(f"w{wal}{rep}")
        db.set_wal_flush(wal)
        db.set_auto_transaction(True)
        # tx1
        t = time.perf_counter()
        with db.transaction():
            for i in range(n):
                db.command("sql", INS, i, f"n{i}", i * 0.5)
        results["tx1"].append(n / (time.perf_counter() - t))
        # auto
        t = time.perf_counter()
        for i in range(n):
            db.command("sql", INS, i, f"n{i}", i * 0.5)
        results["auto"].append(n / (time.perf_counter() - t))
        # txrow
        t = time.perf_counter()
        for i in range(n):
            with db.transaction():
                db.command("sql", INS, i, f"n{i}", i * 0.5)
        results["txrow"].append(n / (time.perf_counter() - t))
        # record API
        t = time.perf_counter()
        with db.transaction():
            for i in range(n):
                d = db.new_document("t")
                d.set("id", i).set("name", f"n{i}").set("score", i * 0.5)
                d.save()
        results["save_tx1"].append(n / (time.perf_counter() - t))
        t = time.perf_counter()
        for i in range(n):
            d = db.new_document("t")
            d.set("id", i).set("name", f"n{i}").set("score", i * 0.5)
            d.save()
        results["save_auto"].append(n / (time.perf_counter() - t))
        db.close()
        shutil.rmtree(os.path.join(work, f"w{wal}{rep}"), ignore_errors=True)
    emit(
        what="rows_per_second",
        wal=wal,
        n=n,
        **{
            k: {
                "median": round(statistics.median(v), 1),
                "min": round(min(v), 1),
                "max": round(max(v), 1),
            }
            for k, v in results.items()
        },
    )

# ---- one SQL UPDATE over 20,000 rows, and one DELETE over 20,000 rows: auto against one transaction
upd = {"auto": [], "tx": []}
dele = {"auto": [], "tx": []}
for rep in range(repeats):
    db = fresh_db(f"u{rep}")
    db.set_auto_transaction(True)
    db.insert_many("t", [{"id": i, "name": f"n{i}", "score": i * 0.5} for i in range(20000)])
    t = time.perf_counter()
    db.command("sql", "UPDATE t SET score = score + 1")
    upd["auto"].append(time.perf_counter() - t)
    t = time.perf_counter()
    with db.transaction():
        db.command("sql", "UPDATE t SET score = score + 1")
    upd["tx"].append(time.perf_counter() - t)
    t = time.perf_counter()
    db.command("sql", "DELETE FROM t WHERE id < 10000")
    dele["auto"].append(time.perf_counter() - t)
    t = time.perf_counter()
    with db.transaction():
        db.command("sql", "DELETE FROM t WHERE id >= 10000")
    dele["tx"].append(time.perf_counter() - t)
    db.close()
    shutil.rmtree(os.path.join(work, f"u{rep}"), ignore_errors=True)
emit(
    what="sql_update_delete_20000_seconds",
    update={k: round(statistics.median(v), 4) for k, v in upd.items()},
    delete_10000_each={k: round(statistics.median(v), 4) for k, v in dele.items()},
)

# ---- 100,000-row read: list of dicts, Arrow
db = fresh_db("read")
db.set_auto_transaction(True)
db.insert_many("t", [{"id": i, "name": f"n{i}", "score": i * 0.5} for i in range(100000)])
ld, ar = [], []
for rep in range(repeats):
    t = time.perf_counter()
    rows = db.query("sql", "SELECT id, name, score FROM t").to_list()
    ld.append(time.perf_counter() - t)
    assert len(rows) == 100000 and isinstance(rows[0], dict), (len(rows), type(rows[0]))
    try:
        t = time.perf_counter()
        tbl = db.query("sql", "SELECT id, name, score FROM t").to_arrow()
        ar.append(time.perf_counter() - t)
        assert tbl is not None and tbl.num_rows == 100000
    except Exception as e:  # noqa: BLE001
        ar = [repr(e)[:100]]
        break
emit(
    what="read_100000_seconds",
    list_of_dicts=round(statistics.median(ld), 4),
    list_range=[round(min(ld), 4), round(max(ld), 4)],
    arrow=(round(statistics.median(ar), 4) if ar and not isinstance(ar[0], str) else ar),
)
db.close()
shutil.rmtree(work, ignore_errors=True)
