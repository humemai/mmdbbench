import os, sys, arcadedb_native as arcadedb  # native preview import name
db = arcadedb.create_database("./db-" + sys.argv[1])
db.command("sql", "CREATE DOCUMENT TYPE D")
for b in range(40):
    with db.transaction():
        for i in range(5000):
            db.command("sql", "INSERT INTO D SET i = ?, s = ?", b * 5000 + i, "x" * 64)
print("RESULT rows", db.query("sql", "SELECT count(*) AS c FROM D").to_list()[0]["c"])
db.close()
