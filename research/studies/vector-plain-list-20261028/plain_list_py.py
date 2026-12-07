# The Python side of PlainList.java (2026-10-28): a plain Python list as the SQL parameter of an ARRAY_OF_FLOATS property, then an LSM_VECTOR index.
# In Java a List<Double> is stored as float[] and indexed (out/wheel-26.10.2.txt); the 26.10.2.post1 smoke (8 dims, a VERTEX type) logged SEVERE
# "Expected float array ..." per record instead. Cases: VERTEX and DOCUMENT types, 8 and 64 dims (arcadedb-python #107's buffer path starts at 32 floats).
# Prints, per case, whether vectorNeighbors finds the first row's own vector; run_py.sh counts the SEVERE lines per case from the MARK lines.
import random
import shutil
import sys

import arcadedb_embedded as arcadedb

path, n = sys.argv[1], int(sys.argv[2])
shutil.rmtree(path, ignore_errors=True)
db = arcadedb.create_database(path)
try:
    rnd = random.Random(7)
    for kind in ("VERTEX", "DOCUMENT"):
        for dim in (8, 64):
            t = f"T{kind[0]}{dim}"
            print(f"MARK case {t} start", flush=True)
            db.command("sql", f"CREATE {kind} TYPE {t} BUCKETS 1")
            db.command("sql", f"CREATE PROPERTY {t}.embedding ARRAY_OF_FLOATS")
            first = None
            with db.transaction():
                for i in range(n):
                    v = [rnd.gauss(0, 1) for _ in range(dim)]
                    first = first or v
                    db.command("sql", f"INSERT INTO {t} SET embedding = ?", v)
            db.command("sql", f'CREATE INDEX ON {t} (embedding) LSM_VECTOR METADATA {{"dimensions": {dim}, "similarity": "EUCLIDEAN"}}')
            rows = list(db.query("sql", f"SELECT count(*) AS c FROM (SELECT expand(vectorNeighbors('{t}[embedding]', ?, 1)))", arcadedb.to_java_float_array(first)))
            found = rows[0].get("c") if rows else None
            print(f"MARK case {t} end kind={kind} dim={dim} neighbours_found={found}", flush=True)
finally:
    db.close()
print(f"RESULT arcadedb_embedded {arcadedb.__version__}", flush=True)
