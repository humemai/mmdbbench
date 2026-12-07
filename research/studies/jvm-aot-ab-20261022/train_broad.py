# REMOVE WHEN: the jvm-aot-ab study is finished. Broad training workload = train.py of ../jvm-aot-cache-20261022 (inserts, lookups, group by, graph, opencypher).
import os, tempfile, shutil
import arcadedb_embedded as adb
from arcadedb_embedded.jvm import start_jvm
start_jvm()
d = tempfile.mkdtemp()
with adb.create_database(os.path.join(d, "db")) as db:
    db.command("sql", "create document type Doc"); db.command("sql", "create property Doc.id integer"); db.command("sql", "create index on Doc (id) unique")
    db.insert_many("Doc", [{"id": i, "name": f"row_{i}", "v": i % 97} for i in range(20000)], commit_every=1000)
    for i in range(0, 20000, 10): list(db.query("sql", "select from Doc where id = :i", {"i": i}))
    list(db.query("sql", "select v, count(*) c, avg(id) a from Doc group by v order by c desc limit 5"))
    db.command("sql", "create vertex type P"); db.command("sql", "create edge type K")
    with db.transaction():
        for i in range(2000): db.command("sql", "create vertex P set id=:i", {"i": i})
    with db.transaction(): db.command("sql", "create edge K from (select from P where id=1) to (select from P where id=2)")
    for _ in range(50): list(db.query("sql", "select expand(out('K')) from P where id=1"))
    try: list(db.query("opencypher", "MATCH (a:P {id:1})-[:K]->(b) RETURN b.id"))
    except Exception as e: print("cypher:", e)
shutil.rmtree(d, ignore_errors=True); print("trained broad")
