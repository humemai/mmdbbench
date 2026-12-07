"""A DECIMAL looked up by a Python Decimal of another scale, with and without an index."""
import tempfile
from decimal import Decimal

import arcadedb_embedded as arcadedb

with tempfile.TemporaryDirectory(dir="$BUILD_SCRATCH") as d:
    with arcadedb.create_database(d + "/db") as db:
        db.command("sql", "CREATE DOCUMENT TYPE T")
        db.command("sql", "CREATE PROPERTY T.a DECIMAL")
        db.command("sql", "CREATE PROPERTY T.b DECIMAL")
        db.command("sql", "CREATE INDEX ON T (a) NOTUNIQUE")
        with db.transaction():
            db.command("sql", "INSERT INTO T SET k = 'price 7', a = ?, b = ?", Decimal("7"), Decimal("7"))
            db.command("sql", "INSERT INTO T SET k = 'price 19.90', a = ?, b = ?", Decimal("19.90"), Decimal("19.90"))
        for v in (Decimal("7"), Decimal("7.00"), Decimal("19.9"), Decimal("19.90"), 7, 19.9):
            a = [r["k"] for r in db.query("sql", "SELECT k FROM T WHERE a = ?", v).to_list()]
            b = [r["k"] for r in db.query("sql", "SELECT k FROM T WHERE b = ?", v).to_list()]
            print(f"RESULT {v!r:18} indexed a: {a}  unindexed b: {b}{'   <-- differ' if a != b else ''}")
