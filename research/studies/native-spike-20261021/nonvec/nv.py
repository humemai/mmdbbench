#!/usr/bin/env python3
"""Non-vector JPype vs native-image comparison (untimed direction, NOT ab.py). usage: nv.py WORKLOAD DIRROOT
WORKLOAD: oltp | sql | graph. Prints one JSON line (times in s, peak RSS in MB). Same SQL/Cypher statements on both backends."""
import json, os, random, resource, shutil, sys, time
import arcadedb_embedded as a

wl, root = sys.argv[1], sys.argv[2]
backend = os.environ.get("ARCADEDB_BACKEND", "jpype")
path = os.path.join(root, f"nv_{wl}_{backend}")
shutil.rmtree(path, ignore_errors=True)
R = {"backend": backend, "workload": wl}
db = a.create_database(path)
T = time.perf_counter


def timed(key, fn):
    t = T(); out = fn(); R[key] = round(T() - t, 3); return out


if wl == "oltp":
    N = 100_000
    db.command("sql", "CREATE DOCUMENT TYPE D")
    db.command("sql", "CREATE PROPERTY D.k INTEGER")
    db.command("sql", "CREATE PROPERTY D.v INTEGER")
    db.command("sql", "CREATE PROPERTY D.s STRING")
    db.command("sql", "CREATE INDEX ON D (k) UNIQUE")
    def ins():
        for s in range(0, N, 1000):
            with db.transaction():
                for i in range(s, s + 1000):
                    db.command("sql", "INSERT INTO D SET k = ?, v = ?, s = ?", i, i * 7, f"row-{i}").close()
    timed("insert_100k_s", ins)
    rng = random.Random(1)
    keys = [rng.randrange(N) for _ in range(10_000)]
    def look():
        tot = 0
        for k in keys:
            tot += db.query("sql", "SELECT FROM D WHERE k = ?", k).to_list()[0]["v"]
        return tot
    R["lookup_chk"] = timed("lookup_10k_s", look)
    def upd():
        for s in range(0, 10_000, 1000):
            with db.transaction():
                for k in keys[s:s + 1000]:
                    db.command("sql", "UPDATE D SET v = ? WHERE k = ?", 1, k).close()
    timed("update_10k_s", upd)
    R["chk_count"] = db.query("sql", "SELECT count(*) AS c FROM D WHERE v = 1").to_list()[0]["c"]
elif wl == "sql":
    N = 1_000_000
    db.command("sql", "CREATE DOCUMENT TYPE T")
    db.command("sql", "CREATE PROPERTY T.id INTEGER")
    db.command("sql", "CREATE PROPERTY T.grp INTEGER")
    db.command("sql", "CREATE PROPERTY T.cat STRING")
    db.command("sql", "CREATE PROPERTY T.val DOUBLE")
    def load():
        for s in range(0, N, 10_000):
            with db.transaction():
                for i in range(s, s + 10_000):
                    db.command("sql", "INSERT INTO T SET id = ?, grp = ?, cat = ?, val = ?", i, i % 1000, "c%d" % (i % 20), (i * 37 % 10007) / 7.0).close()
    timed("load_1M_s", load)
    qs = {
        "groupby_grp": "SELECT grp, count(*) AS n, sum(val) AS s, avg(val) AS m FROM T GROUP BY grp ORDER BY grp",
        "groupby_two_orderby_sum": "SELECT cat, grp, sum(val) AS s FROM T GROUP BY cat, grp ORDER BY s DESC LIMIT 10",
        "orderby_val_limit": "SELECT id, val FROM T ORDER BY val DESC, id LIMIT 100",
        "filter_count": "SELECT count(*) AS c FROM T WHERE val > 500 AND cat = 'c3'",
    }
    for name, q in qs.items():
        ts = []
        for _ in range(3):
            t = T(); rows = db.query("sql", q).to_list(); ts.append(T() - t)
        ts.sort(); R[name + "_s"] = round(ts[1], 3)  # median of 3
        R[name + "_chk"] = round(sum(float(list(r.values())[-1] if not isinstance(list(r.values())[-1], str) else 0) for r in rows), 3)
    R["query_total_s"] = round(sum(v for k, v in R.items() if k.endswith("_s") and k != "load_1M_s"), 3)
elif wl == "graph":
    NV, NE = 100_000, 500_000
    db.command("sql", "CREATE VERTEX TYPE V")
    db.command("sql", "CREATE PROPERTY V.id INTEGER")
    db.command("sql", "CREATE INDEX ON V (id) UNIQUE")
    db.command("sql", "CREATE EDGE TYPE E")
    def vs():
        for s in range(0, NV, 10_000):
            with db.transaction():
                for i in range(s, s + 10_000):
                    db.command("sql", "CREATE VERTEX V SET id = ?", i).close()
    timed("vertices_100k_s", vs)
    rng = random.Random(2)
    pairs = [(rng.randrange(NV), rng.randrange(NV)) for _ in range(NE)]
    def es():
        for s in range(0, NE, 10_000):
            with db.transaction():
                for x, y in pairs[s:s + 10_000]:
                    db.command("sql", "CREATE EDGE E FROM (SELECT FROM V WHERE id = ?) TO (SELECT FROM V WHERE id = ?)", x, y).close()
    timed("edges_500k_s", es)
    starts = [rng.randrange(NV) for _ in range(1000)]
    def m_sql():
        tot = 0
        for i in starts:
            tot += len(db.query("sql", "MATCH {type: V, as: a, where: (id = %d)}.out('E'){as: b}.out('E'){as: c} RETURN c.id AS cid" % i).to_list())
        return tot
    R["match_chk"] = timed("two_hop_sql_match_1000_s", m_sql)
    def m_cy():
        tot = 0
        for i in starts:
            tot += len(db.query("opencypher", "MATCH (a:V {id: %d})-[:E]->()-[:E]->(c) RETURN c.id AS cid" % i).to_list())
        return tot
    R["cypher_chk"] = timed("two_hop_cypher_1000_s", m_cy)
R["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
print("NVRESULT " + json.dumps(R), flush=True)
sys.stdout.flush()
try:
    db.close()
except Exception:
    pass
shutil.rmtree(path, ignore_errors=True)
os._exit(0)
