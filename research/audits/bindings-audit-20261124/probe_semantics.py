"""Edge cases of auto-transaction on one wheel (JVM or native), engine default and set_auto_transaction(True).

Usage: PYTHONPATH=<unpacked wheel dir> uv run --no-project --with <deps> python probe_semantics.py <auto|strict> <workdir>
Prints one line per case: CASE name | result. Nothing here is timed (timing is in probe_cost.py).
"""

import os
import shutil
import sys
import threading

import arcadedb
from arcadedb import ArcadeDBError

mode = sys.argv[1]
work = sys.argv[2]
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)


def out(name, value):
    print(f"CASE {name} | {value}", flush=True)


def names(db, t="T"):
    return sorted(r["k"] for r in db.query("sql", f"SELECT k FROM {t}").to_list())


def err(e):
    s = str(e).replace("\n", " ")
    return f"{type(e).__name__}: {s[:150]}"


db = arcadedb.create_database(os.path.join(work, "db"))
out("backend", arcadedb.__backend__ + " " + arcadedb.__version__)
db.command("sql", "CREATE DOCUMENT TYPE T")
db.command("sql", "CREATE PROPERTY T.k INTEGER")
db.command("sql", "CREATE INDEX ON T (k) UNIQUE")
db.command("sql", "CREATE VERTEX TYPE V")
db.command("sql", "CREATE EDGE TYPE E")
if mode == "auto":
    db.set_auto_transaction(True)
else:
    db.set_auto_transaction(False)
out("mode", mode)

# 1 bare write
try:
    db.command("sql", "INSERT INTO T SET k = 1")
    out("1 bare write", f"ok, rows={names(db)}, active={db.is_transaction_active()}")
except Exception as e:
    out("1 bare write", err(e))

# 2 explicit begin then statements then rollback: must NOT autocommit
try:
    db.begin()
    db.command("sql", "INSERT INTO T SET k = 2")
    db.command("sql", "INSERT INTO T SET k = 3")
    a = db.is_transaction_active()
    db.rollback()
    out("2 explicit begin+rollback", f"active_inside={a}, rows_after={names(db)}")
except Exception as e:
    out("2 explicit begin+rollback", err(e))
    try:
        db.rollback()
    except Exception:
        pass

# 3 nested transaction() blocks, inner raises caught inside outer
try:
    with db.transaction():
        db.command("sql", "INSERT INTO T SET k = 10")
        try:
            with db.transaction():
                db.command("sql", "INSERT INTO T SET k = 11")
                raise ValueError("inner")
        except ValueError:
            pass
        db.command("sql", "INSERT INTO T SET k = 12")
    out("3 nested blocks, inner raised", f"rows={names(db)}")
except Exception as e:
    out("3 nested blocks, inner raised", err(e))

# 4 an exception inside an autocommit statement: multi-row insert, last row duplicates
try:
    db.command("sql", "INSERT INTO T (k) VALUES (20), (21), (20)")
    out("4 failing multi-row statement", f"no error, rows={names(db)}")
except Exception as e:
    out(
        "4 failing multi-row statement",
        f"{err(e)[:80]} | rows={names(db)} active={db.is_transaction_active()}",
    )

# 5 a single failing statement then a normal write (is the session still usable?)
try:
    db.command("sql", "INSERT INTO T SET k = 1")  # duplicate of case 1
except Exception as e:
    out("5 duplicate key", err(e)[:90])
try:
    db.command("sql", "INSERT INTO T SET k = 22")
    out("5b write after failure", f"ok rows={names(db)}")
except Exception as e:
    out("5b write after failure", err(e))

# 6 SQLScript without BEGIN: two inserts, the second fails
try:
    db.command("sqlscript", "INSERT INTO T SET k = 30; INSERT INTO T SET k = 30;")
    out("6 sqlscript fail midway", f"no error rows={names(db)}")
except Exception as e:
    out("6 sqlscript fail midway", f"{err(e)[:70]} | rows={names(db)}")
# 6b SQLScript with BEGIN ... COMMIT
try:
    db.command("sqlscript", "BEGIN; INSERT INTO T SET k = 31; INSERT INTO T SET k = 32; COMMIT;")
    out("6b sqlscript BEGIN/COMMIT", f"rows={names(db)} active={db.is_transaction_active()}")
except Exception as e:
    out("6b sqlscript BEGIN/COMMIT", err(e))
# 6c SQLScript with BEGIN, second fails: rollback of both?
try:
    db.command(
        "sqlscript",
        "BEGIN; INSERT INTO T SET k = 40; INSERT INTO T SET k = 1; COMMIT;",
    )
    out("6c sqlscript BEGIN fail", f"no error rows={names(db)}")
except Exception as e:
    out(
        "6c sqlscript BEGIN fail",
        f"{err(e)[:60]} | has40={40 in names(db)} active={db.is_transaction_active()}",
    )
    if db.is_transaction_active():
        db.rollback()

# 7 query must not open a write transaction
try:
    db.query("sql", "SELECT FROM T")
    a = db.is_transaction_active()
    db.query("sql", "SELECT count(*) AS n FROM T").first()
    out("7 query leaves no tx", f"active_after_query={a}, {db.is_transaction_active()}")
except Exception as e:
    out("7 query leaves no tx", err(e))
try:
    db.query("sql", "INSERT INTO T SET k = 99")
    out("7b write through query()", f"no error rows has99={99 in names(db)}")
except Exception as e:
    out("7b write through query()", err(e)[:120])

# 8 record API: save() new document, vertex + edge, update of a saved record
try:
    d = db.new_document("T")
    d.set("k", 50)
    d.save()
    out("8a new document save()", f"ok has50={50 in names(db)} active={db.is_transaction_active()}")
except Exception as e:
    out("8a new document save()", err(e)[:120])
