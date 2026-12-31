"""SurrealDB document checks with no replay, including the state after a conflict."""

from contextlib import contextmanager, redirect_stdout
from importlib.metadata import version
from pathlib import Path
import sys
import tempfile

import multi_client as driver
import multi_client_document as document

EMBEDDED = "surrealdb_embedded"
SERVED = "surrealdb"
SDK = "3.0.0"
SERVER = {EMBEDDED: "surrealdb-4.0.0", SERVED: "surrealdb-4.1.4"}
DATABASE = "docs"


class Session:
    """The lane's operations on one handle. They send each statement once."""

    def __init__(self, engine, workload, prefixes, scans):
        self.engine = engine
        self.workload = workload
        self.prefixes = prefixes
        self.scans = scans

    def all_rows(self):
        rows = self.engine.cx.query(f"SELECT * FROM {self.engine.TABLE}").execute()[-1]
        # A short reply and a wrong document both fail the comparison. The count tells them apart.
        self.scans.append(len(rows))
        for row in rows:
            doc = self.engine._doc(row)
            yield doc["id"], document.canonical(doc, self.prefixes.get(doc["id"]))

    def read(self, key):
        return document.canonical(self.engine.read(key))

    def update(self, key, op):
        document.cells.call(self.engine, self.workload.lower(), self.workload, op)


@contextmanager
def setup():
    """The lane's loader reports retries on stdout, which carries this pilot's JSON, and polls an index every five seconds."""
    lane = sys.modules[document.ENGINES[SERVED].__module__]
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
def store(root, backend, session, works, cell, *, create):
    """Open the private store, loading it first with `create`. Yield a connection factory and the verified settings."""
    embedded = backend == EMBEDDED
    packages = {name: version(name) for name in ("surrealdb", *(("surrealdb-embedded",) if embedded else ()))}
    if set(packages.values()) != {SDK}:
        raise ValueError(f"unexpected SurrealDB packages: {packages}")
    settings = {"sync": "1s", "version": SERVER[backend], "packages": packages}

    def engine():
        return document.ENGINES[backend](durability="bounded", mem_gb=cell.memory_mib / 1024)

    def prepare(owner):
        if owner.db.version() != SERVER[backend]:
            raise ValueError(f"unexpected {backend} version: {owner.db.version()}")
        if create:
            load(owner, works)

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


def acknowledged(workload, mode, works, streams, trace, prefixes):
    def apply(rows, key, op):
        rows[key] = (
            document.data.apply_op(workload, op, rows[key]) if key in rows else document.data.new_work_for_d06(op)
        )

    rows = driver.acknowledged(mode, works, streams, trace, apply)
    if rows is None:
        return None
    return {key: document.canonical(doc, prefixes.get(key)) for key, doc in rows.items()}


def observe(connect, target, errors):
    """Compare on a new connection. Keep a failed scan as an error so the check after reopening still runs."""
    try:
        with connect() as (observer, _):
            return driver.matches(observer, target)
    except Exception as exc:
        errors.append(f"observer: {type(exc).__name__}: {exc}")
        return None


def trial(root, backend, plan, works, cell):
    workload, mode, initial, streams, expected, prefixes = plan
    trace = []
    scans = []
    result = None

    def session(engine):
        return Session(engine, workload, prefixes, scans)

    try:
        with store(root, backend, session, works, cell, create=True) as (connect, settings):
            with cell.cpu_window() as cpu:
                result = driver.run_trial(
                    connect,
                    mode,
                    initial,
                    streams,
                    expected,
                    shared_handle=backend == EMBEDDED,
                    trace=trace,
                    conflict=document.ENGINES[backend](durability="bounded").is_conflict,
                )
            result.update(shared_cpu=cpu, settings=settings)
            target = acknowledged(workload, mode, works, streams, trace, prefixes)
            result["observer_matches_acknowledged"] = observe(connect, target, result["errors"])
        with store(root, backend, session, works, cell, create=False) as (reopen, _):
            result["reopened_matches_acknowledged"] = observe(reopen, target, result["errors"])
        if False in (result["observer_matches_acknowledged"], result["reopened_matches_acknowledged"]):
            result["errors"].append("state differs from acknowledged operations")
        result["ok"] = result["ok"] and not result["errors"]
    except Exception as exc:
        if result is None:
            raise
        result.setdefault("observer_matches_acknowledged", None)
        result.setdefault("reopened_matches_acknowledged", None)
        result["errors"].extend([f"{type(exc).__name__}: {exc}", *getattr(exc, "__notes__", ())])
        result["ok"] = False
    return dict(
        result,
        backend=backend,
        version=SERVER[backend],
        lane="document",
        cell=workload,
        client_model="threads sharing one SDK handle" if backend == EMBEDDED else "one thread per connection",
        trace=trace,
        scanned_rows=scans,
        conflicts=sum(t["outcome"] == "conflict" for t in trace),
        deadline_s=driver.DEADLINE,
        **({} if backend == EMBEDDED else {"restart_verified": result["ok"]}),
        reopened_verified=result["ok"],
    )


def pilot(backend, clients, *, cell):
    if backend not in SERVER or clients not in driver.COUNTS:
        raise ValueError("unsupported SurrealDB document trial")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        works, absent = document.fixture(Path(temp) / "data")
        for plan in document.plans(works, absent, clients):
            with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
                result = trial(Path(work), backend, plan, works, cell)
            yield result
