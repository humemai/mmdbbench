"""Untimed LSQB, SNB Interactive and SNB BI reads with concurrent clients, in the shared container of `shared_pilot.py`.

The ArcadeDB deployments and ArangoDB also run the graph lane's own G01-G09 here (suite `base`), with the cells and client streams of
`multi_client_graph`, which runs the other deployments.

The stores are loaded by the graph lane's own adapters and the answers are checked against the lane's reference (LSQB's oracle, or the lane's SQLite
texts). Each query is first sent by one client. A query that fails there is a result of the database: it is recorded, the trial fails, and the
concurrent part runs the other queries. No failed request is sent again.
"""

from contextlib import contextmanager
import hashlib
from importlib.metadata import version
import itertools
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
import traceback
from types import SimpleNamespace

import arcade_pilot
import arcadedb_build
import multi_client as driver
import multi_client_graph as graph
import pilot_limit
import multi_client_snb_reads as snb_reads
import multi_client_surreal_document

driver.small_pass.registry("graph")
import graph_engine_arangodb  # noqa: E402
import graph_engine_arcadedb as arcadedb  # noqa: E402
import graph_engines  # noqa: E402
import graph_lsqb as lsqb  # noqa: E402
import graph_snb as snb  # noqa: E402
import graph_snb_bi as bi  # noqa: E402
import vendor_memory  # noqa: E402

SUITES = {
    "lsqb": {"lane": "graph_lsqb", "module": lsqb, "cell": "LSQB1-LSQB9", "profile": "smoke"},
    "snb": {"lane": "graph_snb", "module": snb, "cell": "IC1-IC14, IS1-IS7", "profile": "micro"},
    "snb-bi": {"lane": "graph_snb_bi", "module": bi, "cell": "BI1-BI20", "profile": "micro"},
    # One trial per cell of `BASE_CELLS`, each on a fresh store.
    "base": {
        "lane": "graph",
        "module": SimpleNamespace(ENGINES=graph.ENGINES),
        "cell": "G01-G09",
        "profile": "micro",
    },
}
BASE_CELLS = (*graph.CELLS, graph.ANALYTICS)
ARCADE_EMBEDDED = (
    "arcadedb_embedded",
    "arcadedb_embedded_native",
    "arcadedb_embedded_nogav",
    "arcadedb_embedded_native_nogav",
)
ARCADE_SERVER = ("arcadedb_server", "arcadedb_server_native", "arcadedb_server_nogav", "arcadedb_server_native_nogav")
EMBEDDED = (*ARCADE_EMBEDDED, "surrealdb_embedded")
BACKENDS = (*EMBEDDED, *ARCADE_SERVER, "arangodb", "surrealdb_server", "neo4j")
# The deployments whose G01-G09 run here. `multi_client_graph` runs the others.
BASE_BACKENDS = (*ARCADE_EMBEDDED, *ARCADE_SERVER, "arangodb")
ARCADE_URL = "http://127.0.0.1:2480"
ARANGO_SDK = "8.4.0"
# BI15 keeps working state under a fixed name: ArangoDB a collection that it fills and leaves, Neo4j a GDS graph. Concurrent clients
# cannot share either, so each gets its own name; the first keeps the lane's. The collections are working space, not the graph.
BI15_NAMES = {
    backend: (attribute, [name, *(f"{name}_{n}" for n in range(1, max(driver.COUNTS)))])
    for backend, attribute, name in (("arangodb", "WEIGHT15", "weight15"), ("neo4j", "GRAPH15", "bi15"))
}
SCRATCH = {("arangodb", "snb-bi"): tuple(BI15_NAMES["arangodb"][1])}


def backends(suite):
    """The views-off arms have no SNB Interactive class: its root builds no view."""
    if suite == "base":
        return BASE_BACKENDS
    return tuple(name for name in BACKENDS if suite != "snb" or not name.endswith("_nogav"))


def cell_name(suite):
    return SUITES[suite]["cell"]


