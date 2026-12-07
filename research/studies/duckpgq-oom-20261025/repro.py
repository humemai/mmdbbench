"""DuckPGQ: an undirected 3-hop MATCH from ONE start vertex runs for minutes and exhausts memory.

Self-contained: a deterministic random graph of 10,995 persons and about 180,000 friendships
(the size of the LDBC SNB SF1 `knows` projection), one query per process.

    python repro.py VARIANT [--ldbc DIR] [--timeout 120] [--memory-limit 6GB] [--pid 5]

VARIANT is one of: u1 u2 u3 u3_noexcl u3_m2 u3_x u3_outer d3 sql3 explain_u2 explain_u3
  u1..u3   undirected  (p)-[k1:knows]-(m1)-[k2:knows]-(m2)-[k3:knows]-(x)  (1, 2, 3 hops)
  d3       directed    the same three hops with ->
  u3_noexcl  u3 without the WHERE vertex exclusions; u3_m2 / u3_x keep one of the two; u3_outer moves both out of MATCH
  sql3     the same question as u3 in plain SQL over the edge table UNION ALL its reverse (control)
Prints one line: variant, status, seconds, peak RSS, answer.
"""
import argparse, resource, sys, threading, time
import duckdb

ap = argparse.ArgumentParser()
ap.add_argument("variant")
ap.add_argument("--ldbc", help="dir holding person_0_0.csv and person_knows_person_0_0.csv (the real SF1 projection)")
ap.add_argument("--timeout", type=float, default=120)
ap.add_argument("--memory-limit", default="6GB")
ap.add_argument("--pid", type=int, default=5)
ap.add_argument("--threads", type=int, default=8)
a = ap.parse_args()

con = duckdb.connect()
con.execute(f"SET threads={a.threads}; SET memory_limit='{a.memory_limit}'")
con.execute("INSTALL duckpgq FROM community; LOAD duckpgq;")
ext = con.execute("select extension_version from duckdb_extensions() where extension_name='duckpgq'").fetchone()[0]
con.execute("CREATE TABLE Person(id BIGINT PRIMARY KEY, name VARCHAR, age BIGINT, city VARCHAR)")
con.execute("CREATE TABLE knows(src BIGINT, dst BIGINT, since BIGINT)")
if a.ldbc:
    # positional columns: person_0_0.csv has the id first; the knows file has (from, to, creationDate)
    con.execute(f"INSERT INTO Person SELECT column00::BIGINT, 'p' || column00, 18 + hash(column00::BIGINT) % 60, 'c' FROM read_csv('{a.ldbc}/person_0_0.csv', delim='|', header=false, skip=1, auto_detect=true)")
    con.execute(f"INSERT INTO knows SELECT column0::BIGINT, column1::BIGINT, 2020 FROM read_csv('{a.ldbc}/person_knows_person_0_0.csv', delim='|', header=false, skip=1, auto_detect=true)")
else:
    con.execute("INSERT INTO Person SELECT i, 'p' || i, 18 + hash(i) % 60, 'c' || hash(i * 7) % 50 FROM range(10995) t(i)")
    con.execute("INSERT INTO knows SELECT DISTINCT least(x, y), greatest(x, y), 2020 FROM "
                "(SELECT hash(i * 2) % 10995 AS x, hash(i * 2 + 1) % 10995 AS y FROM range(181000) t(i)) WHERE x <> y")
con.execute("CREATE INDEX k_src ON knows(src)"); con.execute("CREATE INDEX k_dst ON knows(dst)")
con.execute("CREATE PROPERTY GRAPH pg VERTEX TABLES (Person) EDGE TABLES (knows SOURCE KEY (src) REFERENCES Person (id) DESTINATION KEY (dst) REFERENCES Person (id))")
n_p, n_e = con.execute("select (select count(*) from Person), (select count(*) from knows)").fetchone()
pid = a.pid
deg = con.execute(f"select count(*) from knows where src={pid} or dst={pid}").fetchone()[0]
print(f"# duckdb {duckdb.__version__} duckpgq {ext} persons={n_p} knows={n_e} start={pid} degree={deg}", flush=True)

P = f"p.id = {pid}"
Q = {
 "u1": f"SELECT count(DISTINCT f) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]-(f:Person) COLUMNS (f.id AS f))",
 "u2": f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]-(m:Person)-[k2:knows]-(x:Person) WHERE x.id <> p.id COLUMNS (x.id AS x))",
 "u3": f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]-(m1:Person)-[k2:knows]-(m2:Person)-[k3:knows]-(x:Person WHERE x.age > 41) WHERE m2.id <> p.id AND x.id <> m1.id COLUMNS (x.id AS x))",
 "u3_noexcl": f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]-(m1:Person)-[k2:knows]-(m2:Person)-[k3:knows]-(x:Person WHERE x.age > 41) COLUMNS (x.id AS x))",
 "u3_m2": f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]-(m1:Person)-[k2:knows]-(m2:Person)-[k3:knows]-(x:Person WHERE x.age > 41) WHERE m2.id <> p.id COLUMNS (x.id AS x))",
 "u3_x": f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]-(m1:Person)-[k2:knows]-(m2:Person)-[k3:knows]-(x:Person WHERE x.age > 41) WHERE x.id <> m1.id COLUMNS (x.id AS x))",
 "u3_outer": f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]-(m1:Person)-[k2:knows]-(m2:Person)-[k3:knows]-(x:Person WHERE x.age > 41) COLUMNS (p.id AS p0, m1.id AS m1, m2.id AS m2, x.id AS x)) WHERE m2 <> p0 AND x <> m1",
 "d3": f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (pg MATCH (p:Person WHERE {P})-[k1:knows]->(m1:Person)-[k2:knows]->(m2:Person)-[k3:knows]->(x:Person WHERE x.age > 41) COLUMNS (x.id AS x))",
 "sql3": ("WITH e AS (SELECT src AS a, dst AS b FROM knows UNION ALL SELECT dst, src FROM knows) "
          f"SELECT count(DISTINCT e3.b) FROM e e1 JOIN e e2 ON e2.a = e1.b JOIN e e3 ON e3.a = e2.b JOIN Person x ON x.id = e3.b "
          f"WHERE e1.a = {pid} AND e2.b <> {pid} AND e3.b <> e1.b AND x.age > 41"),
}
v = a.variant
if v.startswith("explain_"):
    print(con.execute("EXPLAIN " + Q[v[8:]]).fetchall()[0][1])
    sys.exit(0)
t = threading.Timer(a.timeout, con.interrupt); t.start()
t0 = time.time()
try:
    ans = con.execute(Q[v]).fetchall()[0][0]; status = "ok"
except Exception as e:
    ans = None; status = type(e).__name__ + ": " + str(e).splitlines()[0][:110]
t.cancel()
print(f"{v:10s} {status:60s} {time.time() - t0:7.1f}s peakRSS={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:6.0f}MiB answer={ans}", flush=True)
