"""The concurrent TPC-H streams on the deployments that do not take SQL (#1065).

ArangoDB and both SurrealDB deployments get the table lane's own translation of each client's request. Each trial loads a
fresh store with the lane's loader and indexes, and compares every stored row before the streams, after them and after a
clean restart or reopen. No request is sent twice.
"""

from contextlib import contextmanager
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import tempfile

import multi_client as driver
import tpch_streams as streams

tc = streams.tc
EMBEDDED = "surrealdb_embedded"
ARANGO = "arangodb"
SERVER = {EMBEDDED: "surrealdb-4.0.0", "surrealdb": "surrealdb-4.1.5", ARANGO: "3.12.15"}
PACKAGES = {
    EMBEDDED: {"surrealdb": "3.0.0", "surrealdb-embedded": "3.0.0"},
    "surrealdb": {"surrealdb": "3.0.0"},
    ARANGO: {"python-arango": "8.4.0"},
}
DATABASE = "tpch"
CLIENT_MODEL = {
    EMBEDDED: "threads sharing one SDK handle",
    "surrealdb": "one thread per connection",
    ARANGO: "one thread per connection",
}


class Session:
    def __init__(self, engine, suite):
        self.engine, self.suite = engine, suite

    def all_rows(self):
        # The read-only suite checks counts on every connection and the full rows with `digests`.
        for name in tc.tpch.LOAD_ORDER:
            yield name, self.engine.op_aggregates(name, ["*"])[0]

    def read(self, key):
        index, n = key
        stmts, answer = self.suite.bindings[key]
        rows = tc.nat.plain_rows(self.engine.run_stream_query(self.suite.native, index, n, stmts))
        ok, why = tc.check_answer(rows, answer, n, answer)
        if not ok:
            raise ValueError(f"Q{n} binding {index}: {why}")
        return True


def digests(engine):
    """The row count and a hash of every stored row, record key included, for each table."""
    result = {}
    for name in tc.tpch.LOAD_ORDER:
        if engine.name == ARANGO:
            rows = engine.aql(f"FOR d IN {name} RETURN d")
        else:
            rows = engine.cx.query(f"SELECT * FROM {name}").execute()[-1]
        lines = sorted(json.dumps(row, sort_keys=True, default=repr) for row in rows)
        result[name] = [len(lines), sha256("\n".join(lines).encode()).hexdigest()]
    return result


def new_engine(backend, cell):
    return tc.engines.ENGINES[backend](durability="bounded", mem_gb=cell.memory_mib / 1024)


@contextmanager
def store(root, backend, suite, cell, *, create):
    """Open the private store, loading it first with `create`. Yield a connection factory and the verified settings."""
    packages = {name: version(name) for name in PACKAGES[backend]}
    if packages != PACKAGES[backend]:
        raise ValueError(f"unexpected {backend} packages: {packages}")
    settings = {"version": SERVER[backend], "packages": packages}

    def prepare(engine, server):
        if server != SERVER[backend]:
            raise ValueError(f"unexpected {backend} version: {server}")
        if create:
            if backend == ARANGO:
                counts, _ = engine._load_data(str(suite.data))
            else:
                engine.retries = 0
                counts, _ = engine._load_data(str(suite.data))
                settings["load_conflict_retries"] = engine.retries
            if counts != suite.counts:
                raise ValueError("table load counts differ from the reference")

    if backend == EMBEDDED:
        owner = new_engine(backend, cell)

        @contextmanager
        def connect():
            client = owner.client_thread_copy()
            yield Session(client, suite), id(client.cx)

        try:
            owner._open_store(str(Path(root) / owner.DIRNAME))
            if owner.settings() != {"sync": "1s"}:
                raise ValueError(f"unexpected SurrealKV settings: {owner.settings()}")
            prepare(owner, owner.db.version())
            if create:
                cell.check(None)
            yield connect, dict(settings, sync="1s")
        finally:
            # The lane's close() hides a failed close.
            if owner.cx is not None:
                owner.cx.close()
        return

    errors = []
    service = (
        driver.arango_database(Path(root), create, errors, cell, DATABASE)
        if backend == ARANGO
        else driver.surreal_sockets(Path(root), errors, cell, DATABASE)
    )
    try:
        # Both verify the sync setting and the shared budget on every start.
        with service as socket:

            @contextmanager
            def connect():
                with socket() as handle:
                    engine = new_engine(backend, cell)
                    if backend == ARANGO:
                        engine.client, engine.db = handle
                        yield Session(engine, suite), id(engine.client)
                    else:
                        engine.cx = engine.db = handle
                        yield Session(engine, suite), id(handle)

            with connect() as (first, _):
                engine = first.engine
                prepare(engine, engine.db.version())
                if backend == ARANGO:
                    sync = {engine.db.collection(t).properties().get("sync") for t in tc.tpch.LOAD_ORDER}
                    if sync != {False}:
                        raise ValueError(f"unexpected ArangoDB collection sync settings: {sync}")
                    _, engines = driver.kv_modules()
                    settings.update({"waitForSync": False, "rocksdb.sync-interval": engines.ARANGO_SYNC_INTERVAL_MS})
                else:
                    settings["sync"] = "1s"
            yield connect, settings
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