def fixture(root, suite):
    """Generate the lane's stand-in under `root/source`. Return the query ids, their bindings and the reference answers."""
    source = root / "source"
    source.mkdir()
    lane = SUITES[suite]["module"]
    if lane is not lsqb:
        # The stand-in itself runs the SQLite reference.
        snb.add_reference(graph_engines.GraphSQLite)
        if lane is bi:
            bi.add_reference(graph_engines.GraphSQLite)
    lane.generate(source, SUITES[suite]["profile"])
    if lane is lsqb:
        params, golden = lsqb.draw_params(str(source))
        return source, lsqb.IDS, params, golden
    params, golden = lane.draw_params(str(source), str(root))
    return source, snb.sd.READS if lane is snb else bi.IDS, params, golden


def base_plan(root, name, clients):
    """One G cell on the lane's micro data. Return the source directory, the queries by key, and each client's stream of keys."""
    source = root / "source"
    graph.data.generate(source, "micro")
    plans = graph.streams(graph.data.Graph(graph.data.read_tables(source)), name, clients)
    queries, streams = {}, []
    for client, plan in enumerate(plans):
        streams.append([])
        for first, answer in plan:
            # A point cell's stream holds (binding, answer), with another binding per client. The analytics hold (query, answer).
            analytic = name == graph.ANALYTICS
            key = (first, 0) if analytic else (name, client)
            queries[key] = ((), answer) if analytic else (first, answer)
            streams[client].append((key, True))
    return source, queries, streams


def engine(backend, suite, cell):
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))))
    cls = SUITES[suite]["module"].ENGINES[backend]
    return cls(cpus=cpus, mem_gb=cell.memory_mib / 1024, durability="bounded")


def digest(rows):
    def typed(value):
        # A stored date and a string with the same spelling are different records.
        return {"$type": type(value).__name__, "value": str(value)}

    lines = sorted(json.dumps(row, sort_keys=True, separators=(",", ":"), default=typed) for row in rows)
    return len(lines), hashlib.sha256("\n".join(lines).encode()).hexdigest()


def arcade_records(client):
    """Every node and every relationship, derived ones included."""
    yield "nodes", client.run("opencypher", "MATCH (n) RETURN labels(n) AS labels, properties(n) AS props")
    yield (
        "edges",
        client.run("opencypher", "MATCH (a)-[r]->(b) RETURN type(r) AS t, a.id AS a, b.id AS b, properties(r) AS p"),
    )


def neo4j_records(client):
    yield "nodes", client.run("MATCH (n) RETURN labels(n), properties(n)", {})
    yield "edges", client.run("MATCH (a)-[r]->(b) RETURN type(r), a.id, b.id, properties(r)", {})


def arango_records(client):
    for collection in client.db.collections():
        name = collection["name"]
        if not collection["system"] and name not in SCRATCH["arangodb", "snb-bi"]:
            yield name, client.db.aql.execute("FOR d IN @@c RETURN d", bind_vars={"@c": name}, batch_size=10000)


def surreal_records(client):
    for table in sorted(client._last("INFO FOR DB")["tables"]):
        yield table, client._last(f"SELECT * FROM {table}")


class Session:
    def __init__(self, client, queries, records):
        self.client = client
        self.queries = queries
        self.records = records

    def read(self, key):
        query, _ = key
        binding, expected = self.queries[key]
        try:
            actual = getattr(self.client, self.client.FORMS[query][0])(query, binding)
        except Exception as exc:
            # The Neo4j driver wraps a socket timeout. The trial counts it as a timeout.
            cause = exc.__cause__
            while cause is not None and not isinstance(cause, TimeoutError):
                cause = cause.__cause__
            if cause is None:
                raise
            raise TimeoutError(f"{type(exc).__name__}: {exc}") from exc
        if actual != expected:
            raise ValueError(f"wrong answer for {key}: got {str(actual)[:200]}, expected {str(expected)[:200]}")
        return True

    def all_rows(self):
        for name, rows in self.records(self.client):
            yield name, digest(rows)


def own_bi15_names(connect, attribute, names):
    """`connect` whose open sessions each hold a different BI15 name; a single open session holds the first, the lane's own."""
    held = set()
    gate = threading.Lock()

    @contextmanager
    def named():
        with connect() as (session, ident):
            with gate:
                slot = next(n for n in itertools.count() if n not in held)
                held.add(slot)
            try:
                setattr(session.client, attribute, names[slot])
                yield session, ident
            finally:
                with gate:
                    held.remove(slot)

    return named


