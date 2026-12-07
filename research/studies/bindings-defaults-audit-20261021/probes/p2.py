import os, sys, tempfile, numpy as np, traceback
import arcadedb_embedded as adb
from arcadedb_embedded import to_java_float_array
N, D = 3000, 32
rng = np.random.default_rng(0); X = rng.standard_normal((N, D)).astype("float32")
def run(tag, meta_json, helper=None):
    d = tempfile.mkdtemp(prefix="p2_", dir=os.environ["AUD"])
    db = adb.create_database(os.path.join(d, "db"))
    try:
        db.command("sql", "CREATE VERTEX TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER")
        db.command("sql", "CREATE PROPERTY Doc.v ARRAY_OF_FLOATS")
        if helper is not None:
            helper(db)
        else:
            db.command("sql", f"CREATE INDEX ON Doc (v) LSM_VECTOR METADATA {meta_json}")
        with db.transaction():
            for i in range(N):
                db.command("sql", "INSERT INTO Doc SET id=?, v=?", i, to_java_float_array(X[i].tolist()))
        idx = db.schema.get_vector_index("Doc","v") if hasattr(db.schema,"get_vector_index") else None
        r = db.query("sql","SELECT vectorNeighbors('Doc[v]', ?, 5, 100) as res", to_java_float_array(X[0].tolist())).to_list()
        print(tag, "SEARCH_OK hits=", len(r[0].get("res")), flush=True)
        m = db.query("sql","SELECT indexes FROM (SELECT expand(indexes) FROM schema:types WHERE name='Doc')")
        try:
            for row in db.query("sql","SELECT name, typeName, properties, metadata FROM schema:indexes").to_list():
                print(tag, "IDX", {k: str(row.get(k)) for k in ("name","metadata")}, flush=True)
        except Exception as e: print(tag, "idxinfo", e)
    except BaseException as e:
        print(tag, "FAIL", type(e).__name__, str(e)[:600], flush=True)
    finally:
        try: db.close()
        except Exception: pass
which = sys.argv[1]
if which=="sqldef": run("sqldef", '{"dimensions": 32, "similarity":"EUCLIDEAN"}')
if which=="sqlint8": run("sqlint8", '{"dimensions": 32, "similarity":"EUCLIDEAN","quantization":"INT8"}')
if which=="sqlpq": run("sqlpq", '{"dimensions": 32, "similarity":"EUCLIDEAN","quantization":"PRODUCT","pqClusters":64}')
if which=="sqlpqdef": run("sqlpqdef", '{"dimensions": 32, "similarity":"EUCLIDEAN","quantization":"PRODUCT"}')
if which=="helperdef": run("helperdef", None, lambda db: db.create_vector_index("Doc","v",D,distance_function="euclidean"))
if which=="helperpq": run("helperpq", None, lambda db: db.create_vector_index("Doc","v",D,distance_function="euclidean",quantization="PRODUCT",pq_clusters=64))
if which=="helperbin": run("helperbin", None, lambda db: db.create_vector_index("Doc","v",D,distance_function="euclidean",quantization="BINARY"))
