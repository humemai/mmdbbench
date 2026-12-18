"""Neo4j and Memgraph in the graph lanes: two served engines (containers, pinned by digest), one openCypher text over Bolt through the `neo4j` Python driver
(the engines' own documented client path). One engine among the peers of the lane: nothing here is a claim about quality, it records what the class does.

Roster and pins (COMPARATORS.md): `neo4j@sha256:b022ed34...` (2026.10.2 community), `memgraph/memgraph@sha256:c7478d17...` (3.14.0), driver `neo4j==6.4.1`.

Graph model, the same for both: `(:Person {id, first_name, city})`, `(:Message {id})-[:HAS_CREATOR]->(:Person)`, `(:Message)-[:HAS_TAG]->(:Tag {id})`, and
`(:Person)-[:KNOWS {since}]->(:Person)` once per DIRECTION of a friendship (the file holds both directions, so a cell counts what the SQL forms count).

Load: Memgraph: an index on every label's `id` first, then `UNWIND $rows` batches over Bolt (its standard client bulk path), `INGEST_BATCH` rows per statement. Neo4j: the
vendor's offline bulk path, `neo4j-admin database import full` from CSV files that the harness writes from the same five tables, into the empty data volume (design 3.0: "the initial
load uses the bulk-load path only and names it", decided in humemai/mmdbbench#336); then the server starts and the index on every label's `id` is created and awaited. `UNWIND`
batches stay for the insert cells of a write lane (none in this first cut). The index DDL differs (`CREATE INDEX FOR (n:L) ON (n.id)` for Neo4j, `CREATE INDEX ON :L(id)` for Memgraph) and Neo4j populates its index in the background, so the
load waits (`CALL db.awaitIndexes()`). The loaded database is stopped cleanly into a docker volume; every run copies the volume and starts its own container.

Memory (design 3.0, "the memory budget of the cell in the vendor's proportion"): Neo4j takes the heap and page cache of `vendor_memory.NEO4J_MEMORY` for the
cap of the cell (the `neo4j-admin server memory-recommendation` values of the pinned image); a cap below the table (the CI smoke) takes 45 percent of it for the heap and
25 percent for the page cache, and the values are read back from the server onto the row. Memgraph takes `--memory-limit` at 90 percent of the cap (its own limit
ignores the cgroup, `l2_graph.py`). Durability: reads only in this first cut, so no class applies; the strict and bounded settings of 6.6 are the write cells' (next step).

Analytics option (#272): `graph_options.py` (`neo4j` row: the GDS projection is a plugin the kit does not load; Memgraph has no analytics structure); neither engine has an option arm, the row says `default`.

Forms: `cypher` is the one text; G03 first tries the engine's own shortest-path form (`shortestPath` for Neo4j, the `*BFS` expansion for Memgraph), then the
plain bounded variable-length pattern as a rewrite.
"""

import csv
import os

import shutil
import subprocess
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import bounded_class as bc  # noqa: E402

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import table_engines as tl  # noqa: E402
import vendor_memory  # noqa: E402

NEO4J_IMAGE = os.environ.get(
    "GRAPHLANES_NEO4J_IMAGE", "neo4j@sha256:b022ed3441c7dbf07cdc8ddddeccc370dff1181aa1ce126158ae29a13817c854"
)
MEMGRAPH_IMAGE = os.environ.get(
    "GRAPHLANES_MEMGRAPH_IMAGE",
    "memgraph/memgraph@sha256:c7478d1737edb77fa2b1fcd4e37e34a68f10272d0ec7d7f9aa92d0afc8e0be9f",
)
NEO4J_PASSWORD = "dbbenchpass"
INGEST_BATCH = 5000
LABELS = ("Person", "Message", "Tag")
DEPTH = data.MAX_DEPTH

