"""The linked cross-model checks of `multi_client_cross_model` on the lane's other nine deployments, inside `shared_pilot`'s one container.

The fixture, streams, expected states and reference answers are the HumemDB pilot's; the loaders, statements, transactions and
search-effort choice are the lane's (`cross_model_lane`). This module only starts each database inside the cell, gives every client
its own connection (embedded databases share one handle), and reads the three tables back whole.
"""

from contextlib import contextmanager
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from types import MethodType
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402
import pilot_limit  # noqa: E402
import multi_client_cross_model as linked  # noqa: E402
from vector_lane import index_settings  # noqa: E402

cells, data, effort = linked.cells, linked.data, linked.effort
ENGINES = driver.small_pass.registry("cross_model")

EMBEDDED = ("arcadedb_embedded", "arcadedb_embedded_native", "surrealdb_embedded")
ARCADE_SERVERS = ("arcadedb_server", "arcadedb_server_native")
COMPOSED = "composed_qdrant_neo4j_sqlite"
SERVERS = (*ARCADE_SERVERS, "arangodb", "surrealdb_server", "postgresql", COMPOSED)
BACKENDS = (*EMBEDDED, *SERVERS)
MODES = ("read", "changes", "CM07", "CM10")
VECTOR_OPS = (*cells.READS, "CM07")
START_S = 180
CONFLICT = re.compile(
    r"ConcurrentModification|conflict|deadlock|could not serialize|\b1200\b|database is (locked|busy)", re.I
)


def modes(mode, clients):
    """The `mode` of each row one client count prints."""
    if mode != "changes":
        return (mode,)
    return ("disjoint", "rotate") if clients > 1 else ("disjoint",)


def is_conflict(exc):
    return bool(CONFLICT.search(f"{type(exc).__name__}: {exc}"))


def pack(vector):
    return struct.pack(f"{len(vector)}f", *[float(x) for x in vector])


def rows_of(records, edges, vectors):
    for i, *rest in records:
        yield ("records", i), list(rest)
    for i, j in edges:
        yield ("edges", i, j), True
    for i, vector in vectors:
        yield ("vectors", i), pack(vector)


RECORD = ("id", "title", "year", "court", "cites", "views", "valid")


def arcade_rows(c):
    docs = c.run("sql", f"SELECT {', '.join(RECORD)}, embedding FROM Paper")
    edges = c.run("sql", "SELECT out.id AS a, in.id AS b FROM CITES")
    return rows_of(
        ([d[k] for k in RECORD] for d in docs),
        ((e["a"], e["b"]) for e in edges),
        ((d["id"], d["embedding"]) for d in docs if d.get("embedding") is not None),
    )


def arango_rows(c):
    docs = c.aql(f"FOR d IN records RETURN [{', '.join('d.' + k for k in RECORD)}, d.embedding]")
    edges = c.aql(
        "FOR e IN edges RETURN [TO_NUMBER(PARSE_IDENTIFIER(e._from).key), TO_NUMBER(PARSE_IDENTIFIER(e._to).key)]"
    )
    return rows_of((d[:7] for d in docs), edges, ((d[0], d[7]) for d in docs if d[7] is not None))


def surreal_rows(c):
    docs = c.cx.query("SELECT cid, title, year, court, cites, views, valid, embedding FROM records").execute()[-1]
    edges = c.cx.query("SELECT VALUE [in.cid, out.cid] FROM cites").execute()[-1]
    return rows_of(
        ([d["cid"], *(d[k] for k in RECORD[1:])] for d in docs),
        edges,
        ((d["cid"], d["embedding"]) for d in docs if d.get("embedding") is not None),
    )


def postgres_rows(c):
    records = c.cx.execute(f"SELECT {', '.join(RECORD)} FROM records").fetchall()
    edges = c.cx.execute("SELECT src, dst FROM edges").fetchall()
    vectors = c.cx.execute("SELECT id, v::text FROM vectors").fetchall()
    return rows_of(records, edges, ((i, v.strip("[]").split(",")) for i, v in vectors))


