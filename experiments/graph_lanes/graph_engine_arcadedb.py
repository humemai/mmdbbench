"""ArcadeDB in the graph lanes, embedded (the Python package, the engine in the process) and served (the pinned container, HTTP). One engine among the peers of the lane:
nothing here is a claim about quality, it records what the classes do.

Layout: vertex types Person (id, first_name, city), Message (id) and Tag (id), each with a UNIQUE index on `id`; edge types KNOWS (since, once per direction as in
the lane's file), HAS_CREATOR (message to person) and HAS_TAG (message to tag). The data model is the engine's own graph model (docs/next-design.md 6.2: ArcadeDB's SQL has
no ad hoc JOIN, so a graph cell is stated as a graph pattern).

Bulk path: embedded, `GraphBatch` (`db.graph_batch`, the engine's documented bulk graph loader) with the write-ahead log on and the edge count given; served, the
documented `POST /api/v1/batch/<db>` JSONL endpoint (the same loader), vertices first, edges naming their endpoints by `@id`. The indexes are created before the load
(the batch loader maintains them).

Query language: openCypher, the engine's documented language for graph patterns; the cells that openCypher cannot state in the pinned version have a second form in the
engine's own SQL (`TRAVERSE`, `MATCH`, `out()`), tried in order by `qualify` (a later form is a `rewrite`); a cell with neither is `cannot express` with the reason.
Durability: `txWalFlush` is a process-start setting (`-Darcadedb.txWalFlush` for the embedded engine, `JAVA_OPTS` for the container) and is read back from
`SELECT settings FROM schema:database` after the database is opened (design 6.6).
"""

import itertools
import json
import os

import shutil
import subprocess
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(os.path.dirname(HERE), "table_lanes")
for p_ in (HERE, TL, os.path.dirname(HERE)):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import arcadedb_build as ab  # noqa: E402
import bounded_class as bc  # noqa: E402

import graph_base  # noqa: E402
import graph_data as data  # noqa: E402
import graph_writes as writes  # noqa: E402
import table_engines as tl  # noqa: E402
import memory_peak  # noqa: E402
import vendor_memory  # noqa: E402
import time_limits  # noqa: E402
import hostjob  # noqa: E402

DEPTH = data.MAX_DEPTH
JAR_PIN = "==26.12.1.post1"  # the ArcadeDB wheels at the pin of adapter_ci.ARCADEDB_SPEC
SERVER_IMAGE = os.environ.get(
    "KV_ARCADEDB_IMAGE", ab.image("jvm")
)  # the key-value lane's pin; `arcadedb_server_native` runs the native image (arcadedb_build.variant)
USER, PASSWORD, DB = "root", "graphlane-local-only", "graphlanes"
TX_WAL_FLUSH = {bc.BOUNDED: 0, bc.STRICT: 1}
BATCH = 5000
PROCESS_FLUSH = {}

SCHEMA = [
    "CREATE VERTEX TYPE Person",
    "CREATE PROPERTY Person.id LONG",
    "CREATE PROPERTY Person.first_name STRING",
    "CREATE PROPERTY Person.city LONG",
    "CREATE VERTEX TYPE Message",
    "CREATE PROPERTY Message.id LONG",
    "CREATE VERTEX TYPE Tag",
    "CREATE PROPERTY Tag.id LONG",
    "CREATE EDGE TYPE KNOWS",
    "CREATE PROPERTY KNOWS.since LONG",
    "CREATE EDGE TYPE HAS_CREATOR",
    "CREATE EDGE TYPE HAS_TAG",
    "CREATE INDEX ON Person (id) UNIQUE",
    "CREATE INDEX ON Message (id) UNIQUE",
    "CREATE INDEX ON Tag (id) UNIQUE",
]

