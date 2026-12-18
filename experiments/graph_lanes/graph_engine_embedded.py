"""LadybugDB and DuckDB with DuckPGQ in the graph lanes: two embedded engines, each in its own language (Cypher, SQL/PGQ). One engine among the peers of the lane:
nothing here is a claim about quality, it records what the classes do.

LadybugDB (`ladybug==0.23.1`): node tables Person, Message, Tag; rel tables KNOWS (once per direction), HAS_CREATOR, HAS_TAG; bulk load by `COPY ... FROM` the lane's CSV
files (the engine's own bulk path). Cypher text: as the Bolt engines, with `length(path)`; G03 uses the engine's `* SHORTEST 1..8` form. The thread pool is the
cell's cpu count and the buffer pool 80 percent of the cell's memory, both read back from the engine. A bare `*1..8` pattern enumerates paths without dedup, so it is not
offered for G03 (it does not finish on a graph with hundreds of friends of friends); the cell uses `SHORTEST`.

DuckDB with DuckPGQ (`duckdb==2.0.1`, the community extension, grammar switched on by `bench_common.duckpgq_enable`): the five tables in a DuckDB file, one property graph
over them (`CREATE PROPERTY GRAPH`), every cell as `GRAPH_TABLE (... MATCH ...)` with the aggregation around it in SQL. A graph query cannot bind a parameter (cwida/duckpgq-extension#75),
so the integer ids are written into the text. `message` is both a vertex table and the edge table HAS_CREATOR (id to creator), so G05 and G09 walk a graph edge.

Analytics option (#272): see `graph_options.py` (LadybugDB: `PROJECT_GRAPH` is not materialized; DuckPGQ: no documented structure); every row says `default`.
"""

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402

import bench_common  # noqa: E402
import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import table_engines as tl  # noqa: E402

DEPTH = data.MAX_DEPTH

CYPHER_LB = {
    "G01": "MATCH (:Person {id: $p})-[k:KNOWS]->(f:Person) RETURN f.id, k.since ORDER BY k.since DESC, f.id",
    "G02": (
        "MATCH path = (:Person {id: $p})-[:KNOWS*1..3]->(q:Person) WHERE q.first_name = $name AND q.id <> $p "
        "RETURN q.id, min(length(path)) AS dist ORDER BY dist, q.id LIMIT 20"
    ),
    "G03": f"MATCH path = (:Person {{id: $a}})-[:KNOWS* SHORTEST 1..{DEPTH}]->(:Person {{id: $b}}) RETURN length(path)",
    "G04": "MATCH (:Person {id: $p})-[:KNOWS*1..4]->(q:Person) WHERE q.id <> $p RETURN count(DISTINCT q)",
    "G05": (
        "MATCH (:Person {id: $p})-[:KNOWS]->(f:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(f) RETURN f.id, count(m) AS c ORDER BY c DESC, f.id LIMIT 10"
    ),
    "G06": "MATCH (x:Person)-[:KNOWS]->(y:Person)-[:KNOWS]->(z:Person), (x)-[:KNOWS]->(z) WHERE x.id < y.id AND y.id < z.id RETURN count(*)",
    "G07": "MATCH (a:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(c:Person) WHERE a.id <> c.id RETURN count(*)",
    "G08": (
        "MATCH (m:Message)-[:HAS_TAG]->(t1:Tag), (m)-[:HAS_TAG]->(t2:Tag) WHERE t1.id < t2.id "
        "RETURN t1.id, t2.id, count(*) AS c ORDER BY c DESC, t1.id, t2.id LIMIT 10"
    ),
    "G09": "MATCH (p:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(p) RETURN p.city, count(DISTINCT p), count(m) ORDER BY p.city",
}


def lb_params(qid, b):
    if qid == "G02":
        return {"p": b[0], "name": b[1]}
    if qid == "G03":
        return {"a": b[0], "b": b[1]}
    if qid in ("G01", "G04", "G05"):
        return {"p": b[0]}
    return {}


