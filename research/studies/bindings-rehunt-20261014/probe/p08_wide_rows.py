"""Very wide rows: to_list() through TypedRows batches 1000 rows into one JSON text.
usage: p08_wide_rows.py HEAP_MB ROWS ROW_KB"""
import sys, time, resource
heap, rows, kb = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
import arcadedb_embedded as arcade
from arcadedb_embedded.jvm import start_jvm
import os, shutil
start_jvm(heap_size=f"{heap}m", jvm_args="-XX:MaxDirectMemorySize=256m")
path = os.path.expanduser("~/build-scratch/rehunt/dbs/p08")
shutil.rmtree(path, ignore_errors=True)
db = arcade.create_database(path)
db.command("sql", "CREATE DOCUMENT TYPE W")
blob = "x" * (kb * 1024)
for start in range(0, rows, 20):
    with db.transaction():
        for i in range(start, min(rows, start + 20)):
            d = db.new_document("W"); d.set("i", i); d.set("s", blob); d.save()
def attempt(name, fn):
    t = time.time()
    try:
        out = fn()
        print(f"{name}: ok {len(out)} rows, {time.time()-t:.1f}s, maxrss {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024} MB")
    except Exception as e:
        print(f"{name}: {type(e).__name__}: {str(e)[:150]}")
attempt("per-row  [r.to_dict() for r in rs]", lambda: [r.to_dict() for r in db.query("sql", "SELECT FROM W")])
attempt("iter_dicts (1 row per crossing)  ", lambda: list(db.query("sql", "SELECT FROM W").iter_dicts()))
from arcadedb_embedded import results
def old_to_list():
    saved = results._BRIDGE_CLASSES.get("TypedRows")
    results._BRIDGE_CLASSES["TypedRows"] = None   # the pre-#286 route: RowAccess.nextRows, engine objects converted in Python
    try:
        return db.query("sql", "SELECT FROM W").to_list()
    finally:
        results._BRIDGE_CLASSES.pop("TypedRows", None)
attempt("to_list via RowAccess (pre-#286)  ", old_to_list)
attempt("to_list (1000-row batches)        ", lambda: db.query("sql", "SELECT FROM W").to_list())
attempt("to_json_list (10000-row batches)  ", lambda: db.query("sql", "SELECT FROM W").to_json_list())
db.close()