def composed_rows(c):
    records = c.rec.cx.execute(f"SELECT {', '.join(RECORD)} FROM records").fetchall()
    points, offset = [], None
    while True:
        batch, offset = c.vec.qc.scroll(c.vec.COLLECTION, limit=1000, offset=offset, with_vectors=True)
        points += batch
        if offset is None:
            break
    yield from rows_of(records, c.graph.pairs(), ((p.id, p.vector) for p in points))
    # CM02 filters on the year that each point carries, which must be its record's.
    years = {r[0]: r[2] for r in records}
    for p in points:
        year = (p.payload or {}).get("year")
        if p.id in years and year != years[p.id]:
            yield ("wrong_year", p.id), year
    # Edges alone do not show a paper's node: one left behind by a delete, or never created.
    nodes = {r[0] for r in c.graph.run(f"MATCH (s:{c.graph.LABEL}) RETURN s.id")}
    ids = {r[0] for r in records}
    for i in nodes - ids:
        yield ("node_without_record", i), True
    for i in ids - nodes:
        yield ("record_without_node", i), True


class Store:
    """One started database. `connect()` yields (the lane's adapter on its own connection, the connection's identity)."""

    def __init__(self, connect, rows, settings):
        self.connect, self.rows, self.settings = connect, rows, settings


def adapter(backend, cell, dim):
    owner = ENGINES[backend](
        durability="bounded",
        cpus=",".join(map(str, sorted(os.sched_getaffinity(0)))),
        mem_gb=cell.memory_mib / 1024,
    )
    owner.dim = dim
    if backend == "arangodb":
        owner.cm07_one_request = MethodType(arango_cm07_one_request, owner)
    return owner


def arango_cm07_one_request(client, binding):
    """CM07 as one AQL query, which is one transaction and one request: the lane's search, hop and update.

    The lane sends the same three steps as three statements in a stream transaction. With several clients those extra round
    trips lengthen the time a transaction holds its keys, which is the harness's doing and not the database's."""
    query = (
        f"LET seeds = ({client.top()} RETURN d.id) "
        "LET hop = (FOR s IN seeds FOR v IN 1..1 OUTBOUND CONCAT('records/', s) edges RETURN v.id) "
        "LET changed = (FOR i IN UNION_DISTINCT(seeds, hop) "
        "UPDATE DOCUMENT('records', TO_STRING(i)) WITH {views: DOCUMENT('records', TO_STRING(i)).views + 1} IN records RETURN 1) "
        "RETURN seeds"
    )
    return {"seeds": client.aql(query, q=[float(x) for x in binding["q"]])[0]}


@contextmanager
def arcade_embedded(backend, root, cell, fixture, create):
    import arcade_pilot

    owner = adapter(backend, cell, fixture.dim)
    path = root / "store"

    @contextmanager
    def connect():
        client = adapter(backend, cell, fixture.dim)
        client.db = client.cx = owner.db
        client.ai = getattr(owner, "ai", None)
        yield client, id(owner.db)

    try:
        if create:
            cell.check(None)
            owner.load(str(fixture.source), str(path))
            arcade_pilot.restore_hup(owner)
        owner.db = owner.cx = owner._lib().open_database(str(path / "db"), **owner._kw())
        yield Store(connect, arcade_rows, {"version": owner.version(), **owner.settings()})
    finally:
        owner.close()


