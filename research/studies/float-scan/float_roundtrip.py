"""Read a FLOAT property back through the bindings, then look the row up by the value read, with and without an index."""
import tempfile

import arcadedb_embedded as arcadedb

with tempfile.TemporaryDirectory(dir="$BUILD_SCRATCH") as d:
    with arcadedb.create_database(d + "/db") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.f FLOAT")
        db.command("sql", "CREATE PROPERTY T.g FLOAT")
        db.command("sql", "CREATE INDEX ON T (f) NOTUNIQUE")
        with db.transaction():
            for i, x in enumerate([0.1, 1 / 3, 3.14159, 2.5]):
                db.command("sql", "INSERT INTO T SET k = ?, f = ?, g = ?", i, x, x)
        for row in db.query("sql", "SELECT k, f, g FROM T ORDER BY k").to_list():
            f, g = row["f"], row["g"]
            by_index = [r["k"] for r in db.query("sql", "SELECT k FROM T WHERE f = ?", f).to_list()]
            by_scan = [r["k"] for r in db.query("sql", "SELECT k FROM T WHERE g = ?", g).to_list()]
            print(f"RESULT k={row['k']} read back f={f!r} g={g!r} ({type(g).__name__}): WHERE f = ? (indexed) {by_index}, WHERE g = ? (no index) {by_scan}")
