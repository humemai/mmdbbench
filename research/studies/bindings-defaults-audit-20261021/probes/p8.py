import os, tempfile, sys
import arcadedb_embedded as adb
db = adb.create_database(os.path.join(os.environ["AUD"], "db8_%d" % os.getpid()))
db.command("sql","CREATE DOCUMENT TYPE T"); db.query("sql","select from T").to_list(); db.close()
print("CWDLS", sorted(os.listdir(".")))