@contextmanager
def arcade_server(backend, root, cell, fixture, create):
    import arcade_pilot
    import arcadedb_build
    import graph_engine_arcadedb

    owner = adapter(backend, cell, fixture.dim)
    if owner.IMAGE != arcadedb_build.image(owner.ARCADEDB_BUILD):
        raise ValueError("unexpected ArcadeDB image")
    url = "http://127.0.0.1:2480"
    owner.url = url
    # The lane's load starts and stops its own container. The server here is a process of this one.
    owner._docker = lambda *args, **kwargs: None
    owner._start = owner._stop = lambda *args: None
    database = root / "databases" / graph_engine_arcadedb.DB
    command, env = arcade_pilot.server_command(owner, root)

    @contextmanager
    def connect():
        client = adapter(backend, cell, fixture.dim)
        client.url, client.wait_s = url, driver.CLIENT_WAIT
        session = client._session()
        try:
            yield client, id(session)
        finally:
            session.close()

    with arcade_pilot.arcade_process(cell, root, command, env) as server:
        deadline = time.monotonic() + START_S
        # Retry only the readiness probe.
        while True:
            try:
                if owner._session().get(url + "/api/v1/ready", timeout=1).status_code < 300:
                    break
            except OSError:
                pass
            if server.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError(f"ArcadeDB did not become ready, exit status {server.poll()}")
            time.sleep(0.2)
        cell.check(server.pid)
        if create:
            (root / "store").mkdir()
            owner.load(str(fixture.source), str(root / "store"))
        argv = Path(f"/proc/{server.pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
        settings = arcade_pilot.verify_arcade_server(owner, database, argv)
        try:
            yield Store(connect, arcade_rows, settings)
        finally:
            owner._session().close()


@contextmanager
def arango(backend, root, cell, fixture, create):
    owner = adapter(backend, cell, fixture.dim)
    errors = []
    server_args = ("--vector-index", "true")
    with driver.arango_database(root, create, errors, cell, owner.DBNAME, flags=server_args) as open_db:

        def bind(client, cx, db):
            client.client, client.db, client.cx = cx, db, db
            client.col, client.edges = db.collection("records"), db.collection("edges")

        @contextmanager
        def connect():
            client = adapter(backend, cell, fixture.dim)
            with open_db() as (cx, db):
                bind(client, cx, db)
                yield client, id(cx)

        with open_db() as (cx, db):
            if create:
                import arango_common

                sync = owner.CLASS_SETTINGS["bounded"]["waitForSync"]
                col = db.create_collection("records", sync=sync)
                ecol = db.create_collection("edges", edge=True, sync=sync)
                docs = 0
                for batch in linked_joined(fixture.source, lambda r: {"_key": str(r[0])}):
                    arango_common.imported(col.import_bulk(batch, halt_on_error=True, details=False), len(batch))
                    docs += len(batch)
                for batch in data.iter_edge_batches(fixture.source):
                    edges = [{"_from": f"records/{a}", "_to": f"records/{b}"} for a, b in batch]
                    arango_common.imported(ecol.import_bulk(edges, halt_on_error=True, details=False), len(edges))
                col.add_persistent_index(fields=["year"], name="ix_year")
                arango_common.vector_index(col, "embedding", fixture.dim, docs)
            version = db.version()
        yield Store(connect, arango_rows, {"version": version})
    if errors:
        raise RuntimeError("; ".join(errors))


def linked_joined(source, extra):
    from cross_model_engines import joined_docs

    return joined_docs(source, 1000, extra=extra)


@contextmanager
def surreal_load(owner, fixture):
    import surreal_common

    owner.load_conflict_retries = 0
    owner._retry_conflict(
        f"DEFINE INDEX ix_emb ON records FIELDS embedding HNSW DIMENSION {fixture.dim} DIST COSINE {index_settings.SURREAL_HNSW}"
    )
    owner._retry_conflict("DEFINE TABLE cites TYPE RELATION IN records OUT records")
    owner._stream_load(fixture.source)
    owner._define_index("ix_year", "year")
    yield surreal_common.await_hnsw_settled(owner.cx, "records", "embedding", fixture.dim, index="ix_emb")


@contextmanager
def surreal_server(backend, root, cell, fixture, create):
    database = "crossmodel"
    errors = []
    with driver.surreal_sockets(root, errors, cell, database) as socket:

        @contextmanager
        def connect():
            with socket() as handle:
                client = adapter(backend, cell, fixture.dim)
                client.cx = client.db = handle
                yield client, id(handle)

        with connect() as (owner, _):
            if create:
                with surreal_load(owner, fixture):
                    pass
            version = str(owner.cx.version())  # the server's own name; `engine_stamp` names the embedded core
        yield Store(connect, surreal_rows, {"version": version, "sync": "1s"})
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def surreal_embedded(backend, root, cell, fixture, create):
    owner = adapter(backend, cell, fixture.dim)
    owner.cx = None
    path = str(root / "store")

    @contextmanager
    def connect():
        client = adapter(backend, cell, fixture.dim)
        client.cx = client.db = owner.cx
        client._opened_url = owner._opened_url
        yield client, id(owner.cx)

    try:
        owner._open_store(path)
        if create:
            cell.check(None)
            with surreal_load(owner, fixture):
                pass
        yield Store(connect, surreal_rows, {"version": owner.version(), **owner.settings()})
    finally:
        if owner.cx is not None:
            # The lane's close() hides a failed close.
            owner.cx.close()


@contextmanager
def postgres(backend, root, cell, fixture, create):
    import psycopg

    owner = adapter(backend, cell, fixture.dim)
    command = ["postgres", *owner.memory_flags(), *owner._flags(), "-c", "lc_messages=C"]

    def bind(client):
        client.psycopg, client.port = psycopg, 5432
        client.cx = client._connect()
        client.cx.execute(f"SET statement_timeout = {driver.DEADLINE * 1000}")

    @contextmanager
    def connect():
        client = adapter(backend, cell, fixture.dim)
        bind(client)
        try:
            yield client, client.cx.info.backend_pid
        finally:
            client.cx.close()

    errors = []
    (root / "pg").mkdir(exist_ok=True)  # the cell puts the server's socket here
    with tempfile.TemporaryFile() as log, cell.process(root, command, errors, log=log) as server:
        deadline = time.monotonic() + START_S
        # The entry point's first server listens on the socket only, so a TCP reply comes from the final one.
        while True:
            try:
                cx = psycopg.connect(
                    host="127.0.0.1",
                    port=5432,
                    user="postgres",
                    password="bench",
                    dbname="postgres",
                    autocommit=True,
                    connect_timeout=3,
                )
                break
            except psycopg.OperationalError:
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.2)
        with cx:
            if create:
                cx.execute(f"CREATE DATABASE {owner.DBNAME}")
        cell.check(server.pid)
        bind(owner)
        try:
            if create:
                for statement in owner.schema_ddl():
                    owner.exec(statement)
                owner.bulk_insert(str(fixture.source))
                for statement in owner.index_ddl():
                    owner.exec(statement)
                owner.exec("ANALYZE")
            owner.settings()  # loads the extension before its settings can be read
            got, want = owner.settings(), owner.expected_settings()
            if any(got.get(k) != v for k, v in want.items()):
                raise ValueError(f"unexpected PostgreSQL settings: {got}, expected {want}")
            settings = {"version": owner.version(), **got}
        finally:
            owner.cx.close()
        yield Store(connect, postgres_rows, settings)
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def composed(backend, root, cell, fixture, create):
    import cross_model_composed as lane
    import multi_client_graph as graph
    import neo4j
    from qdrant_client import QdrantClient
    import time_limits
    import vendor_memory

    class Records(lane.Records):
        def read_bump(self, i):
            # CM06 reads then writes. A deferred SQLite transaction fails when another client committed in between.
            self.cx.execute("BEGIN IMMEDIATE")
            row = self.cx.execute(f"SELECT {', '.join(RECORD)} FROM records WHERE id = ?", [i]).fetchone()
            self.cx.execute("UPDATE records SET views = views + 1, valid = 1 WHERE id = ?", [i])
            self.cx.execute("COMMIT")
            return list(row)

    class Graph(lane.Neo4jGraph):
        def __init__(self, handle):
            self.driver = handle

    class Vectors(lane.QdrantVectors):
        def __init__(self, qc):
            from qdrant_client import models

            self.host, self.rest, self.qc, self.m = "127.0.0.1", 6333, qc, models

    path = str(root / "records.sqlite")
    heap, cache, _ = vendor_memory.neo4j_memory(cell.memory_mib / 1024, quarter_cache=True)
    env = {"NEO4J_HOME": str(graph.NEO4J_HOME), "NEO4J_CONF": str(root / "conf")}
    if create:
        graph.neo4j_env(root, heap, cache)
        admin = str(graph.NEO4J_HOME / "bin" / "neo4j-admin")
        subprocess.run(
            [admin, "dbms", "set-initial-password", lane.NEO4J_PASSWORD],
            env={**os.environ, **env},
            cwd=root,
            check=True,
            capture_output=True,
            timeout=START_S,
        )
    qdrant_env = {
        "QDRANT__STORAGE__STORAGE_PATH": str(root / "storage"),
        "QDRANT__STORAGE__SNAPSHOTS_PATH": str(root / "snapshots"),
        "QDRANT__SERVICE__HOST": "127.0.0.1",
        "QDRANT__TELEMETRY_DISABLED": "true",
        **time_limits.QDRANT_SERVER_ENV,
    }

    def qdrant_client():
        # One channel with a private subchannel pool gives every client its own TCP connection.
        return QdrantClient(
            host="127.0.0.1",
            port=6333,
            grpc_port=6334,
            prefer_grpc=True,
            timeout=driver.CLIENT_WAIT,
            pool_size=1,
            grpc_options={"grpc.use_local_subchannel_pool": 1},
        )

    def bolt():
        return neo4j.GraphDatabase.driver(
            graph.NEO4J_URL,
            auth=("neo4j", lane.NEO4J_PASSWORD),
            max_connection_pool_size=1,
            connection_timeout=driver.DEADLINE,
            disable_auto_commit_retries=True,
        )

    @contextmanager
    def connect():
        client = adapter(backend, cell, fixture.dim)
        with bolt() as handle:
            client.rec = Records(path, client.sync_pragma())
            client.vec = Vectors(qdrant_client())
            client.graph = Graph(handle)
            try:
                yield client, (id(handle), id(client.rec.cx), id(client.vec.qc))
            finally:
                client.vec.qc.close()
                client.rec.close()

    errors = []
    stop = {"log": None, "stop_codes": (0, 143, -15), "stop_s": graph.STOP_S}
    with (
        tempfile.TemporaryFile() as qlog,
        tempfile.TemporaryFile() as nlog,
        cell.process(root, ["/qdrant/qdrant"], errors, **{**stop, "log": qlog}, extra_env=qdrant_env) as vectors,
        cell.process(
            root,
            [str(graph.NEO4J_HOME / "bin" / "neo4j"), "console"],
            errors,
            **{**stop, "log": nlog},
            extra_env=env,
        ) as server,
    ):
        deadline = time.monotonic() + START_S
        # Retry only the readiness probes.
        while True:
            try:
                qc = qdrant_client()
                try:
                    qc.get_collections()
                finally:
                    qc.close()
                with bolt() as probe:
                    probe.verify_connectivity()
                break
            except Exception:
                if server.poll() is not None or vectors.poll() is not None or time.monotonic() >= deadline:
                    for log in (qlog, nlog):
                        end = os.fstat(log.fileno()).st_size
                        print(
                            os.pread(log.fileno(), 2000, max(0, end - 2000)).decode(errors="replace"), file=sys.stderr
                        )
                    raise
                time.sleep(0.2)
        cell.check(server.pid, connection=vectors.pid)
        with connect() as (owner, _):
            if create:
                source = str(fixture.source)
                owner.rec.load(data.iter_record_batches(source, lane.BATCH))
                owner.vec.load(data.iter_joined(source, lane.BATCH), fixture.dim)
                owner.graph.load(
                    ([r[0] for r in recs] for recs in data.iter_record_batches(source, lane.BATCH)),
                    data.iter_edge_batches(source, lane.BATCH),
                )
            settings = {
                "version": f"{owner.graph.version()}, {owner.vec.version()}",
                "heap": heap,
                "page_cache": cache,
                "sqlite_synchronous": owner.rec.cx.execute("PRAGMA synchronous").fetchone()[0],
            }
        yield Store(connect, composed_rows, settings)
    if errors:
        raise RuntimeError("; ".join(errors))


