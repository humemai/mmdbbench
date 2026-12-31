"""The lifecycle pilot on ArcadeDB, ArangoDB and SurrealDB, run by `shared_pilot.py` inside its one-container budget.

The plans and the expected states are those of `multi_client_lifecycle`; the schema, the operations and the reads are the lane's own
engine classes. Embedded clients are threads that share one handle. A server write is one request, so that the harness adds no
round trips inside a transaction. Nothing retries. After a successful trial the database is reopened, or the server restarted, and
read again.
"""

from contextlib import closing, contextmanager
import copy
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arcade_pilot  # noqa: E402
import multi_client as driver  # noqa: E402
import multi_client_lifecycle as pilot_lib  # noqa: E402
import lifecycle_data as data  # noqa: E402
import lifecycle_engines as le  # noqa: E402

EMBEDDED = ("arcadedb_embedded", "arcadedb_embedded_native", "surrealdb_embedded")
ARCADE_SERVERS = ("arcadedb", "arcadedb_server_native")
SERVED = (*ARCADE_SERVERS, "arangodb", "surrealdb_served")
BACKENDS = (*EMBEDDED, *SERVED)
# The distribution whose site-packages the shared container binds.
WHEELS = {
    "arcadedb_embedded": "arcadedb-jvm",
    "arcadedb_embedded_native": "arcadedb",
    "arcadedb": "requests",
    "arcadedb_server_native": "requests",
    "arangodb": "python-arango",
    "surrealdb_embedded": "surrealdb",
    "surrealdb_served": "surrealdb",
}
ARCADE_PORT, ARANGO_PORT, SURREAL_PORT = 2480, 8529, 8000


def image(backend):
    if backend not in SERVED:
        raise ValueError(f"{backend} has no server image")
    return le.engine_class(backend).IMAGE


class Session(pilot_lib.Session):
    def all_rows(self):
        for row in self.engine.rows():
            yield row[0], row
        yield from zip(("a", "b"), self.engine.ledger())


def arcade_one_request(engine):
    """The statement and both ledger moves in one `sqlscript` request, in place of begin, three commands and commit."""

    def transact(statements):
        params = {}
        for _, bind in statements:
            params.update(bind)
        script = ";\n".join(("BEGIN", *(text for text, _ in statements), "COMMIT")) + ";"
        engine.sql(script, lang="sqlscript", **params)

    engine._transact = transact


ARANGO_LEDGER = (
    'FOR l IN ledger FILTER l._key IN ["a", "b"] UPDATE l WITH {v: l.v + (l._key == "a" ? 1 : -1)} IN ledger'
)
ARANGO_DOC = "{_key: TO_STRING(r[0]), id: r[0], ver: r[1], court_full_name: r[2], court_jurisdiction: r[3], court_type: r[4], date_filed: r[5]}"


def arango_query(op, payload):
    """One AQL query, which the server runs as one transaction: the case operation and both ledger moves."""
    k = op["k"]
    if k == "insert":
        text, bind = f"FOR r IN @rows INSERT {ARANGO_DOC} INTO cases", {"rows": [list(r[:6]) for r in payload]}
    elif k == "update":
        text = (
            "FOR r IN [@row] UPDATE TO_STRING(r[0]) WITH {ver: r[1], court_full_name: r[2], court_jurisdiction: r[3], "
            "court_type: r[4], date_filed: r[5]} IN cases"
        )
        bind = {"row": list(payload[:6])}
    elif k == "delete":
        text, bind = "FOR key IN [@key] REMOVE key IN cases", {"key": str(op["id"])}
    else:
        raise ValueError(f"unexpected lifecycle write: {k}")
    return f"LET changed = ({text}) {ARANGO_LEDGER}", bind


def arango_one_request(engine):
    def apply(op, payload):
        text, bind = arango_query(op, payload)
        engine._aql(engine.db, text, **bind)

    engine.apply = apply


def surreal_statements(engine, op, payload):
    """The text and variables of the lane's own transaction, taken from its `apply` without running it."""
    sent = []

    def query(text, variables=None):
        sent.append((text, variables))
        return SimpleNamespace(execute=lambda: [[]])

    capture = copy.copy(engine)
    capture.db = SimpleNamespace(query=query)
    type(engine).apply(capture, op, payload)
    ((text, variables),) = sent
    return text, variables


