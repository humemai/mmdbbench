"""The table lane's TPC-C transactions on ArangoDB and served SurrealDB, one private server and one connection per client."""

from contextlib import ExitStack, contextmanager, redirect_stdout
from importlib.metadata import version
from pathlib import Path
from queue import SimpleQueue
import sys
import tempfile

import multi_client_surreal_document as surreal
import multi_client_tpcc as mix
import pilot_limit

driver = mix.driver
BACKENDS = ("arangodb", "surrealdb")
PACKAGES = {"arangodb": ("python-arango", "8.4.0"), "surrealdb": ("surrealdb", surreal.SDK)}
SERVER = {"arangodb": "3.12.15", "surrealdb": surreal.SERVER["surrealdb"]}


def shared_class(base):
    """The lane's engine with one prepared connection per client thread."""
    return type(
        f"Shared{base.__name__}",
        (base,),
        {
            "client_mode": lambda self, writes: "threads",
            "client_thread_copy": lambda self: self.sessions.get_nowait(),
            # The connections close with the trial.
            "client_close": lambda self: None,
        },
    )


def new_engine(backend, cell):
    engine = shared_class(mix.ENGINES[backend])(mem_gb=cell.memory_mib / 1024, durability="bounded")
    engine.schema = mix.tpcc.SCHEMA
    return engine


@contextmanager
def arango_opener(root, cell, create):
    """Yield a context manager that opens one engine on its own connection."""
    base = mix.ENGINES["arangodb"]
    database = sys.modules[base.__module__].DBNAME
    errors = []
    try:
        with driver.arango_database(root, create, errors, cell, database, flags=base.SERVER_FLAGS) as open_db:

            @contextmanager
            def open_engine():
                with open_db() as (cx, db):
                    if db.version() != SERVER["arangodb"]:
                        raise ValueError(f"unexpected ArangoDB version: {db.version()}")
                    engine = new_engine("arangodb", cell)
                    engine.client, engine.db, engine.port, engine.txn = cx, db, 8529, None
                    yield engine

            yield open_engine
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def surreal_opener(root, cell, create):
    """Yield a context manager that opens one engine on its own socket. The SDK connection never reconnects or replays."""
    database = sys.modules[mix.ENGINES["surrealdb"].__module__].DBNAME
    errors = []
    try:
        # This verifies the sync interval in the server log and the shared budget on every start.
        with driver.surreal_sockets(root, errors, cell, database) as socket:

            @contextmanager
            def open_engine():
                with socket() as handle:
                    if handle.version() != SERVER["surrealdb"]:
                        raise ValueError(f"unexpected SurrealDB version: {handle.version()}")
                    engine = new_engine("surrealdb", cell)
                    engine.cx = engine.db = handle
                    engine.txn = None
                    # The lane reads the sync setting from `docker logs`. The server start above verifies it.
                    engine.settings = engine.expected_settings
                    yield engine

            yield open_engine
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


OPENERS = {"arangodb": arango_opener, "surrealdb": surreal_opener}


def load(engine):
    with redirect_stdout(sys.stderr):
        if engine.name == "surrealdb":
            with surreal.setup("table_engine_surrealdb"):
                counts, _ = engine._load_data("/data")
        else:
            counts, _ = engine._load_data("/data")
    return counts


def totals(engine):
    """Every table's row count and the sum of each numeric column, computed by the database. The consistency conditions
    still hold when a restart loses a whole transaction; these totals do not."""
    found = {}
    for table, columns in mix.tpcc.TABLES.items():
        names = [name for name, kind in columns if kind in ("int", "dec", "rate")]
        if engine.name == "surrealdb":
            sums = "".join(f", math::sum({name}) AS {name}" for name in names)
            sql = f"SELECT count() AS n{sums} FROM {table} GROUP ALL"
            rows = engine.cx.query(sql).execute()[-1]
        else:
            sums = "".join(f", {name} = SUM(d.{name})" for name in names)
            rows = engine.aql(f"FOR d IN {table} COLLECT AGGREGATE n = COUNT(1){sums} RETURN {{n, {', '.join(names)}}}")
        row = next(iter(rows), {})
        # Money is a float or a decimal; the order of a sum must not change the comparison.
        found[table] = {name: round(float(row.get(name) or 0), 2) for name in ("n", *names)}
    return found


def verdict(open_engine, pending):
    with open_engine() as observer:
        mix.tpcc.dialect(observer.name).open(observer)
        answer = mix.tpcc.verdict(observer, pending)
        with pilot_limit.limit(query="table totals"):
            return answer, totals(observer)


def pilot(backend, clients, *, cell, warehouses, full, lane_retries=False):
    if backend not in BACKENDS or clients not in driver.COUNTS or warehouses not in (1, 2):
        raise ValueError("invalid document transaction pilot")
    name, pinned = PACKAGES[backend]
    if version(name) != pinned:
        raise ValueError(f"unexpected {name} version: {version(name)}")
    data = Path("/data")
    mix.tpcc.check_data(data, warehouses)
    with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
        root = Path(work)
        with OPENERS[backend](root, cell, True) as open_engine:
            with open_engine() as loader, ExitStack() as stack:
                if load(loader) != mix.load_counts(data):
                    raise ValueError("incorrect load counts")
                # All clients are connected before the first transaction. Each thread takes one connection.
                loader.sessions = SimpleQueue()
                for _ in range(clients):
                    loader.sessions.put(stack.enter_context(open_engine()))
                row = mix.run_mix(loader, warehouses, clients, full, lane_retries)
                if not loader.sessions.empty():
                    raise RuntimeError("unused client connection")
            live, live_totals = verdict(open_engine, row["pending_check"])
        with OPENERS[backend](root, cell, False) as open_engine:
            reopened, reopened_totals = verdict(open_engine, row["pending_check"])
    result = mix.summarize(backend, row, live)
    changed = sorted(t for t in live_totals if live_totals[t] != reopened_totals[t])
    restarted = reopened["answer_ok"] and not changed
    yield {
        **result,
        "mode": "tpcc",
        "ok": result["ok"] and restarted,
        "restart_verified": restarted,
        "tables_changed_by_restart": changed,
        "restart_note": reopened["answer_note"],
        "snapshot": "new connection, then a restarted server",
    }
