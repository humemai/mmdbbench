"""Untimed: dump find_nearest results (rid, score) for a fixed multi-bucket data set; the same file runs on both wheels and on any source tree (PYTHONPATH)."""
import json, os, sys, tempfile
import numpy as np
import arcadedb_embedded as adb
out = sys.argv[1]
buckets = int(sys.argv[2]) if len(sys.argv) > 2 else 4
d = tempfile.mkdtemp()
db = adb.create_database(os.path.join(d, "p"))
db.command("sql", f"CREATE VERTEX TYPE Doc BUCKETS {buckets}")
db.command("sql", "CREATE PROPERTY Doc.id INTEGER")
db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
rng = np.random.default_rng(7)
N, DIM = 600, 16
vecs = rng.standard_normal((N, DIM)).astype(np.float32)
with db.transaction():
    for i in range(N):
        db.command("sql", "INSERT INTO Doc SET id = ?, embedding = ?", i, vecs[i].tolist())
idx = db.create_vector_index("Doc", "embedding", dimensions=DIM, id_property="id")
res = {}
for k in (1, 5, 10, 50):
    for q in range(30):
        hits = idx.find_nearest(rng.standard_normal(DIM).astype(np.float32), k=k)
        res[f"k{k}q{q}"] = [(h.get("id"), h.get_rid(), repr(float(s))) for h, s in hits]
hit = idx.find_nearest(vecs[3], k=3)
res["shape"] = {"type": type(hit[0][0]).__name__, "has_vec": hit[0][0].has_property("embedding"), "names": list(hit[0][0].get_property_names()), "vec_len": len(hit[0][0].get("embedding")), "to_dict_keys": list(hit[0][0].to_dict())}
json.dump(res, open(out, "w"))
print("buckets", buckets, "wrote", out, res["shape"])
db.close()
