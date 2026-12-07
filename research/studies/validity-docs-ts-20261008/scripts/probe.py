import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from hunt_lib import *

def probe(stmts, build="main", jdk="25", tag="probe", setup=None):
    ops = [{"op": "fresh"}]
    for s in (setup or []):
        ops.append({"op": "sql", "id": "setup", "text": s, "cmd": True})
    for i, s in enumerate(stmts):
        ops.append({"op": "sql", "id": f"p{i}", "text": s, "cmd": s.strip().upper().startswith(("INSERT", "UPDATE", "DELETE", "CREATE"))})
    recs, el = run_java(build, jdk, ops, tag)
    for r in recs:
        if r.get("id", "").startswith("p"):
            rows = [[dec(x) for x in row] for row in r.get("rows", [])] if "rows" in r else None
            print(r["id"], stmts[int(r["id"][1:])][:140], "=>", r.get("cols"), rows, r.get("err"))

if __name__ == "__main__":
    probe(["SELECT 1 - null AS a, null - 1 AS b, 1 + null AS c, 2 * null AS d, null / 2 AS e, 1.5 - null AS f, null AS g"])
    probe(["INSERT INTO T SET x = 5, y = 2", "INSERT INTO T SET x = 5", "INSERT INTO T SET y = 3",
           "SELECT sum(x * (1 - y)) AS s, sum(x - y) AS t, sum(x + y) AS u FROM T", "SELECT x - y AS d, x * y AS m, x + y AS p FROM T"], setup=["CREATE DOCUMENT TYPE T", "CREATE PROPERTY T.x DOUBLE", "CREATE PROPERTY T.y DOUBLE"])
