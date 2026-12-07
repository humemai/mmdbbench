import os, tempfile, shutil, time, random
import arcadedb_embedded as adb
from arcadedb_embedded.jvm import start_jvm
start_jvm()
d=tempfile.mkdtemp(); N=300000
with adb.create_database(os.path.join(d,"db")) as db:
    db.command("sql","create document type Doc"); db.command("sql","create property Doc.id integer"); db.command("sql","create index on Doc (id) unique")
    rows=[{"id":i,"name":f"row_{i}","v":i%97} for i in range(N)]
    t=time.perf_counter(); db.insert_many("Doc",rows,commit_every=5000); ti=time.perf_counter()-t
    ids=random.Random(1).sample(range(N),3000)
    t=time.perf_counter()
    for i in ids: list(db.query("sql","select from Doc where id = :i",{"i":i}))
    tq=time.perf_counter()-t
    t=time.perf_counter()
    for _ in range(20): list(db.query("sql","select v, count(*) c, avg(id) a from Doc group by v order by c desc limit 5"))
    ta=time.perf_counter()-t
print(f"ST insert {ti:.2f}s lookups {tq:.2f}s scans {ta:.2f}s")
shutil.rmtree(d,ignore_errors=True)
