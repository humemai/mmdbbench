import os, tempfile
import arcadedb_embedded as adb
d = tempfile.mkdtemp(prefix="p7_", dir=os.environ["AUD"])
db = adb.create_database(os.path.join(d,"db"))
try:
    db.command("sql", 'DEFINE FUNCTION m.addjs "return a+b;" PARAMETERS [a,b] LANGUAGE js')
    print("FUNCJS", db.query("sql","select m.addjs(1,2) as r").to_list()[0].get("r"))
except BaseException as e: print("FUNCJS FAIL", repr(str(e)[:300]))
db.close()
