"""ArangoDB and ArcadeDB document checks with no replay, and the store of every document database that runs in the shared container.

The server entries start from the lane's pinned image, and the Python driver and the server share one budget. The embedded ArcadeDB
builds open one database in the driver's process, and the clients are threads that share it. The case loop, the comparisons and the
check after a restart or reopen are those of `multi_client_document`; the engines are the single-client lane's own classes.
"""

from contextlib import closing, contextmanager
from functools import partial
from importlib.metadata import version
from pathlib import Path
import re
import time

import arcade_kv_server
import arcade_pilot
import arcadedb_build
import multi_client as driver
import multi_client_document as document
import multi_client_server_document as server_document
import document_cells as cells  # the document modules put their folder on the path

ARANGO = "arangodb"
ARANGO_VERSION = "3.12.15"
EMBEDDED = ("arcadedb_embedded", "arcadedb_embedded_native")
SERVED = ("arcadedb_server", "arcadedb_server_native")
BACKENDS = (ARANGO, *EMBEDDED, *SERVED)
PACKAGES = {
    ARANGO: ("python-arango", "8.4.0"),
    "arcadedb_embedded": ("arcadedb-jvm", arcadedb_build.WHEEL_RELEASE),
    "arcadedb_embedded_native": ("arcadedb", arcadedb_build.WHEEL_RELEASE),
    **{backend: ("requests", "2.34.2") for backend in SERVED},
}
ARCADE_URL = "http://127.0.0.1:2480"


def client_package(backend):
    name, pinned = PACKAGES[backend]
    if version(name) != pinned:
        raise ValueError(f"unexpected {name} version: {version(name)}")
    return {name: pinned}


def copies(works):
    """The loaders may add their own fields to a document. The expected state must not get them."""
    return (dict(doc) for doc in works.values())


def write_forms(engine, works):
    """The D04b form the single-client lane would qualify: the first one the database parses. A later one is the lane's rewrite
    in the client. The probe writes the value that is already there, so it changes nothing. Any other refusal is left to the
    trial, which records it. D05 and D06 use the first form, and a refusal there stays in the trial record."""
    key, doc = next((key, doc) for key, doc in works.items() if doc["authorships"])
    op = {"key": key, "i": 0, "value": doc["authorships"][0]["is_corresponding"]}
    for name in cells.forms_of(engine, "D04b"):
        try:
            cells.call(engine, name, "D04b", op)
        except Exception as exc:
            if engine.is_syntax_error(exc):
                continue
        return {"D04b": name}
    raise RuntimeError("the database refuses every D04b form")


class ArcadeClient(arcade_kv_server.Client):
    """One connection that waits `CLIENT_WAIT` for a reply and names an expired wait as a timeout."""

    def request(self, method, url, **kwargs):
        import lean_http

        try:
            return super().request(method, url, **kwargs)
        except lean_http.Timeout as exc:
            raise TimeoutError(str(exc)) from exc


@contextmanager
def arango_store(root, session, works, cell, *, create, qualify=False):
    """Start the private server on `root`, loading it first with `create`."""
    settings = {"packages": client_package(ARANGO)}
    errors = []

    def engine(cx, db):
        client = server_document.lane_engine(ARANGO, cell)
        client.port, client.client, client.db, client.cx = 8529, cx, db, db
        client.col = db.collection(client.TABLE)
        return client

    try:
        name = server_document.lane_engine(ARANGO, cell).TABLE
        with driver.arango_database(root, create, errors, cell, name) as open_db:

            @contextmanager
            def connect():
                with open_db() as (cx, db):
                    client = engine(cx, db)
                    if client.col.properties().get("sync") is not False:
                        raise RuntimeError("unexpected ArangoDB waitForSync")
                    yield session(client), id(cx)

            with open_db() as (cx, db):
                if db.version() != ARANGO_VERSION:
                    raise ValueError(f"unexpected arangodb version: {db.version()}")
                if create:
                    db.create_collection(name, sync=False)
                first = engine(cx, db)
                if create:
                    col = first.col
                    first.import_works(col, copies(works))
                    if col.count() != len(works):
                        raise RuntimeError("the load lost documents")
                    first.create_indexes(col)
                ok, wrong = first.settings_ok()
                if not ok:
                    raise RuntimeError(f"unexpected arangodb settings: {wrong}")
                settings.update(first.settings(), version=db.version())
                if qualify:
                    settings["write_forms"] = write_forms(first, works)
            yield connect, settings
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def arcade_embedded_store(root, backend, session, works, cell, *, create, qualify=False):
    """Open one database that every client shares, loading it first with `create`."""
    settings = {"packages": client_package(backend)}
    owner = server_document.lane_engine(backend, cell)
    lib = owner._lib()
    path = str(root / "db")
    try:
        if create:
            db = lib.create_database(path, **owner._kw())
            try:
                arcade_pilot.restore_hup(owner)
                owner.load_documents(db, copies(works))
            finally:
                db.close()
        owner.db = owner.cx = lib.open_database(path, **owner._kw())
        arcade_pilot.restore_hup(owner)
        settings.update(arcade_pilot.arcade_settings(owner))
        if qualify:
            settings["write_forms"] = write_forms(owner.client_thread_copy(), works)

        @contextmanager
        def connect():
            yield session(owner.client_thread_copy()), id(owner.db)

        if create:
            cell.check(None)
        yield connect, settings
    finally:
        owner.close()


