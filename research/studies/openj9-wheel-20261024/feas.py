import os, sys, tempfile, time, random, shutil
import numpy as np
import arcadedb_embedded as adb, jpype
d = tempfile.mkdtemp(prefix="feas-", dir=os.path.expanduser("~/build-scratch/openj9"))
db = adb.create_database(os.path.join(d, "db"))
S = jpype.JClass("java.lang.System"); MX = jpype.JClass("java.lang.management.ManagementFactory")
print("VM", S.getProperty("java.vm.name"), S.getProperty("java.vm.version"), "| home", S.getProperty("java.home")[-60:])
print("GC", [str(g.getName()) for g in MX.getGarbageCollectorMXBeans()])
print("SQL", db.query("sql", "SELECT 1+1 AS x").to_list()[0]["x"])
db.command("sql", "CREATE VERTEX TYPE P"); db.command("sql", "CREATE EDGE TYPE K"); db.command("sql", "CREATE PROPERTY P.id INTEGER")
with db.transaction():
    for i in range(5): db.command("sql", "CREATE VERTEX P SET id=?", i).close()
    db.command("sql", "CREATE EDGE K FROM (SELECT FROM P WHERE id=0) TO (SELECT FROM P WHERE id=1)").close()
print("CYPHER", db.query("opencypher", "MATCH (a:P)-[:K]->(b) RETURN a.id AS a, b.id AS b").to_list())
print("INCUBATOR_MODULE_IN_BOOT_LAYER", [str(m) for m in jpype.JClass("java.lang.ModuleLayer").boot().modules() if "incubator" in str(m)])
try:
    VP = jpype.JClass("io.github.jbellis.jvector.vector.VectorizationProvider")
    print("JVECTOR_PROVIDER", str(VP.getInstance().getClass().getName()))
except Exception as e: print("JVECTOR_PROVIDER error", repr(e)[:200])
# vector index build + search
N, D = 5000, 64
rng = np.random.default_rng(1); X = rng.standard_normal((N, D)).astype(np.float32); X /= np.linalg.norm(X, axis=1, keepdims=True)
db.command("sql", "CREATE VERTEX TYPE Doc"); db.command("sql", "CREATE PROPERTY Doc.id INTEGER"); db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
with db.transaction():
    for i in range(N): db.command("sql", "INSERT INTO Doc SET id=?, embedding=?", i, X[i].tolist()).close()
t = time.perf_counter(); db.create_vector_index("Doc", "embedding", dimensions=D, distance_function="cosine", quantization="NONE"); tb = time.perf_counter() - t
hit = 0; Q = 50
for q in range(Q):
    qv = X[q * 7 % N] + 0.01 * rng.standard_normal(D).astype(np.float32); qv = qv / np.linalg.norm(qv)
    want = int(np.argmax(X @ qv))
    rs = db.query("sql", "SELECT vectorNeighbors('Doc[embedding]', " + str([float(x) for x in qv]) + ", 1) AS res").to_list()
    r = rs[0]["res"]; got = r[0]
    try: gid = int(got["id"]) if isinstance(got, dict) else None
    except Exception: gid = None
    if gid is None:
        try: gid = int(got[0].get("id"))
        except Exception: gid = None
    hit += (gid == want)
print(f"VECTOR build_ms={tb*1000:.0f} top1_match={hit}/{Q} sample={str(rs[0]['res'])[:120]}")
# micro: jvector dot product (SIMD vs scalar) x 2e6 on 128 dims
try:
    VU = jpype.JClass("io.github.jbellis.jvector.vector.VectorizationProvider").getInstance().getVectorUtilSupport()
    a = jpype.JClass("io.github.jbellis.jvector.vector.VectorizationProvider").getInstance().getVectorTypeSupport()
    v1 = a.createFloatVector(jpype.JArray(jpype.JFloat)(np.random.rand(128).astype(np.float32).tolist())); v2 = a.createFloatVector(jpype.JArray(jpype.JFloat)(np.random.rand(128).astype(np.float32).tolist()))
    for rep in range(3):
        t = time.perf_counter(); s = 0.0
        for _ in range(300000): s += VU.dotProduct(v1, v2)
        print(f"MICRO dotProduct128 x300k rep{rep}: {(time.perf_counter()-t)*1000:.0f} ms (includes JPype call cost)")
except Exception as e: print("MICRO error", repr(e)[:300])
db.close(); shutil.rmtree(d, ignore_errors=True); sys.stdout.flush(); os._exit(0)