class GraphLadybug(graph_base.GraphBase, tl.Engine):
    name = "ladybugdb"
    klass = "in-process"
    OWN_JOB = True  # an adapter smoke job of its own (adapter_ci.served_engines), not the reference job
    DESIGN_ROW = "ladybugdb"
    ANALYTICS_KEY = "ladybugdb"
    FORMS = {q: ["cypher"] for q in CYPHER_LB}
    SCAN_CELLS = set()
    BULK_PATH = "`COPY <table> FROM '<csv>'` (the engine's CSV bulk path), one statement per node and rel table"
    CLASS_SETTINGS = {bc.BOUNDED: {}, bc.STRICT: {}}
    FILE = "graph_lanes.lbdb"
    DDL = [
        "CREATE NODE TABLE Person(id INT64, first_name STRING, city INT64, PRIMARY KEY(id))",
        "CREATE NODE TABLE Message(id INT64, PRIMARY KEY(id))",
        "CREATE NODE TABLE Tag(id INT64, PRIMARY KEY(id))",
        "CREATE REL TABLE KNOWS(FROM Person TO Person, since INT64)",
        "CREATE REL TABLE HAS_CREATOR(FROM Message TO Person)",
        "CREATE REL TABLE HAS_TAG(FROM Message TO Tag)",
    ]

    def _threads(self):
        return len(tl_cpus(self.cpus))

    def _db(self, path, read_only=False):
        import ladybug

        self.lb = ladybug
        self.db = ladybug.Database(
            path,
            read_only=read_only,
            max_num_threads=self._threads(),
            buffer_pool_size=int(self.mem_gb * (1 << 30) * 0.8),
        )
        self.cx = ladybug.Connection(self.db)

    def _rows(self, text, params=None):
        r = self.cx.execute(text, params or {})
        out = []
        while r.has_next():
            out.append(tuple(r.get_next()))
        return out

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal", ".shadow"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        d = os.path.join(data_dir, data.LOAD)
        ids = os.path.join(store, "message_ids.csv")
        with open(os.path.join(d, "message.csv")) as src, open(ids, "w") as dst:
            next(src)
            dst.writelines(line.split(",")[0] + "\n" for line in src)
        t0 = time.time()
        self._db(path)
        for s in self.DDL:
            self.cx.execute(s)
        for s in (
            f"COPY Person FROM '{d}/person.csv' (header=true)",
            f"COPY Message FROM '{ids}' (header=false)",
            f"COPY Tag FROM '{d}/tag.csv' (header=true)",
            f"COPY KNOWS FROM '{d}/knows.csv' (header=true)",
            f"COPY HAS_CREATOR FROM '{d}/message.csv' (header=true)",
            f"COPY HAS_TAG FROM '{d}/has_tag.csv' (header=true)",
        ):
            self.cx.execute(s)
        counts = self.counts()
        self.close()
        os.remove(ids)
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            "store_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": ["the primary key of each node table"],
        }

    def counts(self):
        one = lambda q: int(self._rows(q)[0][0])  # noqa: E731
        return {
            "person": one("MATCH (n:Person) RETURN count(n)"),
            "knows": one("MATCH ()-[r:KNOWS]->() RETURN count(r)"),
            "message": one("MATCH (n:Message) RETURN count(n)"),
            "tag": one("MATCH (n:Tag) RETURN count(n)"),
            "has_tag": one("MATCH ()-[r:HAS_TAG]->() RETURN count(r)"),
        }

    def open(self, store, run_dir, writable):
        src = os.path.join(store, self.FILE)
        if writable:
            os.makedirs(run_dir, exist_ok=True)
            dst = os.path.join(run_dir, self.FILE)
            tl.pagecache.copyfile(src, dst)
            self._db(dst)
        else:
            os.makedirs(run_dir, exist_ok=True)  # every cell has its own copy, read-only ones too (T6)
            dst = os.path.join(run_dir, self.FILE)
            tl.pagecache.copyfile(src, dst)
            self._db(dst, read_only=True)

    def close(self):
        self.cx = None
        self.db = None

    def version(self):
        import ladybug

        return f"ladybug {getattr(ladybug, '__version__', '?')}"

    def settings(self):
        return {
            "threads": int(self._rows('CALL current_setting("threads") RETURN *')[0][0]),
            "buffer_pool_bytes_asked": int(self.mem_gb * (1 << 30) * 0.8),
        }

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return "parser exception" in m or "binder exception" in m

    def cypher(self, qid, binding):
        rows = self._rows(CYPHER_LB[qid], lb_params(qid, binding))
        if qid == "G03":
            return [(0,)] if binding[0] == binding[1] else [(int(rows[0][0]) if rows else -1,)]
        return [tuple(int(v) for v in r) for r in rows]


