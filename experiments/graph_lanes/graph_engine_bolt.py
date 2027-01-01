"""Neo4j in the graph lanes: a served engine (a child of the driver in the test's one container, which is the image pinned by digest; `neo4j_server`), one openCypher text over Bolt through the `neo4j` Python driver
(the engines' own documented client path). One engine among the peers of the lane: nothing here is a claim about quality, it records what the class does.

Roster and pins (COMPARATORS.md): `neo4j@sha256:1d3f7f7a...` (2026.11.0 community), driver `neo4j==6.4.1`.

Graph model: `(:Person {id, first_name, city})`, `(:Message {id})-[:HAS_CREATOR]->(:Person)`, `(:Message)-[:HAS_TAG]->(:Tag {id})`, and
`(:Person)-[:KNOWS {since}]->(:Person)` once per DIRECTION of a friendship (the file holds both directions, so a cell counts what the SQL forms count).

Load: the
vendor's offline bulk path, `neo4j-admin database import full` from CSV files that the harness writes from the same five tables, into an empty data directory (design 3.0: "the initial
load uses the bulk-load path only and names it", decided in humemai/mmdbbench#336); then the server starts and the index on every label's `id` is created and awaited. `UNWIND`
batches are not used by any cell of this class. The index (`CREATE INDEX FOR (n:L) ON (n.id)`) is populated in the background, so the
load waits (`CALL db.awaitIndexes()`). The loaded database is stopped cleanly and kept as a directory of the store folder; every run copies the directory and starts its own server.

Memory: Neo4j uses the common maximum heap. The page cache follows the pinned image's
recommendation where available, otherwise a quarter of the cell budget.
Durability: Neo4j syncs at every commit, so the write cells (#896) run at that one setting, flagged `stricter than the class`, and there is no check cell.

Analytics option (#272): `graph_options.py` (`neo4j` row: the GDS projection is a plugin the kit does not load); it has no option arm, the row says `default`.

Forms: `cypher` is the one text; G03 first tries the engine's own shortest-path form (`shortestPath`), then the
plain bounded variable-length pattern as a rewrite.
"""

import csv
import os

import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import memory_peak  # noqa: E402
import time_limits  # noqa: E402
import bounded_class as bc  # noqa: E402

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import graph_writes as writes  # noqa: E402
import table_engines as tl  # noqa: E402
import neo4j_server  # noqa: E402
import vendor_memory  # noqa: E402

NEO4J_IMAGE = os.environ.get(
    "GRAPHLANES_NEO4J_IMAGE", "neo4j@sha256:1d3f7f7ac5e7786b674675fbc2868fab48c0468aa6a09c7f2948c99ea9c36699"
)
NEO4J_PASSWORD = "dbbenchpass"
INGEST_BATCH = 5000
LABELS = ("Person", "Message", "Tag")
DEPTH = data.MAX_DEPTH

CYPHER = {
    "G01": "MATCH (:Person {id: $p})-[k:KNOWS]->(f:Person) RETURN f.id, k.since ORDER BY k.since DESC, f.id",
    "G02": (
        "MATCH path = (:Person {id: $p})-[:KNOWS*1..3]->(q:Person) WHERE q.first_name = $name AND q.id <> $p "
        "RETURN q.id, min(length(path)) AS dist ORDER BY dist, q.id LIMIT 20"  # `length(path)`, not `size(relationships(path))`: Neo4j's planner prunes with the first (VarLengthExpand(Pruning))
    ),
    "G03": f"MATCH path = (:Person {{id: $a}})-[:KNOWS*1..{DEPTH}]->(:Person {{id: $b}}) RETURN min(size(relationships(path)))",
    "G04": "MATCH (:Person {id: $p})-[:KNOWS*1..4]->(q:Person) WHERE q.id <> $p RETURN count(DISTINCT q)",
    "G05": (
        "MATCH (:Person {id: $p})-[:KNOWS]->(f:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(f) RETURN f.id, count(m) AS c ORDER BY c DESC, f.id LIMIT 10"
    ),
    "G06": (
        "MATCH (x:Person)-[:KNOWS]->(y:Person)-[:KNOWS]->(z:Person), (x)-[:KNOWS]->(z) WHERE x.id < y.id AND y.id < z.id RETURN count(*)"
    ),
    "G07": "MATCH (a:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(c:Person) WHERE a.id <> c.id RETURN count(*)",
    "G08": (
        "MATCH (m:Message)-[:HAS_TAG]->(t1:Tag), (m)-[:HAS_TAG]->(t2:Tag) WHERE t1.id < t2.id "
        "RETURN t1.id, t2.id, count(*) AS c ORDER BY c DESC, t1.id, t2.id LIMIT 10"
    ),
    "G09": "MATCH (p:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(p) RETURN p.city, count(DISTINCT p), count(m) ORDER BY p.city",
}