OPENERS = {
    "arcadedb_embedded": arcade_embedded,
    "arcadedb_embedded_native": arcade_embedded,
    "arcadedb_server": arcade_server,
    "arcadedb_server_native": arcade_server,
    "arangodb": arango,
    "surrealdb_server": surreal_server,
    "surrealdb_embedded": surreal_embedded,
    "postgresql": postgres,
    COMPOSED: composed,
}


class Fixture:
    def __init__(self, root):
        data.generate(root, linked.PROFILE)
        self.source = root
        self.params, self.golden = data.draw_params(root, linked.PROFILE)
        self.dim = self.params["dim"]
        self.initial = dict(linked.source_rows(root, self.dim))


def choose_effort(client, fixture):
    """The lane's own choice of search effort and query form per operation, made before any client starts."""
    client.params, client.golden = fixture.params, fixture.golden
    records = {}
    for op in VECTOR_OPS:
        with pilot_limit.limit(query=f"{op} qualification"):
            records[op] = effort.qualify_effort(client, op, client.FORMS, fixture.params, fixture.golden)
    return records


def method_of(client, records, op):
    """Set this operation's effort on the client and name the read method the lane would run."""
    record = records.get(op)
    effort.apply(client, record)
    if record and record.get("mode") == "exact_fallback":
        return record["method"]
    return cells.forms_of(client, op)[0]


