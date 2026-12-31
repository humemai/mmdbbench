"""Untimed G01-G09 or LSQB reads with concurrent clients on one graph store.

HumemDB and LadybugDB run here. Neo4j and both SurrealDB deployments run G01-G09 through `shared_pilot.py --graph`,
which puts the driver and the database in one container.
"""

import argparse
from contextlib import contextmanager, nullcontext
from importlib.metadata import version
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402

ENGINES = driver.small_pass.registry("graph")
HumemDB = ENGINES["humemdb"]
import graph_cells  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engine_humemdb as humem  # noqa: E402
import graph_lsqb as lsqb  # noqa: E402
import table_engines  # noqa: E402

CELLS = ("G01", "G02", "G03", "G04", "G05")
ANALYTICS = "G06-G09"
LSQB = "LSQB1-LSQB9"
# The deployments that only run inside the shared container.
CONTAINER = ("neo4j", "surrealdb_embedded", "surrealdb_server")
VERSIONS = {"neo4j": "neo4j 2026.11.0", "surrealdb_embedded": "surrealdb-4.0.0", "surrealdb_server": "surrealdb-4.1.4"}
PACKAGES = {
    "neo4j": ("neo4j",),
    "surrealdb_embedded": ("surrealdb", "surrealdb-embedded"),
    "surrealdb_server": ("surrealdb",),
}
PINS = {"neo4j": "6.4.1", "surrealdb": "3.0.0", "surrealdb-embedded": "3.0.0"}
NEO4J_HOME = Path("/var/lib/neo4j")
NEO4J_URL = "bolt://127.0.0.1:7687"
START_S = 180
# The lane gives a clean Neo4j stop this long (`docker stop -t 120`).
STOP_S = 120


def streams(graph, cell, clients):
    """Vary the starting vertex for point reads and the query order for analytics."""
    if cell in (ANALYTICS, LSQB):
        # These queries have no parameters. Every client runs the same work.
        if cell == LSQB:
            queries = lsqb.IDS
            answers = graph
        else:
            queries = graph_cells.OLAP
            answers = {q: getattr(graph, graph_cells.BY_ID[q]["oracle"])() for q in queries}
        return [[(q, answers[q]) for q in queries[i:] + queries[:i]] for i in range(clients)]
    starts = sorted(graph.adj)
    random.Random(data.PARAM_SEED).shuffle(starts)
    oracle = getattr(graph, graph_cells.BY_ID[cell]["oracle"])
    seen = set()
    plans = []
    for start in starts:
        binding = (start,)
        if cell == "G02":
            binding += (graph.first[min(graph.adj[start])],)
        elif cell == "G03":
            if start == starts[0]:
                continue
            binding += (starts[0],)
        answer = oracle(*binding)
        if tuple(answer) in seen:
            continue
        seen.add(tuple(answer))
        plans.append([(binding, answer)])
        if len(plans) == clients:
            return plans
    raise ValueError(f"{cell}: insufficient distinct answers for {clients} clients")


def snapshot(tables):
    for table, rows in tables.items():
        for row in rows:
            # Python compares True and 1.0 as equal to 1. A stored value of another type is another state.
            if any(type(value) is not (str if table == "person" and i == 1 else int) for i, value in enumerate(row)):
                raise ValueError(f"unexpected value types in {table}: {tuple(row)}")
            yield (table, row[:2] if table in ("knows", "has_tag") else row[0]), row


class Session:
    def __init__(self, eng, cell):
        self.eng = eng
        self.cell = cell

    def all_rows(self):
        tables = {
            "person": self.eng.query("SELECT id, first_name, city FROM Person"),
            "knows": self.eng.query("SELECT src, dst, since FROM KNOWS"),
            "message": self.eng.query("SELECT id FROM Message"),
            "has_creator": self.eng.query("SELECT src, dst FROM HAS_CREATOR"),
            "tag": self.eng.query("SELECT id FROM Tag"),
            "has_tag": self.eng.query("SELECT src, dst FROM HAS_TAG"),
        }
        yield from snapshot(tables)

    def read(self, binding):
        if self.cell == ANALYTICS:
            return self.eng.cypher(binding, ())
        return self.eng.cypher(self.cell, binding)


