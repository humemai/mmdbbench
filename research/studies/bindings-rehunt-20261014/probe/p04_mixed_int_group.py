import sys, datetime as dt
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
db, path = fresh_db("p04")
db.command("sql", "CREATE DOCUMENT TYPE M")
# 20,000 rows, value cycles 0..4; row 12,345 holds a datetime, so only the second chunk goes row by row
rows = [{"i": i, "v": i % 5} for i in range(20000)]
rows[12345]["d"] = dt.datetime(2020, 1, 1)
db.insert_many("M", rows)
print("count", db.query("sql", "SELECT count(*) AS c FROM M").to_list())
print("types", db.query("sql", "SELECT v.type() AS t, count(*) AS c FROM M GROUP BY v.type()").to_list())
print("group by v", sorted((r["v"], r["c"]) for r in db.query("sql", "SELECT v, count(*) AS c FROM M GROUP BY v").to_list()))
print("distinct v", sorted(r["v"] for r in db.query("sql", "SELECT DISTINCT v FROM M").to_list()))
print("where v=3", db.query("sql", "SELECT count(*) AS c FROM M WHERE v = 3").to_list())
print("python expected per v:", {k: sum(1 for r in rows if r["v"] == k) for k in range(5)})
db.close()