def tl_cpus(spec):
    """The cpu ids of a `taskset` list such as `0-5` or `0-3,8`."""
    out = []
    for part in str(spec).split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


# ---------------------------------------------------------------- DuckDB with DuckPGQ

GRAPH_DDL = """CREATE PROPERTY GRAPH g VERTEX TABLES (person, message, tag) EDGE TABLES (
 knows SOURCE KEY (src) REFERENCES person (id) DESTINATION KEY (dst) REFERENCES person (id) LABEL knows,
 has_tag SOURCE KEY (message) REFERENCES message (id) DESTINATION KEY (tag) REFERENCES tag (id) LABEL has_tag,
 message AS has_creator SOURCE KEY (id) REFERENCES message (id) DESTINATION KEY (creator) REFERENCES person (id) LABEL has_creator)"""


def pgq_text(qid, b):
    """SQL/PGQ text of a cell. A graph query binds no parameter, so the integers are written into the text and a name is quoted."""
    if qid == "G01":
        return (
            f"SELECT f, since FROM GRAPH_TABLE (g MATCH (a:person WHERE a.id = {int(b[0])})-[k:knows]->(f:person) COLUMNS (f.id AS f, k.since AS since)) "
            "ORDER BY since DESC, f"
        )
    if qid == "G02":
        name = str(b[1]).replace("'", "''")
        return (
            f"SELECT x, min(d) AS dist FROM GRAPH_TABLE (g MATCH p = ANY SHORTEST (a:person WHERE a.id = {int(b[0])})-[k:knows]->{{1,3}}(f:person) "
            f"COLUMNS (f.id AS x, f.first_name AS n, path_length(p) AS d)) WHERE n = '{name}' AND x <> {int(b[0])} GROUP BY x ORDER BY dist, x LIMIT 20"
        )
    if qid == "G03":
        return (
            f"SELECT min(d) FROM GRAPH_TABLE (g MATCH p = ANY SHORTEST (a:person WHERE a.id = {int(b[0])})-[k:knows]->{{1,{DEPTH}}}(f:person WHERE f.id = {int(b[1])}) "
            "COLUMNS (path_length(p) AS d))"
        )
    if qid == "G04":
        return (
            f"SELECT count(DISTINCT x) FROM GRAPH_TABLE (g MATCH (a:person WHERE a.id = {int(b[0])})-[k:knows]->{{1,4}}(f:person) COLUMNS (f.id AS x)) "
            f"WHERE x <> {int(b[0])}"
        )
    if qid == "G05":
        return (
            f"SELECT f, count(m) AS c FROM GRAPH_TABLE (g MATCH (a:person WHERE a.id = {int(b[0])})-[k:knows]->(f:person) COLUMNS (f.id AS f)) "
            "LEFT JOIN (SELECT m, creator FROM GRAPH_TABLE (g MATCH (m0:message)-[h:has_creator]->(c:person) COLUMNS (m0.id AS m, c.id AS creator))) ON creator = f "
            "GROUP BY f ORDER BY c DESC, f LIMIT 10"
        )
    if qid == "G06":
        return (
            "SELECT count(*) FROM GRAPH_TABLE (g MATCH (a:person)-[k:knows]->(b:person)-[k2:knows]->(c:person), (a:person)-[k3:knows]->(c:person) "
            "COLUMNS (a.id AS x, b.id AS y, c.id AS z)) WHERE x < y AND y < z"
        )
    if qid == "G07":
        return "SELECT count(*) FROM GRAPH_TABLE (g MATCH (a:person)-[k:knows]->(b:person)-[k2:knows]->(c:person) COLUMNS (a.id AS x, c.id AS z)) WHERE x <> z"
    if qid == "G08":
        return (
            "SELECT t1, t2, count(*) AS c FROM GRAPH_TABLE (g MATCH (a:tag)<-[h1:has_tag]-(m:message)-[h2:has_tag]->(b:tag) COLUMNS (a.id AS t1, b.id AS t2)) "
            "WHERE t1 < t2 GROUP BY t1, t2 ORDER BY c DESC, t1, t2 LIMIT 10"
        )
    if qid == "G09":
        return (
            "SELECT p.city, count(DISTINCT p.id), count(m.m) FROM person p LEFT JOIN GRAPH_TABLE (g MATCH (q:person)<-[h:has_creator]-(m0:message) "
            "COLUMNS (q.id AS pid, m0.id AS m)) m ON m.pid = p.id GROUP BY p.city ORDER BY p.city"
        )
    raise KeyError(qid)