class Session:
    """The HumemDB pilot's sessions expect `db`; here it is the lane adapter."""

    def __init__(self, client, rows):
        self.db = client
        self.rows_of = rows

    def all_rows(self):
        return self.rows_of(self.db)


class ReadSession(Session):
    def __init__(self, client, rows, grader, records, observations):
        super().__init__(client, rows)
        self.grader, self.records, self.observations = grader, records, observations

    def read(self, key):
        client, op, i = key
        method = method_of(self.db, self.records, op)
        value = cells.call(self.db, method, self.grader.params[op][i])
        ok, recall, note = self.grader.read(op, i, value)
        if not ok:
            raise ValueError(f"{op} binding {i}: {note}")
        self.observations[client][op][i] = recall
        return True


class ChangeSession(Session):
    update = linked.ChangeSession.update

    def __init__(self, client, rows, inserted):
        super().__init__(client, rows)
        self.rows = inserted


class Run:
    """One trial: a fresh store, the clients, then the same rows again after a restart (embedded: a reopen)."""

    def __init__(self, backend, root, cell):
        self.backend, self.root, self.cell = backend, root, cell
        fixture_root = root / "fixture"
        fixture_root.mkdir()
        self.fixture = Fixture(fixture_root)
        self.shared = backend in EMBEDDED
        self.shutdown_errors = []

    @contextmanager
    def open(self, create):
        done = False
        try:
            with OPENERS[self.backend](self.backend, self.root, self.cell, self.fixture, create) as store:
                yield store
                done = True
        except Exception as exc:
            if not done:
                raise
            # The work is finished: keep its row, and fail it for the stop.
            self.shutdown_errors.append(f"server stop: {type(exc).__name__}: {exc}")

    def reopen(self, result, expected, extra=None):
        try:
            with self.open(False) as store, store.connect() as (client, _):
                if driver.snapshot(Session(client, store.rows)) != expected:
                    raise ValueError("reopened snapshot mismatch")
                if extra is not None:
                    extra(client)
            return True
        except Exception as exc:
            result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
            return False