def retry_writes(client, retries):
    """Embedded ArcadeDB fails a transaction that conflicts with another client's and leaves the rerun to the caller, which the
    server does itself for an HTTP request. Only BI15 writes among these reads: rerun its transaction, bounded, and note each rerun."""
    once = client.writing_rows
    retry_conflict = driver.kv_modules()[1].retry_conflict

    def writing_rows(text, params):
        failed = []

        def attempt():
            if failed:
                retries.append(1)
            try:
                return once(text, params)
            except Exception as exc:
                failed.append(exc)
                raise

        try:
            return retry_conflict(attempt)
        except RuntimeError:
            # When the retries run out the helper raises its own error. Keep the conflict, so that the trial counts one.
            raise failed[-1]

    client.writing_rows = writing_rows


def check_lsqb_counts(client, source, counts):
    """The lane's own count check, which its Neo4j class states for LSQB."""
    lsqb.LsqbNeo4j.check_counts(client, counts, lsqb.stream_data(str(source)))


@contextmanager
def arcade_embedded(root, source, backend, suite, queries, cell, *, create, retries=None):
    owner = engine(backend, suite, cell)
    wheel = "arcadedb-jvm" if owner.ARCADEDB_BUILD == "jvm" else "arcadedb"
    if version(wheel) != arcadedb_build.WHEEL_RELEASE:
        raise ValueError(f"unexpected {wheel} package")

    @contextmanager
    def connect():
        client = engine(backend, suite, cell)
        client.db = client.cx = owner.db
        client.ai = owner.ai
        if suite == "snb-bi":
            retry_writes(client, [] if retries is None else retries)
        yield Session(client, queries, arcade_records), id(owner.db)

    try:
        if create:
            cell.check(None)
            owner.load(str(source), str(root / "store"))
            arcade_pilot.restore_hup(owner)
        owner.db = owner.cx = owner._lib().open_database(str(root / "store" / "db"), **owner._kw())
        # The view is part of the database once built. The reopening only reads the stored state.
        if create and owner.ARM == "on":
            owner.build_view()
        if create:
            owner.analytics_arm()
        # The adapter reports no heap ceiling. Require the JVM's own option to be the lane's size.
        expected = SimpleNamespace(
            ARCADEDB_BUILD=owner.ARCADEDB_BUILD,
            ai=owner.ai,
            settings=lambda: dict(owner.settings(), heap=vendor_memory.jvm_heap(owner.mem_gb)),
        )
        yield connect, dict(arcade_pilot.arcade_settings(expected), view=owner.analytics_stats()["gav_status"])
    finally:
        owner.close()


