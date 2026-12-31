"""SurrealDB document checks with no replay, including the state after a conflict."""

from contextlib import contextmanager, redirect_stdout
from importlib.metadata import version
import sys

import multi_client as driver
import multi_client_document as document

EMBEDDED = "surrealdb_embedded"
SERVED = "surrealdb"
SDK = "3.0.0"
SERVER = {EMBEDDED: "surrealdb-4.0.0", SERVED: "surrealdb-4.1.4"}
DATABASE = "docs"


@contextmanager
def setup(lane_module=None):
    """A lane's loader reports retries on stdout, which carries the pilot's JSON, and polls an index every few seconds.

    `lane_module` names the lane that polls, the document lane unless given.
    """
    lane = sys.modules[lane_module or document.ENGINES[SERVED].__module__]
    poll = lane.INDEX_POLL_S
    lane.INDEX_POLL_S = 0.05
    try:
        with redirect_stdout(sys.stderr):
            yield
    finally:
        lane.INDEX_POLL_S = poll


def load(engine, works):
    with setup():
        engine._load_statement(list(works.values()))
        if engine.count() != len(works):
            raise RuntimeError("the load lost documents")
        for name, fields in engine.INDEXES:
            engine._define_index(name, fields)


@contextmanager
def store(root, backend, session, works, cell, *, create, engines=None, loader=None):
    """Open the private store, loading it first with `create`. Yield a connection factory and the verified settings."""
    embedded = backend == EMBEDDED
    packages = {name: version(name) for name in ("surrealdb", *(("surrealdb-embedded",) if embedded else ()))}
    if set(packages.values()) != {SDK}:
        raise ValueError(f"unexpected SurrealDB packages: {packages}")
    settings = {"sync": "1s", "version": SERVER[backend], "packages": packages}

    def engine():
        return (engines or document.ENGINES)[backend](durability="bounded", mem_gb=cell.memory_mib / 1024)

    def prepare(owner):
        if owner.db.version() != SERVER[backend]:
            raise ValueError(f"unexpected {backend} version: {owner.db.version()}")
        if create:
            (loader or load)(owner, works)

    if embedded:
        owner = engine()

        @contextmanager
        def connect():
            yield session(owner), id(owner.cx)

        try:
            owner._open_store(str(root / owner.DIRNAME))
            if owner.settings() != {"sync": "1s"}:
                raise ValueError(f"unexpected SurrealKV settings: {owner.settings()}")
            prepare(owner)
            if create:
                cell.check(None)
            yield connect, settings
        finally:
            # The lane's close() hides a failed close.
            if owner.cx is not None:
                owner.cx.close()
        return

    errors = []
    try:
        # This verifies the sync interval in the server log and the shared budget on every start.
        with driver.surreal_sockets(root, errors, cell, DATABASE) as socket:

            @contextmanager
            def connect():
                with socket() as handle:
                    client = engine()
                    client.cx = client.db = handle
                    yield session(client), id(handle)

            with connect() as (first, _):
                prepare(first.engine)
            yield connect, settings
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


def scan(engine):
    rows = engine.cx.query(f"SELECT * FROM {engine.TABLE}").execute()[-1]
    return len(rows), ((doc["id"], doc) for doc in map(engine._doc, rows))


def trial(root, backend, plan, works, cell):
    def open_store(session, *, create):
        return store(root, backend, session, works, cell, create=create)

    result = document.engine_trial(
        plan,
        works,
        cell,
        open_store=open_store,
        scan=scan,
        conflict=document.ENGINES[backend](durability="bounded").is_conflict,
        shared_handle=backend == EMBEDDED,
    )
    return dict(
        result,
        backend=backend,
        version=SERVER[backend],
        client_model="threads sharing one SDK handle" if backend == EMBEDDED else "one thread per connection",
    )


def pilot(backend, clients, *, cell):
    if backend not in SERVER or clients not in driver.COUNTS:
        raise ValueError("unsupported SurrealDB document trial")
    yield from document.engine_pilot(clients, cell, lambda root, plan, works: trial(root, backend, plan, works, cell))
