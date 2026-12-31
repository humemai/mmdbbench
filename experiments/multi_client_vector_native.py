"""The vector pilot's stores for ArcadeDB, SurrealDB and ArangoDB, in the shared container of `shared_pilot.py`.

Each store is loaded and indexed by the vector lane's own adapter, and searched and written in the lane's forms. A store yields a factory of
client connections and the facts of the trial, like the pgvector and Qdrant stores of `multi_client_vector`. Nothing here retries a request.
"""

from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
import re
import time

import arcade_pilot
import arcadedb_build
import multi_client as driver
import pilot_limit
from vector_lane import changes, engines

# The trial's backend name -> the lane's arm, which names its adapter and its write forms.
ARMS = {
    "arcadedb_embedded": "arcadedb_jvm",
    "arcadedb_embedded_native": "arcadedb_native",
    "arcadedb_server": "arcadedb_server",
    "arcadedb_server_native": "arcadedb_server_native",
    "surrealdb_embedded": "surrealdb",
    "surrealdb_server": "surrealdb_server",
    "arangodb": "arangodb",
}
EMBEDDED = ("arcadedb_embedded", "arcadedb_embedded_native", "surrealdb_embedded")
CLASSES = {
    "arcadedb_jvm": engines.ArcadeJvm,
    "arcadedb_native": engines.ArcadeNative,
    "arcadedb_server": engines.ArcadeServer,
    "arcadedb_server_native": engines.ArcadeServerNative,
    "surrealdb": engines.SurrealDB,
    "surrealdb_server": engines.SurrealDBServer,
    "arangodb": engines.ArangoDB,
}
# The search breadth of every trial, at or above the 128 rows of the fixture. ArangoDB probes every list of its index instead.
BREADTH = 128
ARCADE_URL = "http://127.0.0.1:2480"
START_S = 180


class ArcadeWriter(changes._Arcade):
    """The lane's statements. The index on `vid` is made once with the store: every client's writer would otherwise create it."""

    def prepare(self):
        self.served = hasattr(self.e, "_sql")


FORMS = {arm: ArcadeWriter if arm.startswith("arcadedb") else changes.FORMS[arm] for arm in ARMS.values()}


def stored_rows(engine):
    """Every stored ID with its float32 bytes, read from the records and not through the vector index."""
    import numpy as np

    if engine.arm.startswith("arcadedb"):
        query = "SELECT vid, embedding FROM Article"
        if hasattr(engine, "_sql"):
            rows = engine._sql(query, query=True)
        else:
            rows = engine.db.query("sql", query).to_list()
        rows = [(int(r["vid"]), r["embedding"]) for r in rows]
    elif engine.arm == "arangodb":
        query = f"FOR d IN {engine.COLLECTION} RETURN [d._key, d.embedding]"
        rows = [(int(key), value) for key, value in engine.db.aql.execute(query, batch_size=10000)]
    else:
        rows = [(int(r["id"].id), r["embedding"]) for r in engine.q(f"SELECT id, embedding FROM {engine.TABLE}")]
    return [(key, np.asarray(list(value), dtype=np.float32).tobytes()) for key, value in rows]


def conflict_of(backend):
    if backend.startswith("arcadedb"):
        kv = driver.kv_modules()[1]
        return lambda exc: kv.is_conflict(str(exc))
    if backend == "arangodb":
        return lambda exc: getattr(exc, "error_code", None) == 1200
    if backend.startswith("surrealdb"):
        import multi_client_graph

        driver.small_pass.registry("document")
        return multi_client_graph.surreal_conflict
    return None


def config(root, backend):
    cfg = engines.Config(128, "l2", driver.hostjob.cell_cores(), mem_gib=1, workdir=str(root), heap="1g")
    cfg.path = str(root / "store") if backend in EMBEDDED else None
    return cfg


def breadth(engine):
    engine.set_breadth(BREADTH if engine.arm != "arangodb" else engine.nlists)


@contextmanager
def arcade_embedded(root, cell, errors, base, backend):
    cfg = config(root, backend)
    cls = CLASSES[ARMS[backend]]
    wheel = "arcadedb" if backend.endswith("_native") else "arcadedb-jvm"
    if version(wheel) != arcadedb_build.WHEEL_RELEASE:
        raise ValueError(f"unexpected {wheel} package")
    owner = cls(cfg)
    owner.open(existing=base is None)
    try:
        arcade_pilot.restore_hup(type("Owner", (), {"ARCADEDB_BUILD": "native" if "native" in backend else "jvm"}))
        if base is not None:
            cell.check(None)
            owner.load(base)
            owner.build_index()
            owner.db.command("sql", changes._Arcade.INDEX)

        @contextmanager
        def connect():
            client = cls(cfg)
            client.db, client._a, client.engine_backend = owner.db, owner._a, owner.engine_backend
            breadth(client)
            yield client, id(owner.db)

        facts = {
            "versions": {"server": owner.version},
            "settings": owner.verify_durability(),
            "index": {"type": "lsm_vector", "ef_search": BREADTH},
        }
        yield connect, facts
    finally:
        owner.close()


