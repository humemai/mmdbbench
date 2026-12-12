"""One fresh process, one engine: the staircase of process memory of an embedded engine (ArcadeDB #346, step 1).
Stages (RSS in kB from /proc/self/status at each): start, import, create, rows1, count, rows2, points, close.
Prints one JSON line. Not a speed benchmark: it measures resident memory only. Usage: ladder.py ENGINE DIR ROWS_FIRST ROWS_MORE POINTS
"""

import json
import sys
import time


def st():
    d = {}
    with open("/proc/self/status") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("VmRSS", "VmHWM", "RssAnon", "RssFile"):
                d[k] = int(v.split()[0])
    return d


engine, path, n1, n2, npt = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
pay = "x" * 100
stages = {"start": st()}
t = {"t0": time.perf_counter()}
rows = None
found = 0
pkgv = ""


def mark(name):
    stages[name] = st()
    t[name] = round(time.perf_counter() - t["t0"], 3)


if engine == "python":
    mark("import")
    mark("create")
    mark("rows1")
    mark("count")
    mark("rows2")
    mark("points")
    mark("close")
    rows = 0
elif engine == "sqlite":
    import sqlite3

    mark("import")
    c = sqlite3.connect(path + "/t.sqlite")
    c.execute("create table t(id integer primary key, v text)")
    mark("create")
    c.executemany("insert into t values(?,?)", [(i, pay) for i in range(n1)])
    c.commit()
    mark("rows1")
    rows = c.execute("select count(*) from t").fetchone()[0]
    mark("count")
    c.executemany("insert into t values(?,?)", [(i, pay) for i in range(n1, n1 + n2)])
    c.commit()
    mark("rows2")
    for i in range(npt):
        found += len(c.execute("select v from t where id = ?", (i * 531 % (n1 + n2),)).fetchall())
    mark("points")
    rows = c.execute("select count(*) from t").fetchone()[0]
    c.close()
    mark("close")
elif engine == "duckdb":
    import duckdb

    mark("import")
    c = duckdb.connect(path + "/t.duckdb")
    c.execute("create table t(id integer primary key, v varchar)")
    mark("create")
    c.execute("insert into t select i, ? from range(?, ?) r(i)", (pay, 0, n1))
    mark("rows1")
    rows = c.execute("select count(*) from t").fetchone()[0]
    mark("count")
    c.execute("insert into t select i, ? from range(?, ?) r(i)", (pay, n1, n1 + n2))
    mark("rows2")
    for i in range(npt):
        found += len(c.execute("select v from t where id = ?", (i * 531 % (n1 + n2),)).fetchall())
    mark("points")
    rows = c.execute("select count(*) from t").fetchone()[0]
    c.close()
    mark("close")
elif engine in ("arcadedb-native", "arcadedb-jvm"):
    import arcadedb
    import importlib.metadata as md

    pkg = "arcadedb" if engine == "arcadedb-native" else "arcadedb-jvm"
    pkgv = pkg + "==" + md.version(pkg)
    mark("import")
    db = arcadedb.create_database(path + "/adb")
    db.command("sql", "CREATE VERTEX TYPE T")
    db.command("sql", "CREATE PROPERTY T.id INTEGER")
    db.command("sql", "CREATE INDEX ON T (id) UNIQUE")
    mark("create")
    CH = 10000

    def load(lo, hi):
        i = lo
        while i < hi:
            with db.transaction():
                for j in range(i, min(i + CH, hi)):
                    db.command("sql", "INSERT INTO T SET id = ?, v = ?", j, pay)
            i += CH

    load(0, n1)
    mark("rows1")
    rows = db.query("sql", "SELECT count(*) AS n FROM T").to_list()[0]["n"]
    mark("count")
    load(n1, n1 + n2)
    mark("rows2")
    for i in range(npt):
        found += len(db.query("sql", "SELECT v FROM T WHERE id = ?", i * 531 % (n1 + n2)).to_list())
    mark("points")
    rows = db.query("sql", "SELECT count(*) AS n FROM T").to_list()[0]["n"]
    db.close()
    mark("close")
else:
    sys.exit("unknown engine " + engine)
print(
    json.dumps(
        {
            "pkg": pkgv,
            "engine": engine,
            "rows": rows,
            "found": found,
            "expect_rows": (n1 + n2) if engine != "python" else 0,
            "expect_found": npt if engine != "python" else 0,
            "secs": t,
            "stages": stages,
        }
    )
)