def cypher_params(qid, binding):
    if qid == "G02":
        return {"p": binding[0], "name": binding[1]}
    if qid == "G03":
        return {"a": binding[0], "b": binding[1]}
    if qid in ("G01", "G04", "G05"):
        return {"p": binding[0]}
    return {}


class GraphBolt(graph_base.GraphBase, neo4j_server.Neo4jServer, tl.Engine):
    """What the Bolt engines share: the server (a child in the test's container, on a data directory), the Bolt session and the queries."""

    klass = "served"
    IMAGE = ""
    AUTH = None
    FORMS = {q: ["cypher"] for q in CYPHER}
    SCAN_CELLS = set()
    CLASS_SETTINGS = {bc.BOUNDED: {}, bc.STRICT: {}}

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability=durability, **kw)
        self.driver = None

    @classmethod
    def unavailable_reason(cls):
        return neo4j_server.unavailable_reason(cls.IMAGE)

    def index_ddl(self, label):
        raise NotImplementedError

    def await_indexes(self, s):
        pass

    # -- the server
    def server_env(self):
        raise NotImplementedError

    def _start(self, data):
        self.start_server(data, self.server_env())

    def _stop(self, clean):
        """A clean stop, or the kill of a server whose data is thrown away."""
        self.close_driver()
        if self.server is not None:
            if clean:
                self.stop_server()
            elif self.server.poll() is None:
                self.kill_server()

    def close(self):
        self.close_driver()
        self.close_server()

    # -- several clients (#1065): each is a process with its own driver on the server in the test's container
    def client_connect(self, writes):
        import neo4j

        # a client that writes: the driver would replay some failed autocommit statements itself, uncounted
        once = {"disable_auto_commit_retries": True} if writes else {}
        self.driver = neo4j.GraphDatabase.driver(f"bolt://127.0.0.1:{self.port}", auth=self.AUTH, **once)

    def client_close(self):
        self.close_driver()  # only the driver: the server is the cell's

    def is_conflict(self, exc):
        """A transaction the server ended for a deadlock or a lock another one holds: nothing of it is committed."""
        return str(getattr(exc, "code", "")).startswith("Neo.TransientError.Transaction.")

    def check_counts(self, counts, tables):
        want = {
            "person": len(tables["person"]),
            "knows": len(tables["knows"]),
            "message": len(tables["message"]),
            "tag": len(tables["tag"]),
            "has_tag": len(tables["has_tag"]),
        }
        if counts != want:
            raise RuntimeError(f"{self.name} load: stored {counts}, the tables hold {want}")

    def counts_in(self, s):
        one = lambda q: s.run(q).single()[0]  # noqa: E731
        return {
            "person": one("MATCH (n:Person) RETURN count(n)"),
            "knows": one("MATCH ()-[r:KNOWS]->() RETURN count(r)"),
            "message": one("MATCH (n:Message) RETURN count(n)"),
            "tag": one("MATCH (n:Tag) RETURN count(n)"),
            "has_tag": one("MATCH ()-[r:HAS_TAG]->() RETURN count(r)"),
        }

    # -- open
    def open(self, store, run_dir, writable):
        self.run_vol = self.clone_store(
            store, run_dir
        )  # a copy, out of the page cache before the server starts on it (T6)
        self._start(self.run_vol)

    # -- reads
    def server_version(self):
        raise NotImplementedError

    def version(self):
        return self.server_version()

    def settings(self):
        return {}

    def run(self, text, params):
        with self.driver.session() as s:
            return [tuple(r.values()) for r in s.run(text, **params)]

    def cypher(self, qid, binding):
        rows = self.run(CYPHER[qid], cypher_params(qid, binding))
        if qid == "G03":
            return [(rows[0][0] if rows and rows[0][0] is not None else -1,)] if binding[0] != binding[1] else [(0,)]
        return [tuple(int(v) for v in r) for r in rows]

    def is_syntax_error(self, exc):
        m = f"{type(exc).__name__} {exc}".lower()
        return "syntaxerror" in m or "syntax error" in m or "mismatched input" in m


