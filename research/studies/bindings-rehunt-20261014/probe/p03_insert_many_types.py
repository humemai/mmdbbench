"""Do the JSON chunk path and the per-row fallback path of insert_many store the same value as the same type?"""
import sys, datetime as dt
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *

db, path = fresh_db("p03")
vals = [0, 5, -5, 2**31 - 1, 2**31, 2**40, 2**63 - 1, -2**63, 0.0, 1.0, 1.5, 1e300, 1e-300, 100.0, 123456789.123456789, 0.1,
        True, False, None, "s", "", "2020-01-01", "2020-01-01 10:00:00", "12", [1, 2], [1.5, "a", None], {"k": 1}, {"k": {"j": [1, 2.5]}}, [], {}, [[1]], "é\U0001f600"]
db.command("sql", "CREATE DOCUMENT TYPE J")
db.command("sql", "CREATE DOCUMENT TYPE F")
# JSON path: plain values only
db.insert_many("J", [{"i": i, "v": v} for i, v in enumerate(vals)])
# fallback path: same rows plus one row holding a datetime, which sends the chunk to the per-row path
db.insert_many("F", [{"i": i, "v": v} for i, v in enumerate(vals)] + [{"i": -1, "v": dt.datetime(2020, 1, 1)}])
a = {r["i"]: r for r in db.query("sql", "SELECT i, v, v.type() AS t FROM J").to_list()}
b = {r["i"]: r for r in db.query("sql", "SELECT i, v, v.type() AS t FROM F").to_list()}
diff = 0
for i, v in enumerate(vals):
    ra, rb = a[i], b[i]
    if exact(ra["v"]) != exact(rb["v"]) or ra["t"] != rb["t"]:
        diff += 1
        print("DIFF", repr(v)[:50], "json:", repr(ra["v"])[:50], ra["t"], "| per-row:", repr(rb["v"])[:50], rb["t"])
print("values", len(vals), "differ", diff)
db.close()