def finish(run, result, clients, reopened, settings, trace, **fields):
    result = {**result, "errors": [*result["errors"], *run.shutdown_errors]}
    ok = (
        result["ok"]
        and not result["errors"]
        and reopened
        and result["final_snapshots_verified"] == clients
        and result["successful"] == result["planned"]
    )
    return {
        **result,
        "ok": ok,
        "backend": run.backend,
        "lane": "cross_model",
        "cell": "linked",
        "profile": linked.PROFILE,
        "generator_kind": "standin",
        "client_model": "threads sharing one handle" if run.shared else "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "settings": settings,
        "conflicts": sum(t["outcome"] == "conflict" for t in trace),
        "reopened_verified": reopened,
        **({} if run.shared else {"restart_verified": reopened}),
        "trace": trace,
        **fields,
    }


def failed_setup(run, clients, mode, exc):
    """A row for a database that could not load, start or prepare the trial."""
    return finish(
        run,
        {
            "ok": False,
            "mode": mode,
            "clients": clients,
            "errors": [f"setup: {type(exc).__name__}: {exc}"],
            "planned": 0,
            "attempted": 0,
            "successful": 0,
            "final_snapshots_verified": 0,
        },
        clients,
        False,
        None,
        [],
    )


def read_trial(run, clients):
    fixture = run.fixture
    streams = linked.read_plan(fixture.params, fixture.golden, clients)
    observations = [{op: [None] * len(fixture.params[op]) for op in cells.READS} for _ in range(clients)]
    trace = []
    with run.open(True) as store:
        with store.connect() as (client, _):
            records = choose_effort(client, fixture)
        settings = store.settings

        @contextmanager
        def connect():
            with store.connect() as (client, ident):
                grader = cells.Grader(fixture.source, fixture.params, fixture.golden)
                if len(grader.corpus.rec) != fixture.params["n"]:
                    raise ValueError("unexpected record count in the reference corpus")
                yield ReadSession(client, store.rows, grader, records, observations), ident

        result = driver.run_trial(
            connect,
            "read",
            fixture.initial,
            streams,
            fixture.initial,
            trace=trace,
            shared_handle=run.shared,
            conflict=is_conflict,
        )
    reopened = run.reopen(result, fixture.initial)
    recall = []
    for c, client in enumerate(observations):
        means = {}
        for op, scores in client.items():
            if None in scores:
                means[op] = None
                result["errors"].append(f"client {c}: incomplete answers for {op}")
                continue
            ok, means[op], _, note = effort.judge(scores)
            if not ok:
                result["errors"].append(f"client {c}: {op}: {note}")
        recall.append(means)
    return finish(
        run,
        result,
        clients,
        reopened,
        settings,
        trace,
        binding_counts={op: len(fixture.params[op]) for op in cells.READS},
        recall_floor=data.RECALL_FLOOR,
        mean_recall=recall,
        effort=records,
    )


