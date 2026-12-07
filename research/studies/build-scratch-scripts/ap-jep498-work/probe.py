import os, sys, arcadedb
d = sys.argv[1]
extra = sys.argv[2:]
db = arcadedb.create_database(os.path.join(d, "db"))
db.command("sql", "CREATE VERTEX TYPE Doc")
db.command("sql", "CREATE PROPERTY Doc.embedding ARRAY_OF_FLOATS")
idx = db.create_vector_index("Doc", "embedding", dimensions=3, quantization="PRODUCT")
vs = [[1.0, 0.0, 0.0], [0.9, 0.1, 0.0], [0.8, 0.2, 0.0]] + [[0.01, ((i % 16) + 1) / 10.0, (((i // 16) % 16) + 1) / 10.0] for i in range(256)]
with db.transaction():
    for v in vs:
        db.command("sql", "INSERT INTO Doc SET embedding = ?", arcadedb.to_java_float_array(v))
idx.build_graph_now()
db.close()
import time
with arcadedb.open_database(os.path.join(d, "db")) as db:
    for _ in range(100):
        r = db.query("sql", "SELECT vectorNeighbors('Doc[embedding]', [1.0,0.0,0.0], 1) as res").to_list()
        if r[0].get("res"): break
        time.sleep(0.1)
print("done", r[0].get("res") is not None)
