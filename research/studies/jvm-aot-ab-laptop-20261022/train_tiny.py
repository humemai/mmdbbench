# REMOVE WHEN: the jvm-aot-ab study is finished. Tiny training workload = the cold-start path only (cold.py of ../jvm-aot-cache-20261022): start, create database, one type, one insert, one select.
import os, tempfile, shutil
import arcadedb_embedded as adb
from arcadedb_embedded.jvm import start_jvm
start_jvm()
d = tempfile.mkdtemp()
with adb.create_database(os.path.join(d, "db")) as db:
    db.command("sql", "create document type T")
    with db.transaction(): db.command("sql", "insert into T set a=1")
    assert len(list(db.query("sql", "select from T"))) == 1
shutil.rmtree(d, ignore_errors=True); print("trained tiny")
