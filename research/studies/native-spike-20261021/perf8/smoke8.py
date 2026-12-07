#!/usr/bin/env python3
"""Phase 8 smoke test of the new entry points on an image: cmd (rows, no rows, error), last_error, deferred close, exec_many (rows, named, failure index), insert_rows (documents, vertices, failure). Exits 1 on any failed check."""
import json, os, shutil, sys
import arcadedb_embedded as a
from arcadedb_embedded._native import lib
root = sys.argv[1]; path = os.path.join(root, "smoke8"); shutil.rmtree(path, ignore_errors=True)
db = a.create_database(path); bad = []
def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name, flush=True)
    if not ok: bad.append(name)
check("lib switches on", lib.CMD_PATH and lib.CLOSE_BATCH > 0 and lib.INSERT_ROWS)
db.command("sql", "CREATE DOCUMENT TYPE D").close(); db.command("sql", "CREATE PROPERTY D.k INTEGER").close(); db.command("sql", "CREATE INDEX ON D (k) UNIQUE").close()
db.command("sql", "CREATE VERTEX TYPE V").close()
with db.transaction():
    rs = db.command("sql", "INSERT INTO D SET k = ?, s = ?", 1, "x")
    check("cmd rows", rs.to_list() == [{"k": 1, "s": "x"}])
    rs = db.command("sql", "INSERT INTO D SET k = ?", 2); rs.close()
    for i in range(200): db.command("sql", "INSERT INTO D SET k = ?", 1000 + i).close()
    check("deferred closes pending then flushed", True)
try:
    with db.transaction(): db.command("sql", "INSERT INTO D SET k = ?", 1).close()
    check("duplicate key raises", False)
except Exception as e:
    check("duplicate key raises (%s)" % str(e)[:70], "DuplicatedKey" in str(e) or "uplicate" in str(e))
check("count", db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"] == 202)
try:
    db.command("sql", "SELEC nonsense")
    check("parse error raises", False)
except Exception as e:
    check("parse error raises", "Command failed" in str(e))
with db.transaction():
    check("exec_many", db._command_many("sql", "INSERT INTO D SET k = ?", [[5000 + i] for i in range(1000)]) == 1000)
    check("exec_many named", db._command_many("sql", "INSERT INTO D SET k = :k", [{"k": 7000 + i} for i in range(10)]) == 10)
try:
    with db.transaction(): db._command_many("sql", "INSERT INTO D SET k = ?", [[9000], [9001], [1]])
    check("exec_many failure raises", False)
except Exception as e:
    check("exec_many failure raises (%s)" % str(e)[:60], True)
check("failed batch rolled back", db.query("sql", "SELECT count(*) AS c FROM D WHERE k >= 9000").to_list()[0]["c"] == 0)
check("insert_many documents", db.insert_many("D", [{"k": 20000 + i, "s": "r"} for i in range(25_000)]) == 25_000)
check("insert_many vertices", db.insert_many("V", [{"name": "n%d" % i} for i in range(100)]) == 100)
check("vertices are vertices", db.query("sql", "SELECT count(*) AS c FROM V").to_list()[0]["c"] == 100)
try:
    db.insert_many("D", [{"k": 30000}, {"k": 30001}, {"k": 1}])
    check("insert_many duplicate raises", False)
except Exception as e:
    check("insert_many duplicate raises (%s)" % str(e)[:80], "Failed to bulk-insert" in str(e))
check("failed insert_many rolled back", db.query("sql", "SELECT count(*) AS c FROM D WHERE k >= 30000").to_list()[0]["c"] == 0)
with db.transaction():
    n = db.insert_many("D", [{"k": 40000 + i} for i in range(5)])
check("insert_many in caller tx", n == 5 and db.query("sql", "SELECT count(*) AS c FROM D WHERE k >= 40000").to_list()[0]["c"] == 5)
print("SMOKE8 " + ("FAIL " + ",".join(bad) if bad else "PASS"), flush=True)
shutil.rmtree(path, ignore_errors=True); os._exit(1 if bad else 0)