class LadybugSession(Session):
    def all_rows(self):
        query = self.eng._rows
        yield from snapshot(
            {
                "person": query("MATCH (p:Person) RETURN p.id,p.first_name,p.city"),
                "knows": query("MATCH (p:Person)-[r:KNOWS]->(q:Person) RETURN p.id,q.id,r.since"),
                "message": query("MATCH (m:Message) RETURN m.id"),
                "has_creator": query("MATCH (m:Message)-[:HAS_CREATOR]->(p:Person) RETURN m.id,p.id"),
                "tag": query("MATCH (t:Tag) RETURN t.id"),
                "has_tag": query("MATCH (m:Message)-[:HAS_TAG]->(t:Tag) RETURN m.id,t.id"),
            }
        )


class FormSession:
    """The first form that the lane declares for each query, sent once: a wrong answer gets no rewrite."""

    def __init__(self, eng, cell):
        self.eng = eng
        self.cell = cell

    def read(self, binding):
        query, values = (binding, ()) if self.cell == ANALYTICS else (self.cell, binding)
        return graph_cells.call(self.eng, self.eng.FORMS[query][0], query, values)


# Each label's properties, and each relationship type's table, endpoint labels and properties.
NEO4J_NODES = {
    "Person": ("person", ("id", "first_name", "city")),
    "Message": ("message", ("id",)),
    "Tag": ("tag", ("id",)),
}
NEO4J_EDGES = {
    "KNOWS": ("knows", "Person", "Person", ("since",)),
    "HAS_CREATOR": ("has_creator", "Message", "Person", ()),
    "HAS_TAG": ("has_tag", "Message", "Tag", ()),
}


class Neo4jSession(FormSession):
    def read(self, binding):
        try:
            return super().read(binding)
        except Exception as exc:
            # The driver wraps a socket timeout. The trial counts it as a timeout.
            cause = exc.__cause__
            while cause is not None and not isinstance(cause, TimeoutError):
                cause = cause.__cause__
            if cause is None:
                raise
            raise TimeoutError(f"{type(exc).__name__}: {exc}") from exc

    def all_rows(self):
        # Neo4j constrains no labels or endpoints. Read every node and relationship, and reject what the load cannot make.
        tables = {name: [] for name in ("person", "knows", "message", "has_creator", "tag", "has_tag")}
        for labels, values in self.eng.run("MATCH (n) RETURN labels(n), properties(n)", {}):
            table, keys = NEO4J_NODES.get(":".join(labels), (None, ()))
            if table is None or set(values) != set(keys):
                raise ValueError(f"unexpected node {labels} {values}")
            tables[table].append(tuple(values[key] for key in keys))
        query = "MATCH (a)-[r]->(b) RETURN type(r), labels(a), labels(b), a.id, b.id, properties(r)"
        for kind, source, target, a, b, values in self.eng.run(query, {}):
            table, src, dst, keys = NEO4J_EDGES.get(kind, (None, None, None, ()))
            if (source, target) != ([src], [dst]) or set(values) != set(keys):
                raise ValueError(f"unexpected relationship {source}-{kind}->{target} {values}")
            tables[table].append((a, b, *(values[key] for key in keys)))
        yield from snapshot(tables)


class SurrealSession(FormSession):
    def all_rows(self):
        def rows(text):
            return self.eng._last(text)

        def key(value, table):
            # A record of another table, or with a string id, is another record.
            if value.table_name != table or type(value.id) is not int:
                raise ValueError(f"expected an integer {table} record, found {value}")
            return value.id

        def records(table, *columns):
            # The tables are schemaless. A record with another set of fields is another state.
            for row in rows(f"SELECT * FROM {table}"):
                if set(row) != {"id", *columns}:
                    raise ValueError(f"unexpected fields in {table}: {sorted(row)}")
                yield row

        def vertex(table, column, *others):
            for row in records(table, column, *others):
                if key(row["id"], table) != row[column]:
                    raise ValueError(f"{table} record {row['id']} holds {column} {row[column]}")
                yield row

        def edges(table, src, dst, source, target, *others):
            # Traversals follow `in` and `out`. The integer columns must name the same records.
            for row in records(table, "in", "out", src, dst, *others):
                if (key(row["in"], source), key(row["out"], target)) != (row[src], row[dst]):
                    raise ValueError(f"{table} edge {row['id']} disagrees with its endpoints")
                yield row

        messages = list(vertex("message", "mid", "creator"))
        yield from snapshot(
            {
                "person": [
                    (r["pid"], r["first_name"], r["city"]) for r in vertex("person", "pid", "first_name", "city")
                ],
                "knows": [
                    (r["src"], r["dst"], r["since"]) for r in edges("knows", "src", "dst", "person", "person", "since")
                ],
                "message": [(r["mid"],) for r in messages],
                "has_creator": [(r["mid"], r["creator"]) for r in messages],
                "tag": [(r["tid"],) for r in vertex("tag", "tid")],
                "has_tag": [(r["message"], r["tag"]) for r in edges("has_tag", "message", "tag", "message", "tag")],
            }
        )