CYPHER = {
    "G01": "MATCH (:Person {id: $p})-[k:KNOWS]->(f:Person) RETURN f.id, k.since ORDER BY k.since DESC, f.id",
    "G02": (
        "MATCH path = (:Person {id: $p})-[:KNOWS*1..3]->(q:Person) WHERE q.first_name = $name AND q.id <> $p "
        "RETURN q.id, min(size(relationships(path))) AS dist ORDER BY dist, q.id LIMIT 20"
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


def _docker(*args, check=True):
    r = subprocess.run(["docker", *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"docker {args[0]} failed: {r.stderr.strip()[:300]}")
    return r


class GraphBolt(graph_base.GraphBase, tl.Engine):
    """What Neo4j and Memgraph share: the container lifecycle (start, stop cleanly, copy the volume), the Bolt session and the load by `UNWIND`."""

    klass = "served"
    IMAGE = ""
    BOLT_PORT = 7687
    DATA_DIR = ""
    AUTH = None
    FORMS = {q: ["cypher"] for q in CYPHER}
    SCAN_CELLS = set()
    BULK_PATH = (
        "`UNWIND $rows` batches over Bolt (the engines' standard client bulk path), the index on `id` created first"
    )
    CLASS_SETTINGS = {bc.BOUNDED: {}, bc.STRICT: {}}

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability=durability, **kw)
        self.cname = self.volume = self.driver = None

    # -- the container
    def container_args(self):
        raise NotImplementedError

    def server_flags(self):
        return []

    def index_ddl(self, label):
        raise NotImplementedError

    def await_indexes(self, s):
        pass

    def _start(self, volume):
        cname = f"gl-{self.name}-{uuid.uuid4().hex[:10]}"
        self.cname = cname
        args = [
            "run",
            "-d",
            "--name",
            cname,
            *tl.JOB_LABEL,
            "--label",
            tl.LABEL,
            "--label",
            tl.RUN_LABEL,
            "--cpuset-cpus",
            self.cpus,
            "--cpus",
            str(tl.cores_of(self.cpus)),
            "--memory",
            tl.docker_memory(self.mem_gb),
            *self.container_args(),
            "-v",
            f"{volume}:{self.DATA_DIR}",
            "-p",
            f"127.0.0.1::{self.BOLT_PORT}",
            self.IMAGE,
            *self.server_flags(),
        ]
        with tl.term_deferred():
            _docker(*args)
        try:
            port = int(_docker("port", cname, f"{self.BOLT_PORT}/tcp").stdout.split(":")[-1].strip())
        except RuntimeError as e:
            raise RuntimeError(
                f"{self.name} did not start: {e}; " + _docker("logs", "--tail", "8", cname, check=False).stderr[-400:]
            )
        import neo4j

        self.neo4j = neo4j
        deadline = time.time() + 240
        while True:
            try:
                self.driver = neo4j.GraphDatabase.driver(f"bolt://127.0.0.1:{port}", auth=self.AUTH)
                self.driver.verify_connectivity()
                return
            except Exception:
                if self.driver:
                    self.driver.close()
                    self.driver = None
                if time.time() > deadline:
                    raise RuntimeError(
                        f"{self.name} did not start: "
                        + _docker("logs", "--tail", "8", cname, check=False).stderr[-400:]
                    )
                time.sleep(1)

    def _stop(self, clean):
        if self.driver:
            self.driver.close()
            self.driver = None
        if self.cname:
            _docker("stop", "-t", "120" if clean else "5", self.cname, check=False)
            tl.remove_container(self.cname, check=False)
            self.cname = None

    def close(self):
        self._stop(clean=False)
        if self.volume and getattr(self, "own_volume", False):
            _docker("volume", "rm", "-f", self.volume, check=False)
        self.volume = None

    # -- load and open
    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        golden = f"gl_{self.name}_{uuid.uuid4().hex[:8]}"
        _docker("volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, golden)
        tables = data.read_tables(data_dir)
        t0 = time.time()
        self._start(golden)
        try:
            with self.driver.session() as s:
                for label in LABELS:
                    s.run(self.index_ddl(label)).consume()
                self.await_indexes(s)
                self.unwind(
                    s, "UNWIND $rows AS r CREATE (:Person {id: r[0], first_name: r[1], city: r[2]})", tables["person"]
                )
                self.unwind(s, "UNWIND $rows AS r CREATE (:Message {id: r[0]})", [(m,) for m, _ in tables["message"]])
                self.unwind(s, "UNWIND $rows AS r CREATE (:Tag {id: r[0]})", tables["tag"])
                self.unwind(
                    s,
                    "UNWIND $rows AS r MATCH (a:Person {id: r[0]}), (b:Person {id: r[1]}) CREATE (a)-[:KNOWS {since: r[2]}]->(b)",
                    tables["knows"],
                )
                self.unwind(
                    s,
                    "UNWIND $rows AS r MATCH (m:Message {id: r[0]}), (p:Person {id: r[1]}) CREATE (m)-[:HAS_CREATOR]->(p)",
                    tables["message"],
                )
                self.unwind(
                    s,
                    "UNWIND $rows AS r MATCH (m:Message {id: r[0]}), (t:Tag {id: r[1]}) CREATE (m)-[:HAS_TAG]->(t)",
                    tables["has_tag"],
                )
                counts = self.counts_in(s)
            version = self.server_version()
        finally:
            self._stop(clean=True)
        with open(os.path.join(store, "volume.txt"), "w") as fh:
            fh.write(golden)
        return {
            "build_s": time.time() - t0,
            "rows": counts,
            "store_bytes": None,
            "bulk_path": self.BULK_PATH,
            "indexes": [f"{lb}(id)" for lb in LABELS],
            "volume": golden,
            "server_version": version,
        }

    def unwind(self, s, stmt, rows):
        rows = [list(r) for r in rows]
        for i in range(0, len(rows), INGEST_BATCH):
            s.run(stmt, rows=rows[i : i + INGEST_BATCH]).consume()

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

    def open(self, store, run_dir, writable):
        golden = open(os.path.join(store, "volume.txt")).read().strip()
        self.volume = f"gl_run_{uuid.uuid4().hex[:10]}"
        self.own_volume = True
        _docker("volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, self.volume)
        _docker(
            "run",
            *tl.JOB_LABEL,
            "--rm",
            "--user",
            "0",
            "--entrypoint",
            "cp",
            "-v",
            f"{golden}:/from:ro",
            "-v",
            f"{self.volume}:/to",
            self.IMAGE,
            "-a",
            "/from/.",
            "/to/",
        )
        tl.pagecache.DROPS.evict_volume(
            "run volume", self.volume
        )  # T6: the copy leaves the cache before the server starts on it
        self._start(self.volume)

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


IMPORT_DIR = "/import"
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
        os.chmod(
            os.path.join(out, name), 0o644
        )  # the importer runs as another user in the container, whatever the umask of the host
    os.chmod(out, 0o755)
    return sorted(NEO4J_IMPORT_FILES)


class GraphNeo4j(GraphBolt):
    name = "neo4j"
    BULK_PATH = (
        "`neo4j-admin database import full` from CSV files written from the same tables (the vendor's offline bulk path, `--id-type=integer`, `--bad-tolerance=0`), "
        "then the server starts and the index on `id` of every label is created and awaited; `UNWIND` batches are not used for the initial load"
    )
    IMAGE = NEO4J_IMAGE
    DATA_DIR = "/data"
    AUTH = ("neo4j", NEO4J_PASSWORD)
    DESIGN_ROW = "neo4j"
    ANALYTICS_KEY = "neo4j"
    FORMS = {**GraphBolt.FORMS, "G03": ["cypher_shortest", "cypher"]}

    def memory(self):
        key = f"{int(self.mem_gb)}g"
        if key in vendor_memory.NEO4J_MEMORY:
            heap, cache = vendor_memory.NEO4J_MEMORY[key]
            return heap, cache, "vendor_memory.NEO4J_MEMORY"
        return (
            f"{int(self.mem_gb * 1024 * 0.45)}m",
            f"{int(self.mem_gb * 1024 * 0.25)}m",
            "smoke fallback: 45 and 25 percent of the cap",
        )

    def container_args(self):
        heap, cache, _ = self.memory()
        return [
            "-e",
            f"NEO4J_AUTH=neo4j/{NEO4J_PASSWORD}",
            "-e",
            f"NEO4J_server_memory_heap_initial__size={heap}",
            "-e",
            f"NEO4J_server_memory_heap_max__size={heap}",
            "-e",
            f"NEO4J_server_memory_pagecache_size={cache}",
        ]

    def index_ddl(self, label):
        return f"CREATE INDEX IF NOT EXISTS FOR (n:{label}) ON (n.id)"

    INDEX_WAIT_S = 3600  # populating indexes over a full graph can pass the five-minute default of db.awaitIndexes; an index that fails still raises

    def await_indexes(self, s):
        s.run("CALL db.awaitIndexes($t)", t=self.INDEX_WAIT_S).consume()

    def server_version(self):
        with self.driver.session() as s:
            return "neo4j " + s.run("CALL dbms.components() YIELD versions RETURN versions[0] AS v").single()["v"]

    def settings(self):
        heap, cache, source = self.memory()
        return {"heap": heap, "pagecache": cache, "memory_source": source}

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        golden = f"gl_{self.name}_{uuid.uuid4().hex[:8]}"
        _docker("volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, golden)
        tables = data.read_tables(data_dir)
        t0 = time.time()
        csv_dir = tempfile.mkdtemp(prefix="gl-neo4j-import-")
        ok = False
        try:
            write_neo4j_import_files(tables, csv_dir)
            heap, cache, _ = self.memory()
            self.cname = f"gl-neo4j-import-{uuid.uuid4().hex[:10]}"  # recorded so that a failed import is cleaned up
            r = subprocess.run(
                [
                    "docker",
                    "run",
                    *tl.JOB_LABEL,
                    "--rm",
                    "--name",
                    self.cname,
                    "--label",
                    tl.LABEL,
                    "--label",
                    tl.RUN_LABEL,
                    "--cpuset-cpus",
                    self.cpus,
                    "--cpus",
                    str(tl.cores_of(self.cpus)),
                    "--memory",
                    tl.docker_memory(self.mem_gb),
                    "-e",
                    "NEO4J_AUTH=none",
                    "-v",
                    f"{golden}:{self.DATA_DIR}",
                    "-v",
                    f"{csv_dir}:{IMPORT_DIR}:ro",
                    self.IMAGE,
                    "neo4j-admin",
                    *NEO4J_IMPORT_ARGS,
                ],
                capture_output=True,
                text=True,
            )
            self.cname = None
            if r.returncode:
                raise RuntimeError("neo4j-admin database import failed: " + (r.stdout + r.stderr).strip()[-600:])
            self.import_s = time.time() - t0
            self._start(golden)
            with self.driver.session() as s:
                for label in LABELS:
                    s.run(self.index_ddl(label)).consume()
                self.await_indexes(s)
                counts = self.counts_in(s)
            self.check_counts(counts, tables)
            version = self.server_version()
            ok = True
        finally:
            self._stop(clean=True)
            shutil.rmtree(csv_dir, ignore_errors=True)
            if not ok:
                _docker("volume", "rm", "-f", golden, check=False)
        with open(os.path.join(store, "volume.txt"), "w") as fh:
            fh.write(golden)
        return {
            "build_s": time.time() - t0,
            "import_s": self.import_s,
            "rows": counts,
            "store_bytes": None,
            "bulk_path": self.BULK_PATH,
            "indexes": [f"{lb}(id)" for lb in LABELS],
            "volume": golden,
            "server_version": version,
        }

    def cypher_shortest(self, qid, binding):
        a, b = binding
        if a == b:
            return [(0,)]
        rows = self.run(
            f"MATCH (a:Person {{id: $a}}), (b:Person {{id: $b}}), path = shortestPath((a)-[:KNOWS*..{DEPTH}]->(b)) RETURN length(path)",
            {"a": a, "b": b},
        )
        return [(int(rows[0][0]) if rows else -1,)]


class GraphMemgraph(GraphBolt):
    name = "memgraph"
    IMAGE = MEMGRAPH_IMAGE
    DATA_DIR = "/var/lib/memgraph"
    AUTH = None
    DESIGN_ROW = "memgraph"
    ANALYTICS_KEY = "memgraph"
    FORMS = {**GraphBolt.FORMS, "G03": ["cypher_bfs", "cypher"]}

    def container_args(self):
        return []

    def server_flags(self):
        return [
            f"--memory-limit={int(self.mem_gb * 1024 * 0.9)}",
            "--storage-snapshot-on-exit=true",
            "--data-recovery-on-startup=true",
            "--telemetry-enabled=false",
            f"--bolt-num-workers={tl.cores_of(self.cpus)}",  # Memgraph sizes all three from the host (FAIRNESS F6, mmdbbench#754)
            f"--storage-snapshot-thread-count={tl.cores_of(self.cpus)}",
            f"--storage-recovery-thread-count={tl.cores_of(self.cpus)}",
        ]

    def index_ddl(self, label):
        return f"CREATE INDEX ON :{label}(id)"

    def server_version(self):
        with self.driver.session() as s:
            return "memgraph " + s.run("SHOW VERSION").single()["version"]

    def settings(self):
        with self.driver.session() as s:
            cfg = {r["name"]: r["current_value"] for r in s.run("SHOW CONFIG")}
        return {
            k: cfg.get(k)
            for k in (
                "storage_mode",
                "memory_limit",
                "storage_wal_enabled",
                "storage_wal_file_flush_every_n_tx",
                "bolt_num_workers",
                "storage_snapshot_thread_count",
                "storage_recovery_thread_count",
            )
        }

    def cypher_bfs(self, qid, binding):
        a, b = binding
        if a == b:
            return [(0,)]
        rows = self.run(
            f"MATCH path = (:Person {{id: $a}})-[:KNOWS *BFS ..{DEPTH}]->(:Person {{id: $b}}) RETURN size(relationships(path))",
            {"a": a, "b": b},
        )
        return [(int(rows[0][0]) if rows else -1,)]


CLASSES = (GraphNeo4j, GraphMemgraph)
