import sys, arcadedb_embedded as adb
db = adb.open_database(sys.argv[1])
print("COUNT", db.query("sql","SELECT count(*) as c FROM T").to_list()[0].get("c"), flush=True)
db.close()