# openCypher: every column is aliased c0, c1, ... so that a row is read in column order whatever the order of the keys of a result.
CYPHER = {
    "G01": "MATCH (:Person {id: $p})-[k:KNOWS]->(f:Person) RETURN f.id AS c0, k.since AS c1 ORDER BY c1 DESC, c0",
    "G02": (
        "MATCH path = (:Person {id: $p})-[:KNOWS*1..3]->(q:Person) WHERE q.first_name = $name AND q.id <> $p "
        "RETURN q.id AS c0, min(length(path)) AS c1 ORDER BY c1, c0 LIMIT 20"
    ),
    "G03": f"MATCH path = shortestPath((:Person {{id: $a}})-[:KNOWS*1..{DEPTH}]->(:Person {{id: $b}})) RETURN length(path) AS c0",
    "G04": "MATCH (:Person {id: $p})-[:KNOWS*1..4]->(q:Person) WHERE q.id <> $p RETURN count(DISTINCT q) AS c0",
    "G05": (
        "MATCH (:Person {id: $p})-[:KNOWS]->(f:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(f) "
        "RETURN f.id AS c0, count(m) AS c1 ORDER BY c1 DESC, c0 LIMIT 10"
    ),
    "G06": "MATCH (x:Person)-[:KNOWS]->(y:Person)-[:KNOWS]->(z:Person), (x)-[:KNOWS]->(z) WHERE x.id < y.id AND y.id < z.id RETURN count(*) AS c0",
    "G07": "MATCH (a:Person)-[:KNOWS]->(:Person)-[:KNOWS]->(c:Person) WHERE a.id <> c.id RETURN count(*) AS c0",
    "G08": (
        "MATCH (m:Message)-[:HAS_TAG]->(t1:Tag), (m)-[:HAS_TAG]->(t2:Tag) WHERE t1.id < t2.id "
        "RETURN t1.id AS c0, t2.id AS c1, count(*) AS c2 ORDER BY c2 DESC, c0, c1 LIMIT 10"
    ),
    "G09": "MATCH (p:Person) OPTIONAL MATCH (m:Message)-[:HAS_CREATOR]->(p) RETURN p.city AS c0, count(DISTINCT p) AS c1, count(m) AS c2 ORDER BY c0",
}


def cypher_params(qid, b):
    if qid == "G02":
        return {"p": b[0], "name": b[1]}
    if qid == "G03":
        return {"a": b[0], "b": b[1]}
    if qid in ("G01", "G04", "G05"):
        return {"p": b[0]}
    return {}


def vertex_lines(plan):
    for label, tag, rows in plan["vertices"]:
        for r in rows:
            yield {"@type": "vertex", "@class": label, "@id": f"{tag}{r['id']}", **r}


def edge_lines(plan):
    for etype, pairs, props in plan["edges"]:
        for (a, b), p in zip(pairs, props or itertools.repeat(None)):
            yield {"@type": "edge", "@class": etype, "@from": a, "@to": b, **(p or {})}


def wal_flush(settings):
    for e in settings or []:
        if e.get("key") == "arcadedb.txWalFlush":
            return int(e["value"])
    return None


GAV_NAME = "glgav"
GAV_VIEWS = "SELECT FROM schema:graphAnalyticalViews"
# The Graph Analytical View of the `on` arm: every vertex and edge type of the lane (ArcadeDB 26.11.1 and later hands a view to a walk only when it covers every vertex type),
# the properties the cells read, `UPDATE MODE OFF` (the lane does not write). Created after the store is open, waited for until the engine says READY.
GAV_DDL = (
    f"CREATE GRAPH ANALYTICAL VIEW {GAV_NAME} VERTEX TYPES (Person, Message, Tag) EDGE TYPES (KNOWS, HAS_CREATOR, HAS_TAG) "
    "PROPERTIES (id, first_name, city) EDGE PROPERTIES (since) UPDATE MODE OFF"
)
GAV_VERTEX_TYPES, GAV_EDGE_TYPES = {"Person", "Message", "Tag"}, {"KNOWS", "HAS_CREATOR", "HAS_TAG"}


