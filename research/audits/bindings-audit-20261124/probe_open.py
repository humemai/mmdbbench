"""First-session API: create twice, open a missing path, error classes. Prints CASE lines."""
import os, shutil, sys
import arcadedb
from arcadedb import ArcadeDBError

work = sys.argv[1]
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)
p = os.path.join(work, "mem")


def out(n, v):
    print(f"CASE {n} | {str(v).replace(chr(10), ' ')[:230]}", flush=True)


try:
    arcadedb.open_database(p)
    out("open missing path", "no error")
except Exception as e:
    out("open missing path", f"{type(e).__name__}: {e}")
db = arcadedb.create_database(p)
db.close()
try:
    arcadedb.create_database(p)
    out("create existing path", "no error")
except Exception as e:
    out("create existing path", f"{type(e).__name__}: {e}")
out("database_exists", arcadedb.database_exists(p))
db = arcadedb.open_database(p)
for name, stmt in [
    ("syntax error", "SELEC FROM x"),
    ("unknown type", "SELECT FROM Nope"),
    ("duplicate key", None),
]:
    try:
        if stmt is None:
            db.command("sql", "CREATE DOCUMENT TYPE U")
            db.command("sql", "CREATE PROPERTY U.k INTEGER")
            db.command("sql", "CREATE INDEX ON U (k) UNIQUE")
            db.command("sql", "INSERT INTO U SET k = 1")
            db.command("sql", "INSERT INTO U SET k = 1")
        else:
            db.query("sql", stmt).to_list()
        out(name, "no error")
    except Exception as e:
        attrs = [a for a in dir(e) if not a.startswith("_") and a not in dir(Exception())]
        out(name, f"{type(e).__name__} attrs={attrs} MRO={[c.__name__ for c in type(e).__mro__]} | {e}")
db.close()
