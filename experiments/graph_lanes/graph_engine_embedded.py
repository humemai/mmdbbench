"""LadybugDB in the graph lanes: an embedded engine with its own language (Cypher). One engine among the peers of the lane:
nothing here is a claim about quality, it records what the class does.

LadybugDB (`ladybug==0.24.1`): node tables Person, Message, Tag; rel tables KNOWS (once per direction), HAS_CREATOR, HAS_TAG; bulk load by `COPY ... FROM` the lane's CSV
files (the engine's own bulk path). Cypher text: as the Bolt engines, with `length(path)`; G03 uses the engine's `* SHORTEST 1..8` form. The thread pool is the
cell's cpu count and the buffer pool 80 percent of the cell's memory, both read back from the engine. A bare `*1..8` pattern enumerates paths without dedup, so it is not
offered for G03 (it does not finish on a graph with hundreds of friends of friends); the cell uses `SHORTEST`.

Analytics option (#272): see `graph_options.py` (LadybugDB: `PROJECT_GRAPH` is not materialized); every row says `default`.
"""

import copy
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import graph_writes as writes  # noqa: E402
import table_engines as tl  # noqa: E402
import memory_peak  # noqa: E402
import hostjob  # noqa: E402

DEPTH = data.MAX_DEPTH

CYPHER_LB = {
    "G01": "MATCH (:Person {id: $p})-[k:KNOWS]->(f:Person) RETURN f.id, k.since ORDER BY k.since DESC, f.id",
    "G02": (
        "MATCH path = (:Person {id: $p})-[:KNOWS* SHORTEST 1..3]->(q:Person) WHERE q.first_name = $name AND q.id <> $p "
        "RETURN q.id, min(length(path)) AS dist ORDER BY dist, q.id LIMIT 20"
    ),
    "G03": f"MATCH path = (:Person {{id: $a}})-[:KNOWS* SHORTEST 1..{DEPTH}]->(:Person {{id: $b}}) RETURN length(path)",
    "G04": "MATCH (:Person {id: $p})-[:KNOWS* SHORTEST 1..4]->(q:Person) WHERE q.id <> $p RETURN count(DISTINCT q)",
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


class GraphLadybug(writes.CypherWrites, graph_base.GraphBase, tl.Engine):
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
        return hostjob.cores_of(self.cpus)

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

    # -- several clients (#1065): one process holds the database, so the clients are its threads, each with its own connection
    def client_mode(self, writes):
        return "threads"

    def client_thread_copy(self):
        one = copy.copy(self)
        one.cx = self.lb.Connection(self.db)
        return one

    def client_close(self):
        self.cx.close()

    def is_conflict(self, exc):
        """One write transaction at a time: a statement that finds another one open, or that lost to it, changed nothing."""
        m = str(exc).lower()
        return "one write transaction" in m or "write-write conflict" in m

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
        self._db(path)
        t0 = (
            time.time()
        )  # the first statement after the database is open; the id file above is file writing, apart from the clock
        memory_peak.stage("data")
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
        build_s = time.time() - t0
        memory_peak.stage("check")
        counts = self.counts()
        self.close()
        os.remove(ids)
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": os.path.getsize(path),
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

    # -- the write cells (#896): each statement is its own transaction (https://docs.ladybugdb.com/cypher/transaction/), the openCypher of `graph_writes.CYPHER`
    def cy_write(self, text, params):
        self._rows(text, params)

    def cy_read(self, text, params):
        return self._rows(text, params)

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


CLASSES = (GraphLadybug,)