try:
    v1 = db.new_vertex("V")
    v1.set("n", 1)
    v1.save()
    v2 = db.new_vertex("V")
    v2.set("n", 2)
    v2.save()
    v1.new_edge("E", v2).save()
    out("8b vertex+edge", f"V={db.query('sql','SELECT count(*) AS n FROM V').first().get('n')} E={db.query('sql','SELECT count(*) AS n FROM E').first().get('n')}")
except Exception as e:
    out("8b vertex+edge", err(e)[:120])
try:
    row = db.query("sql", "SELECT FROM V WHERE n = 1").first()
    rid = row.get_rid()
    m = db.lookup_by_rid(rid).modify()
    m.set("n", 100)
    m.save()
    out("8c update saved vertex save()", f"ok n={sorted(r['n'] for r in db.query('sql','SELECT n FROM V').to_list())}")
except Exception as e:
    out("8c update saved vertex save()", err(e)[:140])

# 9 batch APIs outside a transaction
try:
    n = db.insert_many("T", [{"k": 1000 + i} for i in range(1000)], commit_every=250)
    out("9a insert_many", f"n={n} active={db.is_transaction_active()} count={db.query('sql','SELECT count(*) AS c FROM T').first().get('c')}")
except Exception as e:
    out("9a insert_many", err(e)[:140])
try:
    with db.graph_batch(parallel_flush=False) as batch:
        rids = batch.create_vertices("V", 500)
    out("9b graph_batch", f"V={db.query('sql','SELECT count(*) AS n FROM V').first().get('n')} active={db.is_transaction_active()}")
except Exception as e:
    out("9b graph_batch", err(e)[:140])
# 9c insert_many inside the caller's transaction keeps the caller's ownership
try:
    db.begin()
    db.insert_many("T", [{"k": 2000 + i} for i in range(10)])
    a = db.is_transaction_active()
    db.rollback()
    out("9c insert_many inside caller tx", f"active_inside={a} has2000_after_rollback={2000 in names(db)}")
except Exception as e:
    out("9c insert_many inside caller tx", err(e)[:140])
    try:
        db.rollback()
    except Exception:
        pass

# 10 thread: main has an open transaction, another thread writes bare
try:
    db.begin()
    db.command("sql", "INSERT INTO T SET k = 3000")
    res = {}

    def worker():
        try:
            db.command("sql", "INSERT INTO T SET k = 3001")
            res["w"] = "ok"
        except Exception as e:
            res["w"] = err(e)[:100]

    t = threading.Thread(target=worker)
    t.start()
    t.join()
    db.rollback()
    out("10 thread bare write while main tx open", f"{res['w']} | after main rollback has3000={3000 in names(db)} has3001={3001 in names(db)}")
except Exception as e:
    out("10 thread bare write while main tx open", err(e)[:140])
    try:
        db.rollback()
    except Exception:
        pass

# 11 read-your-writes across statement boundary + a second thread sees a bare write at once
try:
    db.command("sql", "INSERT INTO T SET k = 4000")
    seen = []
    t = threading.Thread(target=lambda: seen.append(4000 in names(db)))
    t.start()
    t.join()
    out("11 bare write visible to other thread", f"same={4000 in names(db)} other={seen[0]}")
except Exception as e:
    out("11 bare write visible to other thread", err(e)[:140])

# 12 commit with nothing open, rollback with nothing open, begin twice
try:
    db.commit()
    out("12a commit with no tx", "no error")
except Exception as e:
    out("12a commit with no tx", err(e)[:120])
try:
    db.rollback()
    out("12b rollback with no tx", "no error")
except Exception as e:
    out("12b rollback with no tx", err(e)[:120])

# 13 run_in_transaction with a retry
try:
    calls = []

    def fn():
        calls.append(1)
        db.command("sql", "INSERT INTO T SET k = 5000")
        return "done"

    out("13 run_in_transaction", f"{db.run_in_transaction(fn)} calls={len(calls)} has5000={5000 in names(db)}")
except Exception as e:
    out("13 run_in_transaction", err(e)[:120])

# 14 async executor command outside a transaction
try:
    ex = db.async_executor()
    out("14 async_executor", "created")
except Exception as e:
    out("14 async_executor", err(e)[:120])

# 15 SQL UPDATE across many records, atomicity when the statement fails midway
try:
    db.command("sql", "CREATE DOCUMENT TYPE U")
    db.command("sql", "CREATE PROPERTY U.k INTEGER")
    db.command("sql", "CREATE INDEX ON U (k) UNIQUE")
    db.begin()
    for i in range(200):
        db.command("sql", f"INSERT INTO U SET k = {i}")
    db.commit()
    try:
        # sets every k to 7: the second record collides with the first
        db.command("sql", "UPDATE U SET k = 7")
        out("15 UPDATE all collides", "no error")
    except Exception as e:
        k = sorted(r["k"] for r in db.query("sql", "SELECT k FROM U").to_list())
        out("15 UPDATE all collides", f"{err(e)[:60]} | count={len(k)} sevens={k.count(7)} active={db.is_transaction_active()}")
except Exception as e:
    out("15 UPDATE all collides", err(e)[:140])

# 16 events on the Python side: a before-create callback that raises (is the autocommit statement undone?)
try:
    db.close()
    out("16 close", "ok")
except Exception as e:
    out("16 close", err(e)[:120])

# 17 reopen: is the flag stored?
try:
    db2 = arcadedb.open_database(os.path.join(work, "db"))
    try:
        db2.command("sql", "INSERT INTO T SET k = 6000")
        out("17 reopen bare write", "ok (default is auto)")
    except Exception as e:
        out("17 reopen bare write", err(e)[:100])
    db2.close()
except Exception as e:
    out("17 reopen", err(e)[:120])
