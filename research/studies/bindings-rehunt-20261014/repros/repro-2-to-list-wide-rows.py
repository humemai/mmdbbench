"""ResultSet.to_list() batches 1000 rows into one JSON text, whatever their size: 400 rows of 1 MiB raise
OutOfMemoryError in a 1 GiB heap, where iterating the rows reads them fine (so did to_list() before #286)."""
import os
import tempfile

import arcadedb_embedded as arcade
from arcadedb_embedded.jvm import start_jvm

start_jvm(heap_size="1g")
db = arcade.create_database(os.path.join(tempfile.mkdtemp(prefix="wide-"), "db"))
db.command("sql", "CREATE DOCUMENT TYPE W")
blob = "x" * (1024 * 1024)
for start in range(0, 400, 20):
    with db.transaction():
        for i in range(start, start + 20):
            db.new_document("W").set("i", i).set("s", blob).save()


def attempt(label, read):
    try:
        print(f"{label:36s} {len(read())} rows")
    except Exception as e:
        print(f"{label:36s} {type(e).__name__}: {str(e)[:80]}")


attempt("[r.to_dict() for r in rs]", lambda: [r.to_dict() for r in db.query("sql", "SELECT FROM W")])
attempt("iter_dicts()", lambda: list(db.query("sql", "SELECT FROM W").iter_dicts()))
attempt("to_list()", lambda: db.query("sql", "SELECT FROM W").to_list())
db.close()