def fixture(root):
    data.generate(root, "micro")
    tables = data.read_tables(root)
    expected = {
        **tables,
        "message": [(mid,) for mid, _ in tables["message"]],
        "has_creator": tables["message"],
    }
    return dict(snapshot(expected)), data.Graph(tables)


def lsqb_fixture(root, backend):
    """Derive physical snapshots from the source rows, including duplicate edges."""
    lsqb.generate(root, "smoke")
    nodes, edges = lsqb.read_data(root)
    if backend == "ladybugdb":
        nodes["Message"] = [i for label in lsqb.MESSAGES for i in nodes[label]]
        nodes = {name: nodes[name] for name in lsqb.LB_NODES}
        rels = {name: [pair for f in files for pair in edges[f]] for name, (_, _, files) in lsqb.LB_RELS.items()}
    else:
        rels = {lsqb.humem_rel(t, a, b): edges[f] for f, t, a, b in lsqb.EDGES}
    expected = {name: sorted((i,) for i in ids) for name, ids in nodes.items()}
    expected.update({name: sorted(pairs) for name, pairs in rels.items()})
    _, golden = lsqb.draw_params(root)
    return expected, {q: golden[q][0] for q in lsqb.IDS}


class LsqbSession:
    def __init__(self, eng, backend):
        self.eng = eng
        self.backend = backend

    def all_rows(self):
        if self.backend == "ladybugdb":
            for name in lsqb.LB_NODES:
                yield name, sorted(self.eng._rows(f"MATCH (n:{name}) RETURN n.id"))
            for name, (src, dst, _) in lsqb.LB_RELS.items():
                query = f"MATCH (a:{src})-[:{name}]->(b:{dst}) RETURN a.id,b.id"
                yield name, sorted(self.eng._rows(query))
        else:
            for name in lsqb.NODES:
                yield name, sorted(self.eng.query(f"SELECT id FROM {name}"))
            for _, t, a, b in lsqb.EDGES:
                name = lsqb.humem_rel(t, a, b)
                yield name, sorted(self.eng.query(f"SELECT src, dst FROM {name}"))

    def read(self, query):
        if self.backend == "ladybugdb":
            return self.eng.cypher(query, ())
        return self.eng.cypher_per_pair(query, ())


@contextmanager
def ladybug_store(root, cell):
    import ladybug

    initial, graph = lsqb_fixture(root, "ladybugdb") if cell == LSQB else fixture(root)
    engine = (lsqb.ENGINES if cell == LSQB else ENGINES)["ladybugdb"]
    # The adapter sizes its worker pool from the cell quota within this placement.
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))))
    loader = engine(cpus=cpus, mem_gb=1)
    try:
        loader.load(root, root)
    finally:
        loader.close()
    loader._db(str(root / loader.FILE), read_only=True)
    db = loader.db
    try:
        loader.cx.close()
        loader.cx = None

        @contextmanager
        def connect():
            eng = engine(cpus=cpus, mem_gb=1)
            eng.cx = ladybug.Connection(db)
            try:
                session = LsqbSession(eng, "ladybugdb") if cell == LSQB else LadybugSession(eng, cell)
                yield session, eng.cx
            finally:
                eng.cx.close()

        yield connect, initial, graph
    finally:
        db.close()
        loader.close()