IMPORT_DIR = "/import"  # replaced by the folder of the CSV files at each import
NEO4J_IMPORT_FILES = {  # file -> (header, rows of the tables); the ID columns of a node file are stored as the property `id` (an integer: `--id-type=integer`)
    "person.csv": ("id:ID(Person),first_name,city:long", lambda t: [(i, f, c) for i, f, c in t["person"]]),
    "message.csv": ("id:ID(Message)", lambda t: [(m,) for m, _ in t["message"]]),
    "tag.csv": ("id:ID(Tag)", lambda t: list(t["tag"])),
    "knows.csv": (":START_ID(Person),:END_ID(Person),since:long", lambda t: list(t["knows"])),
    "has_creator.csv": (":START_ID(Message),:END_ID(Person)", lambda t: list(t["message"])),
    "has_tag.csv": (":START_ID(Message),:END_ID(Tag)", lambda t: list(t["has_tag"])),
}
NEO4J_IMPORT_ARGS = [
    "database",
    "import",
    "full",
    "neo4j",
    "--overwrite-destination",
    "--id-type=integer",
    "--bad-tolerance=0",
    f"--nodes=Person={IMPORT_DIR}/person.csv",
    f"--nodes=Message={IMPORT_DIR}/message.csv",
    f"--nodes=Tag={IMPORT_DIR}/tag.csv",
    f"--relationships=KNOWS={IMPORT_DIR}/knows.csv",
    f"--relationships=HAS_CREATOR={IMPORT_DIR}/has_creator.csv",
    f"--relationships=HAS_TAG={IMPORT_DIR}/has_tag.csv",
]  # the database name comes first: the options `--nodes` and `--relationships` take any number of files and would read a name after them as a file


def write_neo4j_import_files(tables, out):
    """The CSV files of `neo4j-admin database import full` (header in the file, as the vendor's format asks), written from the five tables of the data root."""
    os.makedirs(out, exist_ok=True)
    for name, (header, rows) in NEO4J_IMPORT_FILES.items():
        with open(os.path.join(out, name), "w", newline="", encoding="utf-8") as fh:
            fh.write(header + "\n")
            csv.writer(fh).writerows(rows(tables))
    return sorted(NEO4J_IMPORT_FILES)


