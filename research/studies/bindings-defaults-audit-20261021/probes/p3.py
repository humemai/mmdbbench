import os, sys, tempfile, numpy as np
import arcadedb_embedded as adb
from arcadedb_embedded import to_java_float_array
N, D = 20000, 32
q = sys.argv[1]
rng = np.random.default_rng(1); X = rng.standard_normal((N, D)).astype("float32")
d = tempfile.mkdtemp(prefix="p3_", dir=os.environ["AUD"])
db = adb.create_database(os.path.join(d, "db"))
db.command("sql", "CREATE VERTEX TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.v ARRAY_OF_FLOATS")
meta = '{"dimensions": 32, "similarity":"EUCLIDEAN","quantization":"%s"}' % q
db.command("sql", f"CREATE INDEX ON Doc (v) LSM_VECTOR METADATA {meta}")
with db.transaction():
    for i in range(N):
        db.command("sql", "INSERT INTO Doc SET id=?, v=?", i, to_java_float_array(X[i].tolist()))
ok = err = 0
for i in range(0, 200):
    try:
        r = db.query("sql","SELECT vectorNeighbors('Doc[v]', ?, 10, 200) as res", to_java_float_array(X[i].tolist())).to_list()
        ok += len(r[0].get("res"))>0
    except BaseException as e:
        err += 1
        if err == 1: print(q, "FIRST_ERR", type(e).__name__, str(e)[:500])
print(q, "RESULT ok=", ok, "err=", err, flush=True)
db.close()