def store(root, cell):
    initial, graph = lsqb_fixture(root, "humemdb") if cell == LSQB else fixture(root)
    engine = lsqb.ENGINES["humemdb"] if cell == LSQB else HumemDB
    loader = engine(durability="bounded")
    try:
        loader.load(root, root)
    finally:
        loader.close()

    @contextmanager
    def connect():
        eng = engine(durability="bounded")
        eng.path = str(root / eng.FILE)
        try:
            eng.client_connect(False)
            if eng.version() != f"humemdb {humem.PINNED}":
                raise RuntimeError(f"unexpected version {eng.version()}")
            settings = eng.settings()
            if settings["journal_mode"] != "WAL" or settings["synchronous"] != "NORMAL":
                raise RuntimeError(f"unexpected HumemDB settings {settings}")
            session = LsqbSession(eng, "humemdb") if cell == LSQB else Session(eng, cell)
            yield session, eng.cx
        finally:
            eng.close()

    return connect, initial, graph


def pilot(clients, backend="humemdb", *, suite="base"):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in ("humemdb", "ladybugdb"):
        raise ValueError(f"unknown graph pilot backend {backend}")
    release = version("ladybug") if backend == "ladybugdb" else humem.PINNED
    if suite not in ("base", "lsqb"):
        raise ValueError(f"unknown graph suite {suite}")
    cells = (LSQB,) if suite == "lsqb" else (*CELLS, ANALYTICS)
    for cell in cells:
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            root = Path(temp)
            opened = ladybug_store(root, cell) if backend == "ladybugdb" else nullcontext(store(root, cell))
            with opened as (connect, initial, graph):
                plans = streams(graph, cell, clients)
                result = driver.run_trial(connect, "read", initial, plans, initial)
        yield {
            "backend": backend,
            "version": release,
            "lane": "graph_lsqb" if cell == LSQB else "graph",
            "cell": cell,
            "profile": "smoke" if cell == LSQB else "micro",
            "form": "cypher_per_pair" if cell == LSQB and backend == "humemdb" else "cypher",
            "client_model": "one thread per connection",
            "deadline_s": driver.DEADLINE,
            **(
                {"query_order": [[q for q, _ in stream] for stream in plans]}
                if cell in (ANALYTICS, LSQB)
                else {"bindings": [stream[0][0] for stream in plans]}
            ),
            **result,
        }


def engine(backend, cell):
    return ENGINES[backend](durability="bounded", mem_gb=cell.memory_mib / 1024)


def surreal_conflict(exc):
    """The document lane's classifier. The graph lane's own class reports no conflicts."""
    lane = sys.modules["document_engine_surrealdb"]
    return lane.is_transient_conflict(exc) or "can be retried" in str(exc)


def neo4j_applied(client, heap, cache):
    """Read both memory settings back from the server and require the lane's sizes."""
    names = {"server.memory.heap.max_size": heap, "server.memory.pagecache.size": cache}
    query = "SHOW SETTINGS $names YIELD name, value RETURN name, value"
    applied = dict(client.run(query, {"names": list(names)}))
    units = {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}
    found = {name: float(value[:-3]) * units[value[-3:]] for name, value in applied.items()}
    wanted = {name: float(value[:-1]) * {"m": 1, "g": 1024}[value[-1]] for name, value in names.items()}
    if found != wanted:
        raise ValueError(f"neo4j applied {applied}, expected {names}")
    return applied


def neo4j_env(root, heap, cache, plugins=False, server_settings=()):
    """Write a private copy of the image's configuration with the lane's memory settings and the store's paths.

    `plugins` installs APOC Core and GDS from the image, which is what the image's `NEO4J_PLUGINS` does in the lane's container."""
    conf = root / "conf"
    shutil.copytree(NEO4J_HOME / "conf", conf)
    path = conf / "neo4j.conf"
    kept = [line for line in path.read_text().splitlines() if not line.startswith("server.directories.")]
    settings = {f"server.directories.{name}": root / name for name in ("data", "logs", "run", "import")}
    settings.update({"server.memory.heap.max_size": heap, "server.memory.pagecache.size": cache})
    if plugins:
        (root / "plugins").mkdir()
        for pattern in ("labs/apoc-*-core.jar", "products/neo4j-graph-data-science-*.jar"):
            (jar,) = NEO4J_HOME.glob(pattern)
            shutil.copy(jar, root / "plugins")
        settings.update(
            {"server.directories.plugins": root / "plugins", "dbms.security.procedures.unrestricted": "apoc.*,gds.*"}
        )
    settings.update(server_settings)
    path.write_text("\n".join([*kept, *(f"{name}={value}" for name, value in settings.items()), ""]))


