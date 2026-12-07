import os, tempfile, json
import numpy as np
import arcadedb_embedded as adb
d = tempfile.mkdtemp()
db = adb.create_database(os.path.join(d, "p"))
db.command("sql", "CREATE VERTEX TYPE Doc BUCKETS 4")
db.command("sql", "CREATE PROPERTY Doc.id INTEGER")
db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
rng = np.random.default_rng(7)
vecs = rng.standard_normal((200, 8)).astype(np.float32)
with db.transaction():
    for i in range(200):
        db.command("sql", "INSERT INTO Doc SET id = ?, name = ?, embedding = ?", i, f"n{i}", vecs[i].tolist())
idx = db.create_vector_index("Doc", "embedding", dimensions=8, id_property="id")
name = idx._shim._name if hasattr(idx, "_shim") else idx.get_metadata()["index_name"]
q = vecs[5].tolist()
variants = {
 "E star-not": ("SELECT *, !embedding, !record FROM (SELECT expand(vectorNeighbors(?, ?, ?)))", ()),
 "F exclude+rid": ("SELECT record.exclude('embedding') AS record, @rid AS rid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?)))", ()),
 "G exclude param": ("SELECT record.exclude(?) AS record, @rid AS rid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?)))", ("embedding",)),
 "H record.@rid": ("SELECT record.exclude('embedding') AS record, record.@rid AS rid, distance FROM (SELECT expand(vectorNeighbors(?, ?, ?)))", ()),
}
for label, (sql, pre) in variants.items():
    try:
        rows = db.query("sql", sql, *pre, name, q, 2).to_list()
        r = rows[0]
        print("==", label, "| keys:", list(r), "| record keys:", list(r["record"]) if isinstance(r.get("record"), dict) else type(r.get("record")).__name__)
        print("   ", {k: (v if not isinstance(v, (list, dict)) else type(v).__name__ + str(len(v))) for k, v in r.items()})
    except Exception as e:
        print("==", label, "FAILED", type(e).__name__, str(e)[:200])
db.close()