@contextmanager
def arcade_server(root, source, backend, suite, queries, cell, *, create):
    owner = engine(backend, suite, cell)
    if owner.IMAGE != arcadedb_build.image(owner.ARCADEDB_BUILD) or version("requests") != "2.34.2":
        raise ValueError("unexpected ArcadeDB image or requests version")
    owner.url = ARCADE_URL
    # The lane's load starts and stops its own container. The server here is a process of this one.
    owner._docker = lambda *args, **kwargs: None
    owner._start = lambda volume: None
    owner._stop = lambda: None
    database = root / "databases" / arcadedb.DB
    command, env = arcade_pilot.server_command(owner, root)

    @contextmanager
    def connect():
        client = engine(backend, suite, cell)
        client.url, client.wait_s = ARCADE_URL, driver.CLIENT_WAIT
        session = client._session()
        try:
            yield Session(client, queries, arcade_records), id(session)
        finally:
            session.close()

    with arcade_pilot.arcade_process(cell, root, command, env) as server:
        deadline = time.monotonic() + graph.START_S
        # Retry only the readiness probe.
        while True:
            try:
                if owner._session().get(ARCADE_URL + "/api/v1/ready", timeout=1).status_code < 300:
                    break
            except OSError:
                pass
            if server.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError(f"ArcadeDB did not become ready, exit status {server.poll()}")
            time.sleep(0.2)
        cell.check(server.pid)
        if create:
            (root / "store").mkdir()
            owner.load(str(source), str(root / "store"))
        # The view is part of the database once built. The reopening only reads the stored state.
        if create and owner.ARM == "on":
            owner.build_view()
        if create:
            owner.analytics_arm()
        argv = Path(f"/proc/{server.pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
        settings = arcade_pilot.verify_arcade_server(owner, database, argv)
        if not re.match(rf"arcadedb server {re.escape(arcadedb_build.RELEASE)}(?:\s|$)", settings["version"]):
            raise ValueError(f"unexpected ArcadeDB release: {settings['version']}")
        settings["view"] = owner.analytics_stats()["gav_status"]
        try:
            yield connect, settings
        finally:
            owner._session().close()


@contextmanager
def arango(root, source, backend, suite, queries, cell, *, create):
    if version("python-arango") != ARANGO_SDK:
        raise ValueError(f"unexpected python-arango: {version('python-arango')}")
    owner = engine(backend, suite, cell)
    database = graph_engine_arangodb.DBNAME
    pinned = driver.kv_modules()[1].arango_common
    errors = []
    try:
        with driver.arango_database(root, create, errors, cell, database) as open_db:

            @contextmanager
            def connect():
                with open_db() as (cx, db):
                    client = engine(backend, suite, cell)
                    client.client, client.db, client.cx = cx, db, db
                    yield Session(client, queries, arango_records), id(cx)

            with open_db() as (cx, db):
                release = db.version()
                if release != "3.12.15":
                    raise ValueError(f"unexpected ArangoDB version: {release}")
                if create:
                    owner.client, owner.db = cx, db
                    owner.fill(db, owner.read_input(str(source)))
                    if suite == "snb-bi":
                        # The other clients' BI15 collections, made as the load made the first, before any request.
                        for name in BI15_NAMES["arangodb"][1][1:]:
                            db.create_collection(name, edge=True, sync=False)
                    if suite == "base":
                        snb.check_counts(
                            "arangodb load",
                            owner.stored_counts(db),
                            {name: len(rows) for name, rows in owner.read_input(str(source)).items()},
                        )
                    elif suite == "lsqb":
                        check_lsqb_counts(owner, source, owner.stored_counts(db))
                    elif suite == "snb-bi":
                        snb.check_counts("arangodb load", owner.stored_counts(db), snb.manifest_counts(str(source)))
            yield (
                own_bi15_names(connect, *BI15_NAMES["arangodb"]),
                {
                    "version": release,
                    "server_env": pinned.server_env(driver.hostjob.cell_cores(), cell.memory_mib / 1024),
                },
            )
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


def surreal_load(owner, source, suite):
    with multi_client_surreal_document.setup():
        counts = owner._load_data(str(source))
    if suite == "lsqb":
        check_lsqb_counts(owner, source, counts)


def surreal_packages(backend):
    names = ("surrealdb", *(("surrealdb-embedded",) if backend == "surrealdb_embedded" else ()))
    found = {name: version(name) for name in names}
    if found != {name: graph.PINS[name] for name in names}:
        raise ValueError(f"unexpected {backend} packages: {found}")


@contextmanager
def surreal_embedded(root, source, backend, suite, queries, cell, *, create):
    surreal_packages(backend)
    owner = engine(backend, suite, cell)

    @contextmanager
    def connect():
        client = engine(backend, suite, cell)
        client.cx = owner.cx
        yield Session(client, queries, surreal_records), id(owner.cx)

    try:
        (root / "store").mkdir(exist_ok=True)
        owner._connect(str(root / "store"))
        if owner.cx.version() != graph.VERSIONS[backend]:
            raise ValueError(f"unexpected {backend} version: {owner.cx.version()}")
        if create:
            cell.check(None)
            surreal_load(owner, source, suite)
        yield connect, {"sync": owner.settings()["sync"], "version": graph.VERSIONS[backend]}
    finally:
        # The lane's close() hides a failed close.
        if owner.cx is not None:
            owner.cx.close()


@contextmanager
def surreal_server(root, source, backend, suite, queries, cell, *, create):
    surreal_packages(backend)
    errors = []
    try:
        # This verifies the sync interval in the server log and the shared budget on every start.
        with driver.surreal_sockets(root, errors, cell, "graph") as socket:

            @contextmanager
            def connect():
                with socket() as handle:
                    client = engine(backend, suite, cell)
                    client.cx = handle
                    yield Session(client, queries, surreal_records), id(handle)

            with socket() as handle:
                owner = engine(backend, suite, cell)
                owner.cx = handle
                if handle.version() != graph.VERSIONS[backend]:
                    raise ValueError(f"unexpected {backend} version: {handle.version()}")
                if create:
                    surreal_load(owner, source, suite)
            yield connect, {"sync": "1s", "version": graph.VERSIONS[backend]}
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def neo4j(root, source, backend, suite, queries, cell, *, create):
    if version("neo4j") != graph.PINS["neo4j"]:
        raise ValueError(f"unexpected neo4j package: {version('neo4j')}")
    owner = engine(backend, suite, cell)

    def wrap(client):
        return Session(client, queries, neo4j_records)

    def prepare(client):
        with client.driver.session() as session:
            for label in owner.LABELS:
                session.run(client.index_ddl(label)).consume()
            client.await_indexes(session)
            client.check_counts(client.counts_in(session), client.read_input(str(source)))

    def opened(client):
        if suite == "snb-bi":
            # As the lane's open(): the weighted GDS graphs of BI19 and BI20 live in the server's memory.
            for query in bi.NEO4J_PRECOMPUTED:
                for step in ("drop", "create"):
                    client.run(bi.cypher_file(f"bi-{query[2:]}-{step}-graph")[0], {})

    def load(_owner, directory, env):
        owner.write_import_files(owner.read_input(str(source)), str(directory / "import"))
        graph.neo4j_import(owner, directory, env, owner.import_args())

    with graph.neo4j_store(
        root,
        cell,
        create=create,
        adapter=lambda: engine(backend, suite, cell),
        load=load,
        plugins=suite == "snb-bi",
        # The Bolt driver waits for a reply without limit, so the server has to end a request.
        server_settings={"db.transaction.timeout": f"{driver.DEADLINE}s"},
        prepare=prepare,
        opened=opened,
        wrap=wrap,
    ) as (connect, settings):
        yield own_bi15_names(connect, *BI15_NAMES["neo4j"]), dict(settings, version=graph.VERSIONS["neo4j"])


def open_store(backend):
    if backend in ARCADE_EMBEDDED:
        return arcade_embedded
    if backend in ARCADE_SERVER:
        return arcade_server
    return {
        "arangodb": arango,
        "surrealdb_embedded": surreal_embedded,
        "surrealdb_server": surreal_server,
        "neo4j": neo4j,
    }[backend]


def conflict_of(backend):
    if backend.startswith("arcadedb"):
        engines = driver.kv_modules()[1]
        return lambda exc: engines.is_conflict(str(exc))
    if backend == "arangodb":
        return lambda exc: getattr(exc, "error_code", None) == 1200
    if backend.startswith("surrealdb"):
        return graph.surreal_conflict
    return None


def qualify(connect, queries, failures):
    """Send each binding once from one client. A query stops at its first failure, which is added to `failures`."""
    pending = list(queries)
    while pending:
        with connect() as (session, _):
            while pending:
                key = pending.pop(0)
                if key[0] in failures:
                    continue
                started = time.monotonic()
                try:
                    with pilot_limit.limit(query=key[0], clients=1):
                        session.read(key)
                    if time.monotonic() - started > driver.DEADLINE:
                        raise TimeoutError(f"over the {driver.DEADLINE} s limit")
                except Exception as exc:
                    failures[key[0]] = f"{type(exc).__name__}: {exc}"[:600]
                    # A new connection for the next query: this one may be broken.
                    break


def trial(root, backend, suite, clients, cell, name=None):
    """One trial. `name` is the G cell of the suite `base`, which takes no other."""
    if suite == "base":
        source, queries, planned = base_plan(root, name, clients)
        ids = tuple(dict.fromkeys(q for q, _ in queries))
        params = {q: [queries[key][0] for key in queries if key[0] == q] for q in ids}
        golden = {q: [queries[key][1] for key in queries if key[0] == q] for q in ids}
    else:
        source, ids, params, golden = fixture(root, suite)
        queries, _ = snb_reads.read_plan(params, golden, clients, ids)
    opener = open_store(backend)
    shared = backend in EMBEDDED
    trace = []
    result = None
    settings, failures, streams = {}, {}, []
    retries = []
    counted = {"retries": retries} if backend in ARCADE_EMBEDDED else {}
    try:
        with opener(root, source, backend, suite, queries, cell, create=True, **counted) as (connect, settings):
            with connect() as (first, _):
                initial = driver.snapshot(first)
            qualify(connect, queries, failures)
            kept = [q for q in ids if q not in failures]
            if suite == "base":
                streams = [[request for request in stream if request[0][0] in kept] for stream in planned]
            else:
                _, streams = snb_reads.read_plan(params, golden, clients, kept)
            with cell.cpu_window() as cpu:
                result = driver.run_trial(
                    connect,
                    "read",
                    initial,
                    streams,
                    initial,
                    shared_handle=shared,
                    trace=trace,
                    conflict=conflict_of(backend),
                )
            result["shared_cpu"] = cpu

            def unchanged(observer):
                return driver.matches(observer, initial)

            result["observer_matches_acknowledged"] = driver.observe(connect, unchanged, result["errors"])
        with opener(root, source, backend, suite, queries, cell, create=False) as (reopen, _):
            result["reopened_matches_acknowledged"] = driver.observe(reopen, unchanged, result["errors"])
        if False in (result["observer_matches_acknowledged"], result["reopened_matches_acknowledged"]):
            result["errors"].append("state differs from the loaded state")
    except (Exception, SystemExit) as exc:
        traceback.print_exc()
        if result is None:
            # A database that cannot load or start is a result.
            result = {"mode": "read", "clients": clients, "errors": [], "successful": 0, "planned": 0}
        result["errors"].extend([f"{type(exc).__name__}: {exc}"[:1500], *getattr(exc, "__notes__", ())])
    result.setdefault("observer_matches_acknowledged", None)
    result.setdefault("reopened_matches_acknowledged", None)
    result["errors"].extend(f"one client, {q}: {error}" for q, error in failures.items())
    reopened = result["reopened_matches_acknowledged"] is True
    result["ok"] = (
        not result["errors"]
        and reopened
        and result["planned"] > 0
        and result["successful"] == result["planned"]
        and result["final_snapshots_verified"] == clients
    )
    forms = SUITES[suite]["module"].ENGINES[backend].FORMS
    return dict(
        result,
        backend=backend,
        lane=SUITES[suite]["lane"],
        suite=suite,
        cell=name or cell_name(suite),
        profile=SUITES[suite]["profile"],
        generator_kind="standin",
        settings=settings,
        forms={q: forms[q][0] for q in ids},
        binding_counts={q: len(params[q]) for q in ids},
        reference_rows={q: [len(answer) for answer in golden[q]] for q in ids},
        answers_sha256=snb_reads.digest({q: golden[q] for q in ids}),
        single_client_failures=failures,
        not_compared=list(SCRATCH.get((backend, suite), ())),
        first_requests=[list(stream[0][0]) for stream in streams if stream],
        trace=trace,
        conflicts=sum(t["outcome"] == "conflict" for t in trace),
        # Transactions the harness ran again after a conflict. null: the harness reruns none (a server's own reruns are not seen).
        conflict_retries=len(retries) if counted else None,
        client_model="threads sharing one handle" if shared else "one thread per connection",
        deadline_s=driver.DEADLINE,
        **({} if shared else {"restart_verified": reopened and result["ok"]}),
        reopened_verified=reopened,
    )


def container_pilot(backend, clients, *, cell, suite):
    if suite not in SUITES or backend not in backends(suite) or clients not in driver.COUNTS:
        raise ValueError("unsupported graph query trial")
    for name in BASE_CELLS if suite == "base" else (None,):
        with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
            result = trial(Path(work), backend, suite, clients, cell, name)
        yield result
