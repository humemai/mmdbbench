# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 2a/2b: materialize after db.close() (#117 behaviour) and KeyboardInterrupt (real SIGINT from a timer thread) during a large conversion.
import os, signal, threading, time, random, arcadedb_embedded as adb, pyarrow as pa
from common import *
ROWS = 1_000_000
path = fresh("2a")
db = adb.create_database(path); db.command("sql", "CREATE DOCUMENT TYPE T")
db.insert_arrow("T", pa.table({"id": pa.array(range(ROWS), pa.int64()), "s": pa.array([f"s{i:08d}" for i in range(ROWS)]),
                               "x": pa.array([i * 0.5 for i in range(ROWS)])}), batch_size=50_000)
M = {"to_arrow": lambda r: r.to_arrow(batch_size=10_000), "to_polars": lambda r: r.to_polars(batch_size=10_000),
     "to_dataframe": lambda r: r.to_dataframe(), "to_columns": lambda r: r.to_columns(batch_size=10_000)}
# 2a: after close
small = db.query("sql", "SELECT FROM T LIMIT 50")
mats = {}
for name, fn in M.items():
    rs = db.query("sql", "SELECT FROM T LIMIT 50")
    mats[name] = fn(rs)           # materialized before the close: the table is plain Python memory
    rs2 = db.query("sql", "SELECT FROM T LIMIT 50")
    M_after = rs2                  # unread result set, read after close below
    globals()["rs_" + name] = rs2
db.close()
for name, fn in M.items():
    try:
        fn(globals()["rs_" + name]); res(f"2a.{name}.after_close_unread", "FAIL", "returned data from a closed database")
    except adb.ArcadeDBError as e:
        res(f"2a.{name}.after_close_unread", "PASS" if "closed" in str(e).lower() else "FAIL", f"ArcadeDBError: {str(e)[:100]}")
    except BaseException as e:
        res(f"2a.{name}.after_close_unread", "FAIL", f"{type(e).__name__} (not ArcadeDBError): {str(e)[:100]}")
    m = mats[name]
    n = m.num_rows if name == "to_arrow" else (m.height if name == "to_polars" else (len(m) if name == "to_dataframe" else len(next(iter(m.values())))))
    res(f"2a.{name}.table_survives_close", "PASS" if n == 50 else "FAIL", f"{n} rows still usable after close")
# 2b: SIGINT during conversion
db = adb.open_database(path)
random.seed(3)
for name, fn in M.items():
    outcomes = []
    for trial in range(5):
        delay = random.uniform(0.05, 0.6)
        t = threading.Timer(delay, lambda: os.kill(os.getpid(), signal.SIGINT)); t0 = time.time()
        rs = db.query("sql", "SELECT FROM T")
        try:
            t.start(); fn(rs); outcomes.append(f"completed-in-{time.time()-t0:.2f}s(signal-pending)")
            t.cancel()
            try: time.sleep(0.05)        # a signal that arrived late is delivered here
            except KeyboardInterrupt: outcomes[-1] += "+late-KI"
        except KeyboardInterrupt:
            outcomes.append(f"KI@{time.time()-t0:.2f}s")
        except BaseException as e:
            outcomes.append(f"{type(e).__name__}:{str(e)[:60]}")
        finally:
            t.cancel()
        try:
            c = count(db, "T"); ok = c == ROWS
        except BaseException as e:
            ok = False; outcomes[-1] += f" DB-UNUSABLE:{type(e).__name__}:{str(e)[:60]}"
        if not ok: outcomes[-1] += " COUNT-WRONG"
        try: rs.close()
        except BaseException as e: outcomes[-1] += f" close:{type(e).__name__}"
    bad = [o for o in outcomes if "UNUSABLE" in o or "WRONG" in o or "Error" in o and "KI" not in o]
    res(f"2b.{name}.sigint", "FAIL" if bad else "PASS", " | ".join(outcomes))
c = count(db, "T"); db.close()
res("2b.db_usable_and_closes", "PASS" if c == ROWS else "FAIL", f"count={c}")