def trial(root, backend, suite, clients, cell):
    plan = [[((i, n), True) for n in streams.NUMBERS] for i in range(clients)]
    trace = []
    row = None
    before = None
    restarted = False
    try:
        with store(root, backend, suite, cell, create=True) as (connect, settings):
            with connect() as (observer, _):
                before = digests(observer.engine)
            if {name: count for name, (count, _) in before.items()} != suite.counts:
                raise ValueError("stored rows differ from the reference counts")
            with cell.cpu_window() as cpu:
                row = driver.run_trial(
                    connect,
                    "read",
                    suite.counts,
                    plan,
                    suite.counts,
                    shared_handle=backend == EMBEDDED,
                    trace=trace,
                    deadline_s=suite.deadline_s,
                )
            row.update(shared_cpu=cpu, settings=settings, observer_verified=None, reopened_verified=None)

            # A new connection, and after a failed request too.
            def unchanged(observer):
                return digests(observer.engine) == before

            row["observer_verified"] = driver.observe(connect, unchanged, row["errors"])
        with store(root, backend, suite, cell, create=False) as (reopen, _):
            row["reopened_verified"] = driver.observe(reopen, unchanged, row["errors"])
        restarted = True  # the second server also stopped cleanly
        if False in (row["observer_verified"], row["reopened_verified"]):
            row["errors"].append("stored rows changed")
        row["ok"] = row["ok"] and not row["errors"]
    except Exception as exc:
        if row is None:
            raise
        row.setdefault("observer_verified", None)
        row.setdefault("reopened_verified", None)
        row["errors"].extend([f"{type(exc).__name__}: {exc}", *getattr(exc, "__notes__", ())])
        row["ok"] = False
    if backend != EMBEDDED:
        row["restart_verified"] = restarted and row["reopened_verified"] is True
    return dict(
        row,
        backend=backend,
        mode="tpch",
        version=SERVER[backend],
        client_model=CLIENT_MODEL[backend],
        bundle=suite.bundle,
        deadline_s=suite.deadline_s,
        state=before,
        queries=streams.report(trace, clients, suite),
    )


def pilot(backend, clients, *, cell, inputs):
    if backend not in SERVER or clients not in driver.COUNTS:
        raise ValueError("unsupported deployment or client count")
    data, answers, draws = inputs
    suite = streams.Suite(data, answers, backend, draws=draws)
    # The stand-in only: the loader and the full row comparison have no SF1 limit here.
    if suite.bundle != streams.BUNDLE:
        raise ValueError("the native table streams use the SF 0.01 stand-in")
    with tempfile.TemporaryDirectory(dir=cell.store_dir) as work:
        yield trial(work, backend, suite, clients, cell)