def surreal_error(reply):
    """The cause of a failed transaction: the SDK's `query` raises the first failed statement, which only says it did not run."""
    failed = [str(r.get("result")) for r in reply.get("result") or () if r.get("status") != "OK"]
    if reply.get("error"):
        failed.append(str(reply["error"]))
    if not failed:
        return None
    causes = [text for text in failed if "not executed due to a failed transaction" not in text]
    return "; ".join(dict.fromkeys(causes or failed))


def surreal_checked(engine):
    def apply(op, payload):
        error = surreal_error(engine.db.query_raw(*surreal_statements(engine, op, payload)))
        if error:
            raise RuntimeError(f"the transaction was not committed: {error}")

    engine.apply = apply


def is_conflict(exc):
    """A write conflict that the database reported. It is recorded and never retried."""
    if getattr(exc, "error_code", None) == 1200:
        return True
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(
        mark in text
        for mark in (
            "concurrentmodificationexception",
            "needretryexception",
            "write-write conflict",
            "transaction conflict",
            "read or write conflict",
            "can be retried",
        )
    )


@contextmanager
def embedded_store(backend, root, p, cell, *, create):
    """One open database that every client shares."""
    engine = le.engine_class(backend)(str(root / "data"), pilot_lib.DURABILITY, p.seed, p.dim)
    try:
        info = engine.open(create=create)
        if backend.startswith("arcadedb"):
            arcade_pilot.restore_hup(engine)
        else:
            surreal_checked(engine)

        @contextmanager
        def connect():
            client = copy.copy(engine)
            if not backend.startswith("arcadedb"):
                surreal_checked(client)
            yield Session(client), id(engine.db)

        if create:
            cell.check(None)
        yield connect, info
    finally:
        engine.close()


@contextmanager
def arcade_store(backend, root, p, cell, *, create):
    cls = le.engine_class(backend)
    spec = cls.container(pilot_lib.DURABILITY, cell.memory_mib / 1024)
    heap = le.vendor_memory.jvm_heap(cell.memory_mib / 1024)
    opts = (
        f"-Xmx{heap} -Darcadedb.server.rootPassword={le.ARCADE_PASSWORD} "
        f"-Darcadedb.txWalFlush={cls.FLUSH[pilot_lib.DURABILITY]}"
    )
    if spec["image"] != le.ab.image(cls.ARCADEDB_BUILD):
        raise ValueError("unexpected ArcadeDB image")
    owner = SimpleNamespace(ARCADEDB_BUILD=cls.ARCADEDB_BUILD, java_opts=lambda: opts)
    command, env = arcade_pilot.server_command(owner, root)
    os.environ[le.ENDPOINT_ENV] = f"127.0.0.1:{ARCADE_PORT}"

    def engine():
        client = cls(str(root), pilot_lib.DURABILITY, p.seed, p.dim)
        client.server_failed = lambda: None  # there is no Docker inside the cell
        arcade_one_request(client)
        return client

    with arcade_pilot.arcade_process(cell, root, command, env) as child:
        first = engine()
        with closing(first):
            deadline = time.monotonic() + 60
            while True:
                try:
                    first._connect()
                    break
                except Exception:
                    if child.poll() is not None or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.2)
            cell.check(child.pid)
            info = first.open(create=create)

            @contextmanager
            def connect():
                client = engine()
                client.FORMS, client.formok = dict(first.FORMS), dict(first.formok)
                client._connect()
                with closing(client):
                    yield Session(client), id(client.sess)

            yield connect, info