class ArcadeGraphBase(writes.CypherWrites, graph_base.GraphBase, tl.Engine):
    """What the embedded and the served class share: the cells in openCypher and in SQL, the counts and the read-back of the class."""

    DESIGN_ROW = "arcadedb"
    ANALYTICS_KEY = None
    ARM = "off"  # the arm of the Graph Analytical View (`graph_options`): `on` builds it after the store is open and only the graph lane's own registered classes ask for it (CLASSES below); `off` never builds one, so the classes of other lanes that reuse this base get none
    gav = None
    OWN_JOB = True
    FORMS = {q: ["cypher"] for q in CYPHER}
    SCAN_CELLS = set()
    CLASS_SETTINGS = {bc.BOUNDED: {"txWalFlush": 0}, bc.STRICT: {"txWalFlush": 1}}

    GAV_DDL, GAV_VERTEX_TYPES, GAV_EDGE_TYPES = GAV_DDL, GAV_VERTEX_TYPES, GAV_EDGE_TYPES
    SCHEMA = SCHEMA
    INDEXES = ["UNIQUE on Person(id), Message(id), Tag(id)"]

    def plan(self, data_dir):
        """What to load: the schema statements, the vertices as (type, key prefix, rows with an `id`), the edges as (type, [(from key, to key)], properties or None)."""
        t = data.read_tables(data_dir)
        self.tables = t
        return {
            "schema": self.SCHEMA,
            "vertices": [
                ("Person", "p", [{"id": p, "first_name": n, "city": c} for p, n, c in t["person"]]),
                ("Message", "m", [{"id": m} for m, _ in t["message"]]),
                ("Tag", "t", [{"id": x} for (x,) in t["tag"]]),
            ],
            "edges": [
                ("KNOWS", [(f"p{a}", f"p{b}") for a, b, _ in t["knows"]], [{"since": x} for _, _, x in t["knows"]]),
                ("HAS_CREATOR", [(f"m{m}", f"p{c}") for m, c in t["message"]], None),
                ("HAS_TAG", [(f"m{m}", f"t{x}") for m, x in t["has_tag"]], None),
            ],
        }

    def verify_load(self):
        """The loaded state against the files: the counts per table (raises when a record was lost)."""
        t = self.tables
        got = self.counts()
        want = {
            "person": len(t["person"]),
            "knows": len(t["knows"]),
            "message": len(t["message"]),
            "tag": len(t["tag"]),
            "has_tag": len(t["has_tag"]),
        }
        if got != want:
            raise SystemExit(f"the load lost records: stored {got}, files {want}")
        return got

    # -- one statement: (language, text, params) -> list of row dicts; subclasses
    def run(self, language, text, params=None):
        raise NotImplementedError

    def rows(self, qid, binding):
        out = self.run("opencypher", CYPHER[qid], cypher_params(qid, binding))
        cols = sorted(k for k in (out[0] if out else {}) if k.startswith("c") and k[1:].isdigit())
        return [tuple(r[c] for c in cols) for r in out]

    def cypher(self, qid, binding):
        if qid == "G03" and binding[0] == binding[1]:
            return [(0,)]
        rows = self.rows(qid, binding)
        if qid == "G03":
            return [(int(rows[0][0]) if rows and rows[0][0] is not None else -1,)]
        return [tuple(int(v) for v in r) for r in rows]

    # -- the write cells (#896): the openCypher of `graph_writes.CYPHER`, one statement in one transaction (https://docs.arcadedb.com/arcadedb/reference/cypher/chapter); no Graph Analytical View in these cells
    def cy_read(self, text, params):
        rows = self.run("opencypher", text, params)
        return [tuple(r[c] for c in sorted(r) if c.startswith("c") and c[1:].isdigit()) for r in rows]

    def counts(self):
        one = lambda q: int(self.run("sql", q)[0]["n"])  # noqa: E731
        return {
            "person": one("SELECT count(*) AS n FROM Person"),
            "knows": one("SELECT count(*) AS n FROM KNOWS"),
            "message": one("SELECT count(*) AS n FROM Message"),
            "tag": one("SELECT count(*) AS n FROM Tag"),
            "has_tag": one("SELECT count(*) AS n FROM HAS_TAG"),
        }

    def views(self):
        return self.run("sql", GAV_VIEWS)

    wait_s = time_limits.INDEX_WAIT_S  # for one request and for the view; `graph_cli.make_engine` sets the figure of the size, because an untimed check opens a store with no supervisor around it

    def build_view(self):
        """The `on` arm: create the view on the open store, wait until the engine says READY, and keep what the engine reports about it (build time, memory, size). Nothing times
        queries here: the build is priced on the row (`gav_*`), apart from the clock of a query. A view that fails, or does not cover the asked types, raises."""
        t0 = time.perf_counter()
        self.command("sql", self.GAV_DDL)
        while True:
            rows = [r for r in self.views() if r.get("name") == GAV_NAME]
            status = rows[0].get("status") if rows else None
            if status == "READY":
                break
            if status in ("FAILED", "ERROR") or time.perf_counter() - t0 > self.wait_s:
                raise RuntimeError(f"the Graph Analytical View is {status}: {rows[:1]}")
            time.sleep(0.5)
        v = rows[0]
        if (
            set(v.get("vertexTypes") or []) != self.GAV_VERTEX_TYPES
            or set(v.get("edgeTypes") or []) != self.GAV_EDGE_TYPES
        ):
            raise RuntimeError(
                f"the view covers {v.get('vertexTypes')} and {v.get('edgeTypes')}, not every type of the lane"
            )
        self.gav = {
            "gav_status": "READY",
            "gav_build_s": round(time.perf_counter() - t0, 3),
            "gav_build_ms": v.get("buildDurationMs"),
            "gav_memory_bytes": v.get("memoryUsageBytes"),
            "gav_nodes": v.get("nodeCount"),
            "gav_edges": v.get("edgeCount"),
        }

    def analytics_arm(self):
        """The arm of the row, checked against the engine: `on` only with a view in the state READY, `off` only with none. A row never says what the state is not."""
        out = super().analytics_arm()
        state = [r.get("status") for r in self.views() if r.get("name") == GAV_NAME]
        if self.ARM == "on" and state != ["READY"]:
            raise RuntimeError(f"the row is the `on` arm but the Graph Analytical View is {state or 'missing'}")
        if self.ARM == "off" and self.views():
            raise RuntimeError("the row is the `off` arm but the database has a Graph Analytical View")
        return out

    def analytics_stats(self):
        return dict(self.gav or {"gav_status": "none"})

    def after_load(self, plan):
        """Statements that run after the bulk load, inside the clock of the load (the cross-model lane builds its vector index here)."""

    def read_wal_flush(self):
        return wal_flush(self.run("sql", "SELECT settings FROM schema:database")[0].get("settings"))

    def settings(self):
        return {"txWalFlush": self.read_wal_flush(), **self.identity(), **self.heap_read_back()}

    def heap_read_back(self):
        return {}  # the embedded database reports no heap ceiling of its own: the asked `heap_size` is on the row of the lane

    def identity(self):
        return ab.identity(
            self.FORM, self.ARCADEDB_BUILD, getattr(self, "java_opts", lambda: "")(), getattr(self, "IMAGE", None)
        )

    def is_syntax_error(self, exc):
        m = str(exc).lower()
        return any(
            w in m
            for w in (
                "syntax",
                "parse",
                "encountered",
                "mismatched",
                "unexpected",
                "not supported",
                "unsupported",
                "unknown function",
            )
        )


