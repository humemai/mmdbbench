import os, sys, tempfile, time
t0 = float(sys.argv[2])  # wall start stamped by the launcher
import arcadedb_embedded as a
db = a.create_database(os.path.join(sys.argv[1], "cold_%d" % os.getpid()))
r = db.query("sql", "SELECT 1 AS x").to_list()
assert r[0]["x"] == 1
print("COLD %.3f" % (time.time() - t0), flush=True)
os._exit(0)
