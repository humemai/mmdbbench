"""One process, one engine: open a database, insert 1,000 rows of about 100 bytes, run one query, close. Prints one JSON line with the process memory (kB) from
/proc/self/status before the engine is imported and after the work (VmHWM is the peak). Not a benchmark: it answers 'what does an embedded engine cost in resident memory
for a tiny database'."""
import json
import sys
import time


def status():
    d = {}
    for line in open("/proc/self/status"):
        k, _, v = line.partition(":")
        if k in ("VmRSS", "VmHWM", "RssAnon", "RssFile"):
            d[k] = int(v.split()[0])
    return d


engine, path = sys.argv[1], sys.argv[2]
out = {"engine": engine, "before": status()}
t0 = time.perf_counter()
n = None
if engine == "python":
    n = 0
elif engine == "sqlite":
    import sqlite3

    c = sqlite3.connect(path + "/t.sqlite")
    c.execute("create table t(k integer primary key, v text)")
    c.executemany("insert into t values(?,?)", [(i, "x" * 100) for i in range(1000)])
    c.commit()
    n = c.execute("select count(*) from t").fetchone()[0]
    c.close()
elif engine == "duckdb":
    import duckdb

    c = duckdb.connect(path + "/t.duckdb")
    c.execute("create table t(k integer primary key, v varchar)")
    c.executemany("insert into t values(?,?)", [(i, "x" * 100) for i in range(1000)])
    n = c.execute("select count(*) from t").fetchone()[0]
    c.close()
elif engine.startswith("arcadedb"):
    import arcadedb

    raw = arcadedb.create_database(path + "/adb")
    raw.command("sql", "CREATE VERTEX TYPE T")
    raw.command("sql", "CREATE PROPERTY T.k INTEGER")
    with raw.transaction():
        for i in range(1000):
            raw.command("sql", "INSERT INTO T SET k = ?, v = ?", i, "x" * 100)
    n = raw.query("sql", "SELECT count(*) AS n FROM T").to_list()[0]["n"]
    raw.close()
else:
    sys.exit("unknown engine " + engine)
out["after"] = status()
out["rows"] = n
out["seconds"] = round(time.perf_counter() - t0, 3)
print(json.dumps(out))
