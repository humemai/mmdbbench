import sys, tempfile, os
import arcadedb_embedded as arcadedb
print("import ok", getattr(arcadedb, "__version__", ""))
d = tempfile.mkdtemp()
with arcadedb.create_database(os.path.join(d, "smoke")) as db:
    with db.transaction():
        db.command("sql", "CREATE VERTEX TYPE Product")
        db.command("sql", "CREATE PROPERTY Product.pid INTEGER")
        db.command("sql", "CREATE PROPERTY Product.embedding ARRAY_OF_FLOATS")
        db.command("sql", "CREATE INDEX ON Product (embedding) LSM_VECTOR METADATA {\"dimensions\": 3, \"similarity\": \"EUCLIDEAN\"}")
    with db.transaction():
        for i in range(5):
            db.command("sql", "CREATE VERTEX Product SET pid = ?, embedding = ?", i, [float(i), 0.0, 1.0])
    print("sql count:", list(db.query("sql", "SELECT count(*) AS c FROM Product"))[0].get("c"))
    print("cypher:", [r.get("n") for r in db.query("opencypher", "MATCH (p:Product) RETURN count(p) AS n")])
    rows = list(db.query("sql", "SELECT pid FROM (SELECT expand(vectorNeighbors('Product[embedding]', ?, ?)))", [1.0, 0.0, 1.0], 2))
    print("vector nearest:", sorted(r.get("pid") for r in rows))
    assert len(rows) == 2
print("SMOKE OK")
