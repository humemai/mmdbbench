# usage: build.py OUTDIR N [vidindex: none|hash|sorted]
import sys, time, numpy as np, arcadedb_embedded as arcadedb
out, n, vix = sys.argv[1], int(sys.argv[2]), sys.argv[3]
rng = np.random.default_rng(7)
v = rng.standard_normal((n,128)).astype(np.float32); v /= np.linalg.norm(v,axis=1,keepdims=True)
np.save(out + ".npy", v)
db = arcadedb.create_database(out, jvm_kwargs={"heap_size":"4g"})
db.command("sql","CREATE VERTEX TYPE Article"); db.command("sql","CREATE PROPERTY Article.vid INTEGER")
db.command("sql","CREATE PROPERTY Article.embedding ARRAY_OF_FLOATS")
if vix=="hash": db.command("sql","CREATE INDEX ON Article (vid) UNIQUE_HASH")
if vix=="sorted": db.command("sql","CREATE INDEX ON Article (vid) UNIQUE")
with db.graph_batch(batch_size=10000, commit_every=10000, use_wal=True) as gb:
    for s in range(0,n,10000):
        gb.create_vertices("Article",[{"vid":s+j,"embedding":arcadedb.to_java_float_array(v[s+j])} for j in range(min(10000,n-s))])
t=time.time()
db.command("sql",'''CREATE INDEX ON Article (embedding) LSM_VECTOR METADATA { "dimensions": 128, "similarity": "EUCLIDEAN", "maxConnections": 32, "beamWidth": 100, "storeVectorsInGraph": false, "addHierarchy": true }''')
print("index_s", time.time()-t)
db.close()