class GraphDuckPGQ(graph_base.GraphBase, tl.DuckDBEngine):
    name = "duckdb_duckpgq"
    OWN_JOB = True
    FILE = "graph_lanes_pgq.duckdb"
    DESIGN_ROW = "duckdb"
    ANALYTICS_KEY = "duckdb_duckpgq"
    FORMS = {q: ["pgq"] for q in CYPHER_LB}
    SCAN_CELLS = set()
    BULK_PATH = (
        "`INSERT ... SELECT FROM read_csv` (DuckDB's CSV bulk path), then `CREATE PROPERTY GRAPH` over the tables"
    )
    TABLES_DDL = [
        "CREATE TABLE person (id BIGINT PRIMARY KEY, first_name TEXT NOT NULL, city BIGINT NOT NULL)",
        "CREATE TABLE knows (src BIGINT NOT NULL, dst BIGINT NOT NULL, since BIGINT NOT NULL)",
        "CREATE TABLE message (id BIGINT PRIMARY KEY, creator BIGINT NOT NULL)",
        "CREATE TABLE tag (id BIGINT PRIMARY KEY)",
        "CREATE TABLE has_tag (message BIGINT NOT NULL, tag BIGINT NOT NULL)",
    ]

    def _pgq(self, cx):
        cx.execute("INSTALL duckpgq FROM community; LOAD duckpgq;")
        bench_common.duckpgq_enable(cx)
        cx.execute(GRAPH_DDL)

    def load(self, data_dir, store):
        import duckdb

        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, self.FILE)
        for suffix in ("", ".wal"):
            if os.path.exists(path + suffix):
                os.remove(path + suffix)
        self.duckdb = duckdb
        cx = duckdb.connect(path, config=self.duckdb_config())
        t0 = time.time()
        for s in self.TABLES_DDL:
            cx.execute(s)
        counts = {}
        for t in data.TABLES:
            cx.execute(
                f"INSERT INTO {t} SELECT * FROM read_csv('{os.path.join(data_dir, data.LOAD, t + '.csv')}', header=true)"
            )
            counts[t] = cx.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        cx.execute("CHECKPOINT")
        cx.close()
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            "store_bytes": os.path.getsize(path),
            "bulk_path": self.BULK_PATH,
            "indexes": ["primary keys"],
        }

    def open(self, store, run_dir, writable):
        import duckdb

        self.duckdb = duckdb
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, self.FILE)
        tl.pagecache.copyfile(
            os.path.join(store, self.FILE), dst
        )  # the property graph is created in the copy (the catalog entry is a write)
        self.cx = duckdb.connect(dst, config=self.duckdb_config())
        self._pgq(self.cx)

    def version(self):
        ext = self.cx.execute(
            "SELECT extension_version FROM duckdb_extensions() WHERE extension_name = 'duckpgq'"
        ).fetchone()
        return f"duckdb {self.duckdb.__version__} + duckpgq {ext[0] if ext else '?'}"

    def counts(self):
        return {t: int(self.cx.execute(f"SELECT count(*) FROM {t}").fetchone()[0]) for t in data.TABLES}

    def pgq(self, qid, binding):
        if qid == "G03" and binding[0] == binding[1]:
            return [(0,)]
        rows = self.cx.execute(pgq_text(qid, binding)).fetchall()
        if qid == "G03":
            return [(int(rows[0][0]) if rows and rows[0][0] is not None else -1,)]
        return [tuple(int(v) for v in r) for r in rows]


CLASSES = (GraphLadybug, GraphDuckPGQ)