@contextmanager
def arcade_server_store(root, backend, session, works, cell, *, create, qualify=False):
    """Start the private server on `root`, loading it first with `create`."""
    settings = {"packages": client_package(backend)}
    owner = server_document.lane_engine(backend, cell)
    import document_engine_arcadedb_server as lane
    import arcadedb_server

    if owner.IMAGE != arcadedb_build.image(owner.ARCADEDB_BUILD):
        raise ValueError("unexpected ArcadeDB image")
    db_dir = root / "databases" / owner.DB
    if create == db_dir.is_dir():
        raise ValueError(f"unexpected ArcadeDB store at {db_dir}")
    cmd, env = arcade_pilot.server_command(owner, root)
    owner.opts = owner.java_opts()

    def bind(client):
        client.url_, client.cx, client.sid = ARCADE_URL, client, None
        client.sess = ArcadeClient()
        client.sess.auth = (arcadedb_server.USER, arcadedb_server.PASSWORD)
        client.db = lane.HttpDb(client)

    @contextmanager
    def connect():
        client = server_document.lane_engine(backend, cell)
        bind(client)
        with closing(client.sess):
            yield session(client), id(client.sess)

    with arcade_pilot.arcade_process(cell, root, cmd, env) as child:
        bind(owner)
        with closing(owner.sess):
            deadline = time.monotonic() + 60
            while child.poll() is None and time.monotonic() < deadline:
                try:
                    response = owner.sess.get(ARCADE_URL + "/api/v1/ready", timeout=1)
                    if 200 <= response.status_code < 300:
                        break
                except OSError:
                    pass
                time.sleep(0.2)
            else:
                raise RuntimeError(f"ArcadeDB did not become ready, exit status {child.poll()}")
            cell.check(child.pid)
            if create:
                owner.load_documents(copies(works))
            argv = Path(f"/proc/{child.pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
            settings.update(arcade_pilot.verify_arcade_server(owner, db_dir, argv))
            if not re.match(rf"arcadedb server {re.escape(arcadedb_build.RELEASE)}(?:\s|$)", settings["version"]):
                raise ValueError(f"unexpected ArcadeDB release: {settings['version']}")
            if qualify:
                settings["write_forms"] = write_forms(owner, works)
        yield connect, settings


def arango_scan(engine):
    rows = engine.aql(f"FOR d IN {engine.TABLE} RETURN UNSET(d, '_key', '_id', '_rev')")
    return len(rows), ((doc.get("id"), doc) for doc in rows)


def arcade_scan(engine):
    rows = engine.db.query("sql", f"SELECT FROM {engine.TABLE}").to_list()
    return len(rows), ((doc.get("id"), doc) for doc in rows)


def lane_store(backend):
    """The store opener, the scan of every record, the database version and whether the clients share one handle."""
    if backend in server_document.STORES:
        opener, scan = server_document.STORES[backend]
        return opener, scan, server_document.SERVER[backend], False
    if backend.startswith("surrealdb"):
        import multi_client_surreal_document as surreal

        return (
            partial(surreal.store, backend=backend),
            surreal.scan,
            surreal.SERVER[backend],
            backend == surreal.EMBEDDED,
        )
    if backend == ARANGO:
        return arango_store, arango_scan, ARANGO_VERSION, False
    if backend in EMBEDDED:
        opener = partial(arcade_embedded_store, backend=backend)
        return opener, arcade_scan, arcadedb_build.RELEASE, True
    if backend in SERVED:
        return partial(arcade_server_store, backend=backend), arcade_scan, arcadedb_build.RELEASE, False
    raise ValueError(f"unknown document backend {backend}")


def client_model(shared):
    return "threads sharing one SDK handle" if shared else "one thread per connection"


def trial(root, backend, plan, works, cell):
    opener, scan, engine_version, shared = lane_store(backend)

    def open_store(session, *, create):
        # Only a D04b trial on one of these databases looks for the form, before its first request.
        extra = {"qualify": True} if create and backend in BACKENDS and plan[0] == "D04b" else {}
        return opener(root=root, session=session, works=works, cell=cell, create=create, **extra)

    result = document.engine_trial(
        plan,
        works,
        cell,
        open_store=open_store,
        scan=scan,
        conflict=server_document.lane_engine(backend, cell).is_conflict,
        shared_handle=shared,
        form=document.lane_canonical,
    )
    return dict(result, backend=backend, version=engine_version, client_model=client_model(shared))


def pilot(backend, clients, *, cell):
    if backend not in BACKENDS or clients not in driver.COUNTS:
        raise ValueError("unsupported ArangoDB or ArcadeDB document trial")
    yield from document.engine_pilot(
        clients, cell, lambda root, plan, works: trial(root, backend, plan, works, cell), document.lane_canonical
    )
