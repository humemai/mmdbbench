# REMOVE WHEN: the bindings robustness study (FINDINGS.md here) is read and #390/#391 are merged or dropped.
# Probe 5b: under REPEATABLE_READ, which readers see a concurrent writer's committed changes? (count(*) from bucket counter vs scan vs index)
import threading, jpype, arcadedb_embedded as adb
from common import *
db = adb.create_database(fresh("p5b")); db.command("sql", "CREATE DOCUMENT TYPE A"); db.command("sql", "CREATE PROPERTY A.id LONG"); db.command("sql", "CREATE INDEX ON A (id) UNIQUE")
with db.transaction():
    for i in range(100): db.command("sql", "INSERT INTO A SET id = ?, v = 0", i)
L = jpype.JClass("com.arcadedb.database.Database$TRANSACTION_ISOLATION_LEVEL")
def readers():
    q = lambda s: db.query("sql", s).first().get("c")
    return {"count(*)": q("SELECT count(*) AS c FROM A"), "count(*) scan WHERE v>=0": q("SELECT count(*) AS c FROM A WHERE v >= 0"), "count(*) index WHERE id>=0": q("SELECT count(*) AS c FROM A WHERE id >= 0"),
            "len(SELECT FROM A)": len(db.query("sql", "SELECT FROM A").to_list()), "count(id) ": q("SELECT count(id) AS c FROM A"), "db.count_type": db._java_db.countType("A", True)}
for level in ("REPEATABLE_READ", "READ_COMMITTED"):
    go, done = threading.Event(), threading.Event()
    def writer():
        go.wait()
        with db.transaction():
            for i in range(100, 150): db.command("sql", "INSERT INTO A SET id = ?, v = 0", i)
        done.set()
    t = threading.Thread(target=writer); t.start()
    db._java_db.begin(getattr(L, level))
    try:
        before = readers(); go.set(); done.wait(30); after = readers()
    finally: db._java_db.rollback()
    t.join()
    res(f"5b.iso.{level}", "OBSERVED", "before " + str(before) + " | after writer commit (+50 rows) " + str(after) + " | readers that moved: " + str([k for k in before if before[k] != after[k]]))
    with db.transaction(): db.command("sql", "DELETE FROM A WHERE id >= 100")
db.close()