class GraphArcadeEmbedded(ArcadeGraphBase):
    """The engine in the process (`arcadedb-jvm`, the Java engine through JPype). One database directory per process: every run opens its own copy of the loaded store."""

    name = "arcadedb_embedded"
    klass = "in-process"
    EXTRA_DEPS = [
        f"arcadedb-jvm{JAR_PIN}",
        "numpy==2.5.5",
    ]  # numpy: the client turns a vector answer of the engine into arrays
    JAVA = "21"
    ARCADEDB_BUILD = "jvm"  # `arcadedb_embedded_native` is this class on the `arcadedb` wheel (arcadedb_build.variant)
    FORM = "embedded"
    BULK_PATH = "`GraphBatch` (`db.graph_batch`, the engine's bulk graph loader) with the write-ahead log on and the edge count given, the UNIQUE indexes created first"

    def _lib(self):
        import _arcadedb_import

        self.ai = _arcadedb_import
        lib = _arcadedb_import.load()
        ab.check_loaded(self.ARCADEDB_BUILD)
        return lib

    def _kw(self):
        # the JVM starts once per process: its argument is the class of the first database of the process; a later database at the other class is moved by `ALTER DATABASE` and a reopen
        flush = PROCESS_FLUSH.setdefault("txWalFlush", TX_WAL_FLUSH[self.durability])
        return {
            "jvm_kwargs": {
                "heap_size": vendor_memory.jvm_heap(self.mem_gb),
                "jvm_args": f"-Darcadedb.txWalFlush={flush}",
            }
        }

    def _to_class(self, path):
        """Reopen the database at `path` in the class of this engine when it was loaded or started under the other one (design 6.6, ArcadeData/arcadedb#15265)."""
        want = TX_WAL_FLUSH[self.durability]
        if self.read_wal_flush() != want:
            self.db.command("sql", f"ALTER DATABASE `arcadedb.txWalFlush` {want}")
            self.db.close()
            self.db = self.cx = self._lib().open_database(path, **self._kw())

    def run(self, language, text, params=None):
        rs = self.db.query(language, text, params) if params else self.db.query(language, text)
        return [r.to_dict() for r in rs]

    def command(self, language, text):
        self.db.command(language, text)

    def cy_write(self, text, params):
        with self.db.transaction():  # the embedded package asks for an explicit transaction around a write
            self.db.command("opencypher", text, params)

    def probe_open(self, run_dir):
        """A scratch database for the count of sync calls per commit (design 3.0), in the class of the cell."""
        arcadedb = self._lib()
        os.makedirs(run_dir, exist_ok=True)
        path = os.path.join(run_dir, "probe-db")
        shutil.rmtree(path, ignore_errors=True)
        self.db = self.cx = arcadedb.create_database(path, **self._kw())
        self.db.command("sql", "CREATE DOCUMENT TYPE Probe")
        self._to_class(path)

    def probe_commit(self, i):
        self.db.begin()
        self.db.command("sql", "INSERT INTO Probe SET id = ?, v = 'x'", i)
        self.db.commit()

    def sqlscript(self, text, params=None):
        """One `sqlscript` (statements with `BEGIN` and `COMMIT`) as one request. A script that fails leaves the embedded transaction open, so it is rolled back here (the documented
        `Database.rollback`); the served engine ends the transaction itself when the request fails."""
        try:
            rs = self.db.command("sqlscript", text, params) if params else self.db.command("sqlscript", text)
            return [r.to_dict() for r in rs] if rs is not None else []
        except Exception:
            if self.db.is_transaction_active():
                self.db.rollback()
            raise

    def load(self, data_dir, store):
        arcadedb = self._lib()
        os.makedirs(store, exist_ok=True)
        path = os.path.join(store, "db")
        shutil.rmtree(path, ignore_errors=True)
        plan = self.plan(data_dir)
        self.db = arcadedb.create_database(path, **self._kw())
        t0 = time.time()
        memory_peak.stage("data")
        for st in plan["schema"]:
            self.db.command("sql", st)
        rid = {}
        n_edges = sum(len(pairs) for _, pairs, _ in plan["edges"])
        with self.db.graph_batch(use_wal=True, expected_edge_count=n_edges) as gb:
            for label, tag, rows in plan["vertices"]:
                for chunk in self.batches(rows, BATCH):
                    made = gb.create_vertices(label, chunk)
                    with self.harness():
                        for r, v in zip(chunk, made):
                            rid[f"{tag}{r['id']}"] = v
            for etype, ends, props in plan["edges"]:
                for chunk in self.batches(zip(ends, props or itertools.repeat(None)), BATCH):
                    with self.harness():
                        src = [rid[a] for (a, _), _ in chunk]
                        dst = [rid[b] for (_, b), _ in chunk]
                        part = [p for _, p in chunk] if props else None
                    gb.new_edges(src, etype, dst, part)
        self.after_load(plan)
        build_s = time.time() - t0  # the clock ends when the queries are allowed; the count check is not part of it
        memory_peak.stage("check")
        counts = self.verify_load()
        flush = self.read_wal_flush()
        self.db.close()
        self.db = None
        return {
            "build_s": build_s,
            "rows": counts,
            "store_apparent_bytes": sum(os.path.getsize(os.path.join(a, f)) for a, _, fs in os.walk(path) for f in fs),
            "bulk_path": self.BULK_PATH,
            "indexes": self.INDEXES,
            "load_durability": {"requested": self.durability, "txWalFlush": flush},
        }

    def open(self, store, run_dir, writable):
        arcadedb = self._lib()
        os.makedirs(run_dir, exist_ok=True)
        dst = os.path.join(run_dir, "db")
        shutil.rmtree(dst, ignore_errors=True)
        tl.pagecache.copytree(os.path.join(store, "db"), dst)
        self.db = self.cx = arcadedb.open_database(dst, **self._kw())
        self._to_class(
            dst
        )  # a database keeps the value it was loaded under; `ALTER DATABASE` reads back at once but takes effect after a close and reopen
        if self.ARM == "on":
            self.build_view()  # the view lives in memory of this process: it is built on every opened copy, before any query is timed

    def close(self):
        if getattr(self, "db", None) is not None:
            self.db.close()
            self.db = self.cx = None

    def version(self):
        return f"arcadedb-jvm {self.ai.dist_version()}"


