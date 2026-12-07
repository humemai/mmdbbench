# Does a Python VectorIndex fetched before a SQL REBUILD INDEX still work afterwards? (2026-10-28) The engine replaces the index object on REBUILD INDEX
# (Capability.java run r2), so a wrapper holding the old Java object may be stale. Prints what find_nearest and get_stats do on the old and on a re-fetched wrapper.
import random
import shutil
import sys

import arcadedb_embedded as arcadedb

path, n = sys.argv[1], int(sys.argv[2])
shutil.rmtree(path, ignore_errors=True)
db = arcadedb.create_database(path)
try:
    db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 1")
    db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
    rnd = random.Random(7)
    with db.transaction():
        for _ in range(n):
            db.command("sql", "INSERT INTO Doc SET embedding = ?", arcadedb.to_java_float_array([rnd.gauss(0, 1) for _ in range(16)]))
    old = db.create_vector_index("Doc", "embedding", dimensions=16)
    q = [0.1] * 16
    print("RESULT before rebuild: find_nearest", len(old.find_nearest(q, k=5)), "rows; totalVectors", old.get_stats().get("totalVectors"), flush=True)
    db.command("sql", "REBUILD INDEX `Doc[embedding]`")
    for label, idx in (("old wrapper", old), ("re-fetched", db.schema.get_vector_index("Doc", "embedding"))):
        try:
            print("RESULT after rebuild,", label + ": find_nearest", len(idx.find_nearest(q, k=5)), "rows; totalVectors", idx.get_stats().get("totalVectors"), flush=True)
        except Exception as e:
            print("RESULT after rebuild,", label + ": ERROR", type(e).__name__, str(e).splitlines()[0][:200], flush=True)
finally:
    db.close()
    shutil.rmtree(path, ignore_errors=True)   # the probe database only (the path passed as argv[1])
print("RESULT arcadedb_embedded", arcadedb.__version__, flush=True)
