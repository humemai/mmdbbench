# writer.py: run it, then kill -9 it once it prints "edges flushed"
import arcadedb as ab, sys
db = ab.create_database(sys.argv[1])
for s in ("CREATE VERTEX TYPE V", "CREATE PROPERTY V.id INTEGER", "CREATE INDEX ON V (id) UNIQUE", "CREATE EDGE TYPE E", "CREATE PROPERTY E.eid INTEGER"):
    db.command("sql", s)
gb = db.graph_batch()                       # default commit_every=1000
rids = gb.create_vertices("V", [{"id": i} for i in range(10_000)])
for e0 in range(0, 20_000, 5_000):
    gb.new_edges([rids[(i * 7) % 10_000] for i in range(e0, e0 + 5_000)], "E",
                 [rids[(i * 13 + 1) % 10_000] for i in range(e0, e0 + 5_000)],
                 [{"eid": i} for i in range(e0, e0 + 5_000)])
    gb.flush()
print("edges flushed", flush=True)
import time; time.sleep(3600)                # kill -9 here; close() is never reached