def change_trial(run, clients, rotating):
    fixture = run.fixture
    rows = linked.linked_rows(fixture.source, fixture.params, clients)
    streams, checkpoints = linked.change_plan(fixture.source, rows, rotating)
    if checkpoints[-1] != fixture.initial:
        raise ValueError("planned changes must restore the input")
    trace = []
    with run.open(True) as store:
        with store.connect() as (client, _):
            records = choose_effort(client, fixture)
        settings = store.settings

        @contextmanager
        def connect():
            with store.connect() as (client, ident):
                yield ChangeSession(client, store.rows, rows), ident

        result = driver.run_trial(
            connect,
            "rotate" if rotating else "disjoint",
            fixture.initial,
            streams,
            fixture.initial,
            trace=trace,
            checkpoints=checkpoints,
            shared_handle=run.shared,
            conflict=is_conflict,
        )

    def deletes(client):
        effort.apply(client, records.get("CM01"))
        linked.verify_deletes(client, rows, data.open_corpus(fixture.source))

    reopened = run.reopen(result, fixture.initial, deletes)
    return finish(run, result, clients, reopened, settings, trace, insert_ids=[r["id"] for r in rows])


def cm07_form(client, records, fixture, oracle):
    """One CM07 call before the clients start. Its increments become part of the trial's initial state.

    The form is the whole operation in one transaction. There is no fallback to the update alone: a refusal, a conflict, or a
    dropped connection here fails the trial's setup."""
    method = "cm07_one_request" if hasattr(client, "cm07_one_request") else cells.forms_of(client, "CM07")[0]
    effort.apply(client, records.get("CM07"))
    with pilot_limit.limit(query="CM07 before the clients"):
        seeds = list(cells.call(client, method, fixture.params["CM07"][0])["seeds"])
    oracle.apply_cm07(seeds)
    return method