class GraphArcadeServer(ArcadeGraphBase):
    """The server in the pinned container, HTTP: SQL and openCypher through `/api/v1/query` and `/command`, the load through `/api/v1/batch`."""

    name = "arcadedb_server"
    klass = "served"
    IMAGE = SERVER_IMAGE
    ARCADEDB_BUILD = "jvm"
    FORM = "server"
    BULK_PATH = "`POST /api/v1/batch/<db>` (JSONL, `wal=true`, the edge count given: the server's `GraphBatch` loader), vertices first, edges naming their endpoints by `@id`, the UNIQUE indexes created first"

    def __init__(self, cpus="0-5", mem_gb=6, durability=bc.DEFAULT_CLASS, **kw):
        super().__init__(cpus, mem_gb, durability=durability, **kw)
        self.cname = self.volume = self.url = None
        self.own_volume = False

    def _docker(self, *args, check=True):
        r = subprocess.run(["docker", *args], capture_output=True, text=True)
        if check and r.returncode:
            raise RuntimeError(f"docker {args[0]} failed: {r.stderr.strip()[:300]}")
        return r

    def java_opts(self):
        return f"-Xmx{vendor_memory.jvm_heap(self.mem_gb)} -Darcadedb.server.rootPassword={PASSWORD} -Darcadedb.txWalFlush={TX_WAL_FLUSH[self.durability]} {ab.HTTP_BODY_MAX_OPT}"

    def _start(self, volume):
        import requests

        cname = f"gl-adb-{uuid.uuid4().hex[:10]}"
        self.cname = cname
        with tl.term_deferred():
            self._docker(
                "run",
                *tl.JOB_LABEL,
                "-d",
                "--name",
                cname,
                "--label",
                tl.LABEL,
                "--label",
                tl.RUN_LABEL,
                *hostjob.container_cpu_flags(self.cpus),
                *tl.memory_flags(tl.docker_memory(self.mem_gb)),
                *ab.env_args(self.ARCADEDB_BUILD, self.java_opts()),
                "-v",
                f"{volume}:/home/arcadedb/databases",
                "-p",
                "127.0.0.1::2480",
                self.IMAGE,
                *ab.command_args(self.ARCADEDB_BUILD, self.java_opts()),
            )
        self.url = f"http://127.0.0.1:{int(self._docker('port', cname, '2480/tcp').stdout.split(':')[-1].strip())}"
        deadline = time.time() + 600
        while True:
            try:
                if requests.get(self.url + "/api/v1/ready", timeout=3).status_code < 300:
                    return
            except Exception:
                pass
            if time.time() > deadline:
                raise RuntimeError(
                    "the ArcadeDB server did not start: "
                    + self._docker("logs", "--tail", "5", cname, check=False).stderr[-300:]
                )
            time.sleep(0.5)

    def heap_read_back(self):
        import requests

        got = requests.get(self.url + "/api/v1/server?mode=default", auth=(USER, PASSWORD), timeout=60).json()
        return {"heap_max_bytes_read_back": ab.heap_max_read_back(got)}

    def _stop(self):
        if getattr(self, "_http", None) is not None:
            self._http.close()
            self._http = None
        if self.cname:
            self._docker("stop", "-t", "60", self.cname, check=False)
            tl.remove_container(self.cname, check=False)
            self.cname = None

    def _session(self):
        """One HTTP session for the engine's life: the connection is kept between requests, as every other served client of the lanes does (a new TCP connection per request
        cost 1.6 ms of a 4 ms read; humemai/mmdbbench#880 for the table and document lanes)."""
        import lean_http

        if getattr(self, "_http", None) is None:
            self._http = lean_http.LeanSession()
            self._http.auth = (USER, PASSWORD)
        return self._http

    def _post(self, path, body, **kw):
        r = self._session().post(self.url + path, json=body, timeout=self.wait_s, **kw)
        if r.status_code >= 300:
            raise RuntimeError(f"HTTP {r.status_code} {path}: {r.text[:300]}")
        out = r.json()
        if out.get("truncated"):
            raise RuntimeError(f"the server cut the answer at {out.get('limit')} rows (`truncated`)")
        return out

    def run(self, language, text, params=None):
        body = {"language": language, "command": text}
        if params:
            body["params"] = params
        if language != "sqlscript":
            body["limit"] = 100_000_000  # the query endpoint caps the rows of an answer by default
        return self._post(f"/api/v1/{'query' if language != 'sqlscript' else 'command'}/{DB}", body)["result"]

    def command(self, language, text):
        self._post(f"/api/v1/command/{DB}", {"language": language, "command": text})

    def cy_write(self, text, params):
        self._post(
            f"/api/v1/command/{DB}", {"language": "opencypher", "command": text, "params": params}
        )  # one request is one transaction (the server's auto-commit)

    def sqlscript(self, text, params=None):
        return self.run("sqlscript", text, params)

    def batch_body(self, plan, store):
        """The JSONL of the plan for `/api/v1/batch`, in batches as the request streams it."""
        for part in self.batches(itertools.chain(vertex_lines(plan), edge_lines(plan)), BATCH):
            yield ("\n".join(map(json.dumps, part)) + "\n").encode()

    def load(self, data_dir, store):
        os.makedirs(store, exist_ok=True)
        golden = f"gl_adb_{uuid.uuid4().hex[:8]}"
        self._docker("volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, golden)
        plan = self.plan(data_dir)
        body = self.batch_body(plan, store)
        t_start = time.time()
        self._start(golden)
        container_start_s = time.time() - t_start  # the container start is apart from the clock of the load (#883)
        t0 = time.time()
        memory_peak.stage("data")
        try:
            self._post("/api/v1/server", {"command": f"create database {DB}"})
            for st in plan["schema"]:
                self._post(f"/api/v1/command/{DB}", {"language": "sql", "command": st})
            n_edges = sum(len(pairs) for _, pairs, _ in plan["edges"])

            r = self._session().post(
                f"{self.url}/api/v1/batch/{DB}?wal=true&expectedEdgeCount={n_edges}",
                data=body,
                headers={"Content-Type": "application/x-ndjson"},
                timeout=self.wait_s,
            )
            if r.status_code >= 300:
                raise RuntimeError(f"HTTP {r.status_code} /batch: {r.text[:300]}")
            self.after_load(plan)
            build_s = time.time() - t0
            memory_peak.stage("check")
            counts = self.verify_load()
            flush = self.read_wal_flush()
            version = self.version()
        finally:
            self._stop()
        open(os.path.join(store, "volume.txt"), "w").write(golden)
        return {
            "build_s": build_s,
            "container_start_s": container_start_s,
            "rows": counts,
            "bulk_path": self.BULK_PATH,
            "indexes": self.INDEXES,
            "volume": golden,
            "server_version": version,
            "load_durability": {"requested": self.durability, "txWalFlush": flush},
        }

    def open(self, store, run_dir, writable):
        golden = open(os.path.join(store, "volume.txt")).read().strip()
        self.volume = f"gl_adb_run_{uuid.uuid4().hex[:10]}"
        self.own_volume = True
        self._docker("volume", "create", "--label", tl.LABEL, "--label", tl.RUN_LABEL, self.volume)
        self._docker(
            "run",
            *tl.JOB_LABEL,
            "--rm",
            *tl.memory_flags(tl.docker_memory(self.mem_gb)),
            "--user",
            "0",
            "--entrypoint",
            "cp",
            "-v",
            f"{golden}:/from:ro",
            "-v",
            f"{self.volume}:/to",
            ab.image("jvm"),  # the same files, copied in the JVM image (the native image has no `cp`)
            "-a",
            "/from/.",
            "/to/",
        )
        tl.pagecache.DROPS.evict_volume(
            "run volume", self.volume
        )  # T6: the copy leaves the cache before the server starts on it
        self._start(self.volume)
        want = TX_WAL_FLUSH[self.durability]
        if self.read_wal_flush() != want:
            self.run("sql", f"ALTER DATABASE `arcadedb.txWalFlush` {want}")
            for c in (f"close database {DB}", f"open database {DB}"):
                self._post("/api/v1/server", {"command": c})
        if self.ARM == "on":
            self.build_view()

    def close(self):
        self._stop()
        if self.volume and self.own_volume:
            self._docker("volume", "rm", "-f", self.volume, check=False)
        self.volume = None

    def version(self):
        import requests

        r = requests.get(self.url + "/api/v1/server?mode=basic", auth=(USER, PASSWORD), timeout=10)
        return (
            "arcadedb server " + str(r.json().get("version", self.IMAGE))[:40]
            if r.status_code < 300
            else "arcadedb server " + self.IMAGE
        )


CLASSES = (
    # the `on` arm (the main result): these two ask for the view; the bare classes above are `off`, as every other lane that reuses them needs
    type(
        "arcadedb_embedded",
        (GraphArcadeEmbedded,),
        {"name": "arcadedb_embedded", "ARM": "on", "EXTRA_DEPS": GraphArcadeEmbedded.EXTRA_DEPS},
    ),
    type("arcadedb_server", (GraphArcadeServer,), {"name": "arcadedb_server", "ARM": "on"}),
    # the native builds: the same classes on the `arcadedb` wheel and the `-native` server image (arcadedb_build.variant)
    ab.variant(
        GraphArcadeEmbedded,
        "arcadedb_embedded_native",
        "native",
        ARM="on",
        EXTRA_DEPS=[ab.wheel_dep("native"), "numpy==2.5.5"],
        ANALYTICS_KEY="arcadedb_embedded",  # the option row of the registration is the JVM build's: one row per engine
    ),
    ab.variant(GraphArcadeServer, "arcadedb_server_native", "native", ARM="on", ANALYTICS_KEY="arcadedb_server"),
    # the `off` arm of the Graph Analytical View (stock: no view), a cell of its own for each build, as the registration says (PREREG section 3 and 11)
    ab.variant(GraphArcadeEmbedded, "arcadedb_embedded_nogav", "jvm", ARM="off", ANALYTICS_KEY="arcadedb_embedded"),
    ab.variant(GraphArcadeServer, "arcadedb_server_nogav", "jvm", ARM="off", ANALYTICS_KEY="arcadedb_server"),
    ab.variant(
        GraphArcadeEmbedded,
        "arcadedb_embedded_native_nogav",
        "native",
        ARM="off",
        EXTRA_DEPS=[ab.wheel_dep("native"), "numpy==2.5.5"],
        ANALYTICS_KEY="arcadedb_embedded",
    ),
    ab.variant(GraphArcadeServer, "arcadedb_server_native_nogav", "native", ARM="off", ANALYTICS_KEY="arcadedb_server"),
)
