"""W1: CPU and L2 bound. SQLite in memory, 1M-row table, point selects (80 percent) and 50-row range scans (20 percent), fixed seed. Unit: ops."""
import random
import sqlite3

import lcommon

cfg = lcommon.parse_args([("rows", 1000000, int), ("seed", 20261204, int)])
rows = cfg["rows"]
rnd = random.Random(cfg["seed"])
con = sqlite3.connect(":memory:")
con.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, k INTEGER, v REAL, s TEXT)")
con.executemany("INSERT INTO t VALUES (?,?,?,?)", ((i, rnd.randrange(rows), rnd.random(), "row%09d" % i) for i in range(rows)))
con.execute("CREATE INDEX t_k ON t(k)")
con.commit()
ops = []
for _ in range(1 << 16):
    if rnd.random() < 0.8:
        ops.append((0, rnd.randrange(rows), 0))
    else:
        a = rnd.randrange(rows - 60)
        ops.append((1, a, a + 49))
cur = con.cursor()
state = [0]


def op():
    kind, a, b = ops[state[0] & 0xFFFF]
    state[0] += 1
    if kind == 0:
        cur.execute("SELECT v, s FROM t WHERE id = ?", (a,)).fetchone()
    else:
        cur.execute("SELECT id, v FROM t WHERE k BETWEEN ? AND ?", (a, b)).fetchall()


lcommon.run(cfg, "w1", op, 1, "ops", {"rows": rows})
