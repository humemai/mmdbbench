# Does create_vector_index (build_graph_now=True, the default) build the graph twice on a populated type? (2026-10-28) The user's path: the released
# wheel, a type loaded first, the index created after (the bulk-load order). The engine's own "Building JVector graph index" lines between the MARK lines
# count the graph builds; run_py.sh counts them.
import random
import shutil
import sys
import time

import arcadedb_embedded as arcadedb

path, n, dim, build_now = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4] == "default"
shutil.rmtree(path, ignore_errors=True)
db = arcadedb.create_database(path)
try:
    db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1")
    db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
    rnd = random.Random(7)
    for s in range(0, n, 5000):
        with db.transaction():
            for _ in range(s, min(n, s + 5000)):
                db.command("sql", "INSERT INTO Doc SET embedding = ?", arcadedb.to_java_float_array([rnd.gauss(0, 1) for _ in range(dim)]))
    print("MARK create_vector_index start", flush=True)
    t = time.perf_counter()
    db.create_vector_index("Doc", "embedding", dimensions=dim, build_graph_now=build_now)
    print(f"MARK create_vector_index end {time.perf_counter() - t:.2f} s build_graph_now={build_now}", flush=True)
finally:
    db.close()
print(f"RESULT arcadedb_embedded {arcadedb.__version__}", flush=True)