class GraphNeo4j(writes.CypherWrites, GraphBolt):
    name = "neo4j"
    BULK_PATH = (
        "`neo4j-admin database import full` from CSV files written from the same tables (the vendor's offline bulk path, `--id-type=integer`, `--bad-tolerance=0`), "
        "then the server starts and the index on `id` of every label is created and awaited; `UNWIND` batches are not used for the initial load"
    )
    IMAGE = NEO4J_IMAGE
    AUTH = ("neo4j", NEO4J_PASSWORD)
    DESIGN_ROW = "neo4j"
    ANALYTICS_KEY = "neo4j"
    FORMS = {**GraphBolt.FORMS, "G03": ["cypher_shortest", "cypher"]}

    def memory(self):
        return vendor_memory.neo4j_memory(self.mem_gb)

    def memory_floor_mb(self):
        """Neo4j refuses to start when heap + page cache do not fit its container, so the container is never smaller than heap + page cache + the JVM's native memory
        (`vendor_memory.container_memory`), in the calibration and in the timed pass, whatever limit the queue learned."""
        heap, cache, _ = self.memory()
        return vendor_memory.neo4j_floor_mib(heap, cache)

    def server_env(self):
        heap, cache, _ = self.memory()
        return {
            "NEO4J_AUTH": f"neo4j/{NEO4J_PASSWORD}",
            "NEO4J_server_memory_heap_max__size": heap,
            "NEO4J_server_memory_pagecache_size": cache,
        }

    def index_ddl(self, label):
        return f"CREATE INDEX IF NOT EXISTS FOR (n:{label}) ON (n.id)"

    INDEX_WAIT_S = time_limits.INDEX_WAIT_S  # populating indexes over a full graph can pass the five-minute default of db.awaitIndexes; an index that fails still raises

    def await_indexes(self, s):
        s.run("CALL db.awaitIndexes($t)", t=self.INDEX_WAIT_S).consume()

    def server_version(self):
        with self.driver.session() as s:
            return "neo4j " + s.run("CALL dbms.components() YIELD versions RETURN versions[0] AS v").single()["v"]

    def settings(self):
        heap, cache, source = self.memory()
        return {"heap": heap, "pagecache": cache, "memory_source": source}

    def load(self, data_dir, store):
        golden = self.new_golden(store, "gl_neo4j_golden")
        tables = self.read_input(data_dir)
        csv_dir = tempfile.mkdtemp(prefix=self.DATA_DIR + "-csv-", dir=os.path.abspath(store))
        ok = False
        try:
            self.write_import_files(tables, csv_dir)  # file writing is apart from the clock of the load (#883)
            t0 = time.time()
            memory_peak.stage("data")
            heap, _, _ = self.memory()
            neo4j_server.run_admin(
                golden,
                {"NEO4J_AUTH": "none", "NEO4J_server_memory_heap_max__size": heap},
                *(a.replace(IMPORT_DIR, ".") for a in self.import_args()),
                cwd=csv_dir,  # relative names: `neo4j-admin` splits a file list at commas, which a work folder's path may hold
            )
            self.import_s = time.time() - t0
            memory_peak.stage("prepare")  # the start of the server is no part of the import or the index build
            t_start = time.time()
            self._start(golden)
            container_start_s = time.time() - t_start  # the server start is apart from the clock of the load (#883)
            t1 = time.time()
            with self.driver.session() as s:
                memory_peak.stage("index")
                for label in self.LABELS:
                    s.run(self.index_ddl(label)).consume()
                self.await_indexes(s)
                build_s = self.import_s + (time.time() - t1)
                memory_peak.stage("check")
                counts = self.counts_in(s)
            self.check_counts(counts, tables)
            version = self.server_version()
            ok = True
        finally:
            try:
                self._stop(clean=True)
            finally:
                shutil.rmtree(csv_dir, ignore_errors=True)
                if not ok:
                    self.drop_golden(golden)
        self.save_store(store, golden, self.IMAGE)
        return {
            "build_s": build_s,
            "container_start_s": container_start_s,
            "import_s": self.import_s,
            "rows": counts,
            "bulk_path": self.BULK_PATH,
            "indexes": [f"{lb}(id)" for lb in self.LABELS],
            "server_version": version,
        }

    LABELS = LABELS

    def read_input(self, data_dir):
        return data.read_tables(data_dir)

    def write_import_files(self, tables, out):
        write_neo4j_import_files(tables, out)

    def import_args(self):
        return NEO4J_IMPORT_ARGS

    def cypher_shortest(self, qid, binding):
        a, b = binding
        if a == b:
            return [(0,)]
        rows = self.run(
            f"MATCH (a:Person {{id: $a}}), (b:Person {{id: $b}}), path = shortestPath((a)-[:KNOWS*..{DEPTH}]->(b)) RETURN length(path)",
            {"a": a, "b": b},
        )
        return [(int(rows[0][0]) if rows else -1,)]

    # -- the write cells (#896): one auto-commit transaction per statement, the openCypher of `graph_writes.CYPHER` (https://neo4j.com/docs/cypher-manual/current/clauses/merge/ and the create, set and delete pages)
    def cy_write(self, text, params):
        self.run(text, params)

    def cy_read(self, text, params):
        return self.run(text, params)

    def counts(self):
        with self.driver.session() as s:
            return self.counts_in(s)


CLASSES = (GraphNeo4j,)
