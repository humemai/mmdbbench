import json, os, shutil, tempfile
import arcadedb

print("backend", arcadedb.__backend__, "version", arcadedb.__version__, flush=True)


def show(db, label):
    print("--", label)
    for r in sorted(db.query("sql", "SELECT FROM schema:indexes").to_list(), key=lambda r: r["name"]):
        print("  ", r["name"], "typeName=", r["typeName"], "bucketId=", r.get("associatedBucketId"))


d = tempfile.mkdtemp(prefix="idx64-", dir=os.environ.get("WORK", "/tmp"))
try:
    p = os.path.join(d, "db")
    with arcadedb.create_database(p) as db:
        db.command("sql", "CREATE DOCUMENT TYPE D")
        db.command("sql", "CREATE PROPERTY D.k STRING")
        db.command("sql", "CREATE DOCUMENT TYPE Sub EXTENDS D")
        db.command("sql", "CREATE INDEX ON D (k) NOTUNIQUE")
        show(db, "after CREATE INDEX (D has a subtype already)")
    with arcadedb.open_database(p) as db:
        show(db, "after close + reopen (schema load)")
finally:
    shutil.rmtree(d, ignore_errors=True)
