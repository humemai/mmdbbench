"""REMOVE WHEN: the global-timer-teardown finding is filed upstream (or dropped). ce_teardown.py DBPATH: with a GraalVM CE native library
(ARCADEDB_NATIVE_LIB), create a database, write one record, close it, then call graal_detach_all_threads_and_tear_down_isolate. Prints
INFO before the teardown and 'RESULT teardown rc=N' if it returns; run it under timeout: a hang ends with the timeout's exit code."""
import sys
import arcadedb
from arcadedb._native import lib as nl

db = arcadedb.create_database(sys.argv[1])
db.command("sql", "CREATE DOCUMENT TYPE T")
with db.transaction():
    db.command("sql", "INSERT INTO T SET x = 1")
db.close()
print("INFO database closed; calling graal_detach_all_threads_and_tear_down_isolate", flush=True)
print(f"RESULT teardown rc={nl._lib.graal_detach_all_threads_and_tear_down_isolate(nl._thread_handle())}", flush=True)
