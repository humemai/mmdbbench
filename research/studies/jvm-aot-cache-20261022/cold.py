import sys, time, tempfile, os, shutil
t0=time.perf_counter()
import arcadedb_embedded as adb
from arcadedb_embedded.jvm import start_jvm
t1=time.perf_counter()
start_jvm()
t2=time.perf_counter()
d=tempfile.mkdtemp()
with adb.create_database(os.path.join(d,"db")) as db:
    db.command("sql","create document type T")
    with db.transaction():
        db.command("sql","insert into T set a=1")
    r=list(db.query("sql","select from T"))
    assert len(r)==1
t3=time.perf_counter()
shutil.rmtree(d, ignore_errors=True)
print(f"PH {(t1-t0)*1000:.0f} {(t2-t1)*1000:.0f} {(t3-t2)*1000:.0f} {(t3-t0)*1000:.0f}")