@contextmanager
def arcade_server(root, cell, errors, base, backend):
    cfg = config(root, backend)
    cls = CLASSES[ARMS[backend]]
    if version("requests") != "2.34.2":
        raise ValueError("unexpected requests version")
    owner = cls(cfg)
    if owner.container_image != arcadedb_build.image(owner.ARCADEDB_BUILD):
        raise ValueError("unexpected ArcadeDB image")
    owner.url = ARCADE_URL
    command, env = arcade_pilot.server_command(owner, root)

    def client():
        engine = cls(cfg)
        engine.url = ARCADE_URL
        return engine

    with arcade_pilot.arcade_process(cell, root, command, env) as server:
        deadline = time.monotonic() + START_S
        # Retry only the readiness probe.
        while True:
            try:
                owner._http("/api/v1/ready", None, "GET", timeout=5)
                break
            except (OSError, RuntimeError):
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.2)
        cell.check(server.pid)
        if base is not None:
            owner._http("/api/v1/server", {"command": f"create database {owner.DB}"})
            owner.load(base)
            owner.build_index()
            owner._sql(changes._Arcade.INDEX)
        release = owner._http("/api/v1/server?mode=basic", None, "GET").get("version", "")
        if not re.match(rf"{re.escape(arcadedb_build.RELEASE)}(?:\s|$)", release):
            raise ValueError(f"unexpected ArcadeDB release: {release}")
        if not (root / "databases" / owner.DB).is_dir():
            raise ValueError("ArcadeDB did not use the private store")

        @contextmanager
        def connect():
            engine = client()
            engine.reply_wait_s = driver.CLIENT_WAIT
            breadth(engine)
            with pilot_limit.limit(query="session setup"):
                engine.row_count()  # opens this client's own HTTP session
            try:
                yield engine, id(engine.sess)
            finally:
                engine.close_client()

        facts = {
            "versions": {"server": release},
            "settings": owner.verify_durability(),
            "index": {"type": "lsm_vector", "ef_search": BREADTH},
        }
        try:
            yield connect, facts
        finally:
            owner.close_client()


@contextmanager
def surreal_embedded(root, cell, errors, base, backend):
    import multi_client_graph_queries

    multi_client_graph_queries.surreal_packages(backend)
    cfg = config(root, backend)
    owner = engines.SurrealDB(cfg)
    owner.open(existing=base is None)
    try:
        if base is not None:
            cell.check(None)
            owner.load(base)
            owner.build_index()

        @contextmanager
        def connect():
            client = engines.SurrealDB(cfg)
            client.db = owner.db
            client.set_breadth(BREADTH)
            yield client, id(owner.db)

        facts = {
            "versions": {"server": owner.version},
            "settings": owner.verify_durability(),
            "index": {"type": "hnsw", "ef_search": BREADTH},
        }
        yield connect, facts
    finally:
        owner.close()


@contextmanager
def surreal_server(root, cell, errors, base, backend):
    import multi_client_graph
    import multi_client_graph_queries

    multi_client_graph_queries.surreal_packages(backend)
    cfg = config(root, backend)
    # This verifies the sync interval in the server log and the shared budget on every start.
    with driver.surreal_sockets(root, errors, cell, "vector") as socket:
        with socket() as handle:
            release = handle.version()
            if release != multi_client_graph.VERSIONS[backend]:
                raise ValueError(f"unexpected {backend} version: {release}")
            if base is not None:
                owner = engines.SurrealDBServer(cfg)
                owner.db = handle
                owner.load(base)
                owner.build_index()

        @contextmanager
        def connect():
            with socket() as own:
                client = engines.SurrealDBServer(cfg)
                client.db = own
                client.set_breadth(BREADTH)
                yield client, id(own)

        yield (
            connect,
            {
                "versions": {"server": release},
                "settings": {"sync": "1s"},
                "index": {"type": "hnsw", "ef_search": BREADTH},
            },
        )


@contextmanager
def arango(root, cell, errors, base, backend):
    if version("python-arango") != "8.4.0":
        raise ValueError(f"unexpected python-arango: {version('python-arango')}")
    cfg = config(root, backend)
    password = driver.kv_modules()[1].ARANGO_PASSWORD

    def bind(cx, db):
        engine = engines.ArangoDB(cfg)
        engine.cl, engine.db, engine.port, engine.PASSWORD = cx, db, 8529, password
        return engine

    # `--vector-index` is the lane's opt-in of the feature in 3.12.
    with driver.arango_database(
        root, base is not None, errors, cell, engines.ArangoDB.DB, flags=("--vector-index", "true")
    ) as open_db:
        with open_db() as (cx, db):
            owner = bind(cx, db)
            release = db.version()
            if release != "3.12.15":
                raise ValueError(f"unexpected ArangoDB version: {release}")
            if base is not None:
                owner.load(base)
                owner.build_index()
            settings = owner.verify_durability()
            (index,) = [i for i in db.collection(owner.COLLECTION).indexes() if i["type"] == "vector"]
            nlists = index["params"]["nLists"]
            metric, owner_fn, order = owner.FORMS[cfg.metric]

        @contextmanager
        def connect():
            with open_db() as (cx, db):
                client = bind(cx, db)
                client.fn, client.order, client.nlists = owner_fn, order, nlists
                breadth(client)
                yield client, id(cx)

        facts = {
            "versions": {"server": release},
            "settings": settings,
            "index": {"type": "ivf", "metric": metric, "n_lists": nlists, "n_probe": nlists},
        }
        yield connect, facts


def store(backend):
    opened = {
        "surrealdb_embedded": surreal_embedded,
        "surrealdb_server": surreal_server,
        "arangodb": arango,
    }.get(backend, arcade_embedded if backend in EMBEDDED else arcade_server)

    def open_store(root, cell, errors, base):
        return opened(Path(root), cell, errors, base, backend)

    return open_store