def neo4j_load(owner, root, env):
    """The lane's load: its CSV files, its offline import, then its indexes on the started server."""
    bolt = sys.modules[type(owner).__module__]
    bolt.write_neo4j_import_files(data.read_tables(root / "data"), str(root / "import"))
    neo4j_import(owner, root, env, bolt.NEO4J_IMPORT_ARGS)


def neo4j_import(owner, root, env, import_args):
    """The lane's offline import of the CSV files under `root/import`."""
    admin = str(NEO4J_HOME / "bin" / "neo4j-admin")
    bolt = sys.modules["graph_engine_bolt"]
    args = [a.replace(bolt.IMPORT_DIR, str(root / "import")) for a in import_args]
    for command in ([admin, "dbms", "set-initial-password", bolt.NEO4J_PASSWORD], [admin, *args]):
        done = subprocess.run(
            command, env={**os.environ, **env}, cwd=root, capture_output=True, text=True, timeout=START_S
        )
        if done.returncode:
            raise RuntimeError(f"neo4j-admin {command[1]} failed: {(done.stdout + done.stderr)[-1500:]}")


@contextmanager
def neo4j_store(
    root,
    cell,
    *,
    create,
    adapter=None,
    load=neo4j_load,
    plugins=False,
    server_settings=(),
    prepare=None,
    opened=None,
    wrap=None,
):
    """The pinned server on a private store. The hooks are for `multi_client_graph_queries`: its adapter class, load, indexes and sessions."""
    import neo4j

    adapter = adapter or (lambda: engine("neo4j", cell))
    owner = adapter()
    heap, cache, _ = owner.memory()
    env = {"NEO4J_HOME": str(NEO4J_HOME), "NEO4J_CONF": str(root / "conf")}
    if create:
        neo4j_env(root, heap, cache, plugins, server_settings)
        load(owner, root, env)

    @contextmanager
    def connect():
        client = adapter()
        # One pooled connection per client. The driver would otherwise replay some failed autocommit queries once.
        with neo4j.GraphDatabase.driver(
            NEO4J_URL,
            auth=client.AUTH,
            max_connection_pool_size=1,
            connection_timeout=driver.DEADLINE,
            disable_auto_commit_retries=True,
        ) as handle:
            client.driver = handle
            yield client, id(handle)

    errors = []
    command = [str(NEO4J_HOME / "bin" / "neo4j"), "console"]
    try:
        with tempfile.TemporaryFile() as log:
            with cell.process(
                root, command, errors, log=log, extra_env=env, stop_codes=(0, 143), stop_s=STOP_S
            ) as server:
                deadline = time.monotonic() + START_S
                # Retry only the readiness probe.
                while True:
                    try:
                        with connect() as (probe, _):
                            probe.driver.verify_connectivity()
                        break
                    except Exception as exc:
                        if server.poll() is not None or time.monotonic() >= deadline:
                            tail = os.pread(log.fileno(), 2000, max(0, os.fstat(log.fileno()).st_size - 2000))
                            exc.add_note(tail.decode(errors="replace"))
                            raise
                        time.sleep(0.2)
                with connect() as (first, _):
                    if first.server_version() != VERSIONS["neo4j"]:
                        raise ValueError(f"unexpected neo4j version: {first.server_version()}")
                    applied = neo4j_applied(first, heap, cache)
                    if create and prepare is not None:
                        prepare(first)
                    elif create:
                        with first.driver.session() as session:
                            for label in ("Person", "Message", "Tag"):
                                session.run(first.index_ddl(label)).consume()
                            first.await_indexes(session)
                    if opened is not None:
                        opened(first)
                cell.check(server.pid)

                @contextmanager
                def clients():
                    with connect() as (client, ident):
                        yield wrap(client) if wrap else Neo4jSession(client, clients.cell), ident

                yield clients, {"heap": heap, "pagecache": cache, "read_back": applied}
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def surreal_store(root, backend, cell, *, create):
    """Both deployments, loaded by the lane's statements and indexes."""
    import multi_client_surreal_document

    embedded = backend == "surrealdb_embedded"

    def prepare(owner):
        if owner.cx.version() != VERSIONS[backend]:
            raise ValueError(f"unexpected {backend} version: {owner.cx.version()}")
        if create:
            # The graph lane loads through the document lane's SurrealDB engine, so it needs the same guard.
            with multi_client_surreal_document.setup():
                owner._load_data(str(root / "data"))

    if embedded:
        owner = engine(backend, cell)

        @contextmanager
        def clients():
            client = engine(backend, cell)
            client.cx = owner.cx
            yield SurrealSession(client, clients.cell), id(owner.cx)

        try:
            (root / "store").mkdir(exist_ok=True)
            owner._connect(str(root / "store"))
            prepare(owner)
            if create:
                cell.check(None)
            yield clients, {"sync": owner.settings()["sync"]}
        finally:
            # The lane's close() hides a failed close.
            if owner.cx is not None:
                owner.cx.close()
        return

    errors = []
    try:
        # This verifies the sync interval in the server log and the shared budget on every start.
        with driver.surreal_sockets(root, errors, cell, "graph") as socket:

            @contextmanager
            def clients():
                with socket() as handle:
                    client = engine(backend, cell)
                    client.cx = handle
                    yield SurrealSession(client, clients.cell), id(handle)

            with socket() as handle:
                first = engine(backend, cell)
                first.cx = handle
                prepare(first)
            yield clients, {"sync": "1s"}
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def container_store(root, backend, name, cell, *, create):
    opened = (
        neo4j_store(root, cell, create=create)
        if backend == "neo4j"
        else surreal_store(root, backend, cell, create=create)
    )
    with opened as (connect, settings):
        connect.cell = name
        yield connect, settings


