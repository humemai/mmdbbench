#!/usr/bin/env python3
"""REMOVE WHEN: the JVM/native insert_many parity row of BACKLOG-bindings.md (P-01) is closed. insert_many into a VERTEX type on both wheels (smoke finding 2026-10-25)."""
import os, shutil, sys, tempfile
kind = sys.argv[1]
a = __import__("arcadedb_embedded" if kind == "jvm" else "arcadedb_native")
d = tempfile.mkdtemp(prefix="im_vertex_"); db = a.create_database(os.path.join(d, "db"))
for s in ("CREATE VERTEX TYPE Doc", "CREATE PROPERTY Doc.id INTEGER"):
    r = db.command("sql", s); r and r.close()
try:
    db.insert_many("Doc", [{"id": i} for i in range(10)])
    n = db.query("sql", "SELECT count(*) AS c FROM Doc").to_list()[0]["c"]
    print(f"RESULT {kind}: insert_many into a VERTEX type accepted, count={n}", flush=True)
except Exception as e:
    print(f"RESULT {kind}: insert_many into a VERTEX type raised {type(e).__name__}: {str(e)[:220]}", flush=True)
shutil.rmtree(d, ignore_errors=True); os._exit(0)
