# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 3e: 40 SIGINT trials during a query that calls a Python function; where does a raw KeyboardInterrupt come from?
import os, signal, threading, time, random, traceback, numpy as np, arcadedb_embedded as adb
from common import *
db = adb.create_database(fresh("p3e")); db.command("sql", "CREATE DOCUMENT TYPE T"); db.insert_columns("T", {"n": np.arange(1_000_000, dtype=np.int64)})
db.register_function("f", lambda x: x + 1); random.seed(2); kinds = {}; samples = []
for trial in range(40):
    t = threading.Timer(random.uniform(0.15, 0.8), lambda: os.kill(os.getpid(), signal.SIGINT)); t.start()
    try: db.query("sql", "SELECT sum(f(n)) AS s FROM T").first(); k = "completed"
    except KeyboardInterrupt as e: k = "raw KeyboardInterrupt"; samples.append("".join(traceback.format_tb(e.__traceback__)[-3:]))
    except adb.ArcadeDBError as e: k = "ArcadeDBError cause=" + type(e.__cause__).__name__
    t.cancel()
    try: time.sleep(0.02)
    except KeyboardInterrupt: k += "+late"
    kinds[k] = kinds.get(k, 0) + 1
    assert count(db, "T") == 1_000_000
res("3e.ki_outcomes", "OBSERVED", str(kinds))
for s_ in samples[:2]: print("SAMPLE TB\n" + s_)
db.close()