def container_trial(root, backend, name, clients, cell):
    embedded = backend == "surrealdb_embedded"
    packages = {package: version(package) for package in PACKAGES[backend]}
    if packages != {package: PINS[package] for package in packages}:
        raise ValueError(f"unexpected {backend} packages: {packages}")
    initial, graph = fixture(root / "data")
    plans = streams(graph, name, clients)
    queries = plans[0] if name == ANALYTICS else [(name, None)]
    result = None
    settings = {}
    trace = []
    try:
        with container_store(root, backend, name, cell, create=True) as (connect, settings):
            with cell.cpu_window() as cpu:
                result = driver.run_trial(
                    connect,
                    "read",
                    initial,
                    plans,
                    initial,
                    shared_handle=embedded,
                    trace=trace,
                    conflict=None if backend == "neo4j" else surreal_conflict,
                )
            result["shared_cpu"] = cpu

            def unchanged(observer):
                return driver.matches(observer, initial)

            result["observer_matches_acknowledged"] = driver.observe(connect, unchanged, result["errors"])
        with container_store(root, backend, name, cell, create=False) as (reopen, _):
            result["reopened_matches_acknowledged"] = driver.observe(reopen, unchanged, result["errors"])
        if False in (result["observer_matches_acknowledged"], result["reopened_matches_acknowledged"]):
            result["errors"].append("state differs from the fixture")
        result["ok"] = result["ok"] and not result["errors"]
    except Exception as exc:
        if result is None:
            raise
        result.setdefault("observer_matches_acknowledged", None)
        result.setdefault("reopened_matches_acknowledged", None)
        result["errors"].extend([f"{type(exc).__name__}: {exc}", *getattr(exc, "__notes__", ())])
        result["ok"] = False
    forms = ENGINES[backend].FORMS
    return dict(
        result,
        backend=backend,
        version=VERSIONS[backend],
        packages=packages,
        settings=settings,
        lane="graph",
        cell=name,
        profile="micro",
        trace=trace,
        conflicts=sum(t["outcome"] == "conflict" for t in trace),
        form={q: forms[q][0] for q, _ in queries},
        client_model="threads sharing one SDK handle" if embedded else "one thread per connection",
        deadline_s=driver.DEADLINE,
        **(
            {"query_order": [[q for q, _ in stream] for stream in plans]}
            if name == ANALYTICS
            else {"bindings": [stream[0][0] for stream in plans]}
        ),
        **({} if embedded else {"restart_verified": result["ok"]}),
        reopened_verified=result["ok"],
    )


def container_pilot(backend, clients, *, cell):
    if backend not in CONTAINER or clients not in driver.COUNTS:
        raise ValueError("unsupported graph trial")
    for name in (*CELLS, ANALYTICS):
        with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
            result = container_trial(Path(work), backend, name, clients, cell)
        yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("base", "lsqb"), default="base")
    parser.add_argument("--backend", choices=("humemdb", "ladybugdb"), default="humemdb")
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.backend, suite=args.suite):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