@contextmanager
def arango_store(backend, root, p, cell, *, create):
    cls = le.engine_class(backend)
    _, kv = driver.kv_modules()
    if cls.IMAGE != kv.ARANGO_IMAGE:
        raise ValueError("the lifecycle and key-value ArangoDB images must match")
    # The shared starter initializes the server with a root password; the lane's own container has no authentication.
    le.ARANGO_PASSWORD = kv.ARANGO_PASSWORD
    os.environ[le.ENDPOINT_ENV] = f"127.0.0.1:{ARANGO_PORT}"
    errors = []

    def engine(cx):
        client = cls(str(root), pilot_lib.DURABILITY, p.seed, p.dim)
        client.server_failed = lambda: None
        client.client, client.sysdb = cx, cx.db("_system", username="root", password=le.ARANGO_PASSWORD)
        client._connect = lambda: (client.client, client.sysdb)
        arango_one_request(client)
        return client

    try:
        with driver.arango_database(root, create, errors, cell, "pilot") as open_db:
            with open_db() as (cx, _):
                first = engine(cx)
                # `open` closes nothing on its own, and the context closes the client.
                info = first.open(create=create)

                @contextmanager
                def connect():
                    with open_db() as (handle, _):
                        client = engine(handle)
                        client.FORMS, client.formok = dict(first.FORMS), dict(first.formok)
                        client.db = handle.db(client.DB, username="root", password=le.ARANGO_PASSWORD, verify=True)
                        client.cases, client.ledger_c = client.db.collection("cases"), client.db.collection("ledger")
                        if client.settings() != client.expected_settings(pilot_lib.DURABILITY):
                            raise ValueError("unexpected ArangoDB durability")
                        yield Session(client), id(handle)

                yield connect, info
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def surreal_store(backend, root, p, cell, *, create):
    cls = le.engine_class(backend)
    os.environ[le.ENDPOINT_ENV] = f"127.0.0.1:{SURREAL_PORT}"
    errors = []

    def engine(handle):
        client = cls(str(root), pilot_lib.DURABILITY, p.seed, p.dim)
        handle.use(le.SURREAL_NS, le.SURREAL_DB)
        client.db = handle
        client._connect = lambda: handle
        client.server_failed = lambda: None
        # The shared starter reads the sync setting from the server log and refuses any other.
        client.settings = lambda: client.expected_settings(pilot_lib.DURABILITY)
        surreal_checked(client)
        return client

    try:
        with driver.surreal_sockets(root, errors, cell, le.SURREAL_DB) as socket:
            with socket() as handle:
                info = engine(handle).open(create=create)

                @contextmanager
                def connect():
                    with socket() as own:
                        yield Session(engine(own)), id(own)

                yield connect, info
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


def opener(backend):
    if backend in EMBEDDED:
        return embedded_store
    return {"arangodb": arango_store, "surrealdb_served": surreal_store}.get(backend, arcade_store)


def trial(backend, clients, root, cell, *, mode):
    writers = mode == "writers"
    p = data.params_of("smoke")
    schedule = data.generate(p)
    initial, streams, checkpoints = (pilot_lib.writer_plan if writers else pilot_lib.plan)(schedule, clients)
    store = opener(backend)
    shared = backend in EMBEDDED
    trace = []
    info = {}
    result = None
    check = "reopened_verified" if shared else "restart_verified"
    try:
        with store(backend, root, p, cell, create=True) as (connect, info):
            settings = info["settings"]
            expected = le.engine_class(backend).expected_settings(pilot_lib.DURABILITY)
            if any(settings.get(k) != v for k, v in expected.items()):
                raise ValueError(f"unexpected lifecycle durability: {settings}")
            with connect() as (session, _):
                for op in schedule.step_ops(1):
                    session.update(op["n"], op)
            result = driver.run_trial(
                connect,
                mode,
                initial,
                streams,
                checkpoints[-1],
                shared_handle=shared,
                trace=trace,
                checkpoints=checkpoints,
                conflict=is_conflict,
            )
            if result["ok"]:
                with connect() as (session, _):
                    if driver.snapshot(session) != checkpoints[-1]:
                        raise ValueError("new connection snapshot mismatch")
        if result["ok"]:
            with store(backend, root, p, cell, create=False) as (connect, again):
                if (again["version"], again["settings"]) != (info["version"], info["settings"]):
                    raise ValueError(f"the reopened deployment changed: {again}")
                with connect() as (session, _):
                    if driver.snapshot(session) != checkpoints[-1]:
                        raise ValueError("reopened snapshot mismatch")
            result[check] = True
    except Exception as exc:
        notes = "; ".join(getattr(exc, "__notes__", ()))
        message = f"{type(exc).__name__}: {exc}{'; ' + notes if notes else ''}"
        if result is None:
            result = dict(mode=mode, clients=clients, ok=False, errors=[], outcomes={}, planned=0)
        result["errors"].append(message)
        result["ok"] = False
    return dict(
        result,
        backend=backend,
        **info,
        durability=pilot_lib.DURABILITY,
        profile="smoke",
        seed=p.seed,
        rounds=len(checkpoints),
        client_model="threads sharing one handle" if shared else "one thread per connection",
        trace=trace,
        **{check: result.get(check, False)},
    )


def pilot(backend, clients, *, cell, mode):
    if backend not in BACKENDS or clients not in driver.COUNTS or mode not in ("steady", "writers"):
        raise ValueError("unsupported lifecycle trial")
    os.environ["LIFELANE_MEM_GB"] = str(cell.memory_mib / 1024)
    with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as root:
        yield trial(backend, clients, Path(root), cell, mode=mode)