def transaction_trial(run, clients, op):
    fixture = run.fixture
    streams, expected = linked.transaction_plan(fixture.params, clients, op, fixture.initial)
    oracle = data.open_corpus(fixture.source)
    observations = [[] for _ in range(clients)]
    gate = threading.Lock()
    trace = []
    form = None
    records = {}
    initial = fixture.initial
    with run.open(True) as store:
        settings = store.settings
        if op == "CM07":
            with store.connect() as (client, _):
                records = choose_effort(client, fixture)
                form = cm07_form(client, records, fixture, oracle)
                initial = linked.linked_snapshot(oracle)
                expected = initial.copy()

        class TransactionSession(Session):
            def __init__(self, client):
                super().__init__(client, store.rows)
                self.grader = cells.Grader(fixture.source, fixture.params, fixture.golden)
                if len(self.grader.corpus.rec) != fixture.params["n"]:
                    raise ValueError("unexpected record count in the reference corpus")

            def update(self, key, trials):
                c, i = key
                if op == "CM10":
                    torn = self.db.trial_atomicity(trials, i, fixture.dim)
                    observations[c].append({"rollbacks": trials, "control": i + trials, "torn": torn})
                    if torn:
                        raise ValueError(f"CM10: {torn} torn writes")
                    return
                effort.apply(self.db, records.get("CM07"))
                seeds = list(cells.call(self.db, form, fixture.params[op][i])["seeds"])
                valid, recall, note = self.grader.seeds_ok(op, i, seeds)
                observations[c].append({"binding": i, "seeds": seeds, "recall": recall})
                if not valid:
                    raise ValueError(f"CM07 binding {i}: {note}")
                with gate:
                    oracle.apply_cm07(seeds)
                    for rid in oracle.touched_cm07(seeds):
                        expected["records", rid] = list(oracle.rec[rid])

        @contextmanager
        def connect():
            with store.connect() as (client, ident):
                yield TransactionSession(client), ident

        result = driver.run_trial(
            connect,
            op,
            initial,
            streams,
            expected,
            trace=trace,
            shared_handle=run.shared,
            conflict=is_conflict,
        )
    means = []
    if op == "CM07":
        for c, obs in enumerate(observations):
            if len(obs) != len(streams[c]):
                means.append(None)
                continue
            ok, mean, _, note = effort.judge([v["recall"] for v in obs])
            means.append(mean)
            if not ok:
                result["errors"].append(f"client {c}: CM07: {note}")
    reopened = run.reopen(result, expected)
    extra = {"observations": observations}
    if op == "CM07":
        extra.update(mean_recall=means, recall_floor=data.RECALL_FLOOR, form=form)
    return finish(run, result, clients, reopened, settings, trace, **extra)


def one(backend, clients, mode, row_mode, cell):
    base = cell.store_dir or "/tmp"
    work = Path(base) / f"mmdb-cross-{uuid.uuid4().hex[:8]}"
    work.mkdir(mode=0o700)
    try:
        run = Run(backend, work, cell)
        try:
            if mode == "read":
                return read_trial(run, clients)
            if mode == "changes":
                return change_trial(run, clients, row_mode == "rotate")
            return transaction_trial(run, clients, mode)
        except (Exception, SystemExit) as exc:  # the lane's loaders exit on a short load or a failed index build
            return failed_setup(run, clients, row_mode, exc)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def cell_pilot(backend, clients, *, cell, mode):
    if backend not in BACKENDS or clients not in driver.COUNTS or mode not in MODES:
        raise ValueError("unsupported cross-model trial")
    for row_mode in modes(mode, clients):
        yield one(backend, clients, mode, row_mode, cell)
