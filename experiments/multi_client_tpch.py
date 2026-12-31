"""Concurrent Q15 and Q17 correctness cases on a small, shared SQL fixture (#1138)."""

from contextlib import closing, contextmanager, ExitStack
import csv
from hashlib import sha256
from itertools import batched
import os
from pathlib import Path
import select
import signal
import stat
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent / "table_lanes"))
import table_cells as tc  # noqa: E402
import table_engine_humemdb as hdb  # noqa: E402
import multi_client as driver  # noqa: E402
import time_limits  # noqa: E402

# The statements after table_tpch.load_queries, separated by a NUL. Do not silently
# substitute different parameters or run a different script against these answers.
DIGEST = {
    15: "c69618a5e17f5d48b2903f88ef05aca29caaffef3e28bf9e4365481bb4525c35",
    17: "68170c3f84c31b7a5741edd081caa937137971e6828e87218073480f7449b5a6",
}


def cases(queries, number):
    stmts = queries[number]["stmts"]
    if sha256("\0".join(stmts).encode()).hexdigest() != DIGEST[number]:
        raise ValueError(f"expected the Q{number} validation statements")
    result = {}
    for i in range(4):
        if number == 15:
            # Give each stream its own catalog object, including both references in the SELECT.
            bound = [s.replace("revenue0", f"revenue{i}").replace("1996-01-01", f"{1993 + i}-01-01") for s in stmts]
            sql = tc.tpch.apply_form(bound, "fold-date-arith")
            answer = [[i + 1, f"S{i}", f"A{i}", f"P{i}", 70 * (i + 1)]]
        else:
            sql = [stmts[0].replace("Brand#23", f"Brand#2{i}")]
            answer = [[10 * (i + 1)]]
        result[i] = sql, answer
    return result


SCHEMA = {
    "supplier": "s_suppkey int, s_name text, s_address text, s_phone text",
    "part": "p_partkey int, p_brand text, p_container text",
    "lineitem": "l_partkey int, l_suppkey int, l_extendedprice real, l_discount real, l_quantity int, l_shipdate text",
}


def fixture():
    rows = {name: [] for name in SCHEMA}
    for i in range(4):
        k = i + 1
        rows["supplier"].append((k, f"S{i}", f"A{i}", f"P{i}"))
        rows["part"].append((k, f"Brand#2{i}", "MED BOX"))
        # Only the first item falls below 20% of the part's mean quantity.
        # The higher price on April 1 must be excluded from the January quarter.
        rows["lineitem"].extend(
            [(k, k, 70 * k, 0, 1, f"{1993 + i}-01-01"), (k, k, 700 * k, 0, 19, f"{1993 + i}-04-01")]
        )
    return rows


class Session:
    def __init__(self, engine, number, bindings):
        self.engine, self.number, self.bindings = engine, number, bindings

    def all_rows(self):
        for table in SCHEMA:
            rows = self.engine.query(f"SELECT * FROM {table} ORDER BY 1, 2, 3")
            yield table, [tuple(row) for row in rows]
        if self.engine.query("SELECT name FROM sqlite_master WHERE type='view' AND name LIKE 'revenue%'"):
            raise ValueError("Q15 view leaked")

    def read(self, index):
        statements, answer = self.bindings[index]
        rows = tc.nat.plain_rows(self.engine.script(statements))
        ok, why = tc.check_answer(rows, answer, self.number, answer)
        if not ok:
            raise ValueError(f"Q{self.number} binding {index}: {why}")
        return True


def check_wal(engine):
    if engine.query("PRAGMA journal_mode")[0][0] != "wal" or engine.query("PRAGMA synchronous")[0][0] != 1:
        raise RuntimeError("expected WAL and synchronous=NORMAL")


@contextmanager
def load_guard(limit_s):
    """Bound the entire disposable pilot load, even if a driver holds the GIL."""
    if limit_s is None:
        yield
        return
    import table_driver

    deadline = time.monotonic() + limit_s
    # The pipe closes on completion or driver exit. A pidfd prevents signaling a reused PID.
    parent = table_driver._pidfd_open(os.getpid())
    read, write = os.pipe()
    try:
        child = os.fork()
    except BaseException:
        os.close(read)
        os.close(write)
        os.close(parent)
        raise
    if child == 0:
        os.close(write)
        try:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            events = select.poll()
            events.register(read, select.POLLIN)
            if not events.poll(max(0, deadline - time.monotonic()) * 1000):
                # Container init may exit as soon as the driver is killed.
                # Try its log pipe first without blocking or changing the
                # driver's descriptor flags. Logging must never delay the kill.
                message = f"TPC-H load over cap ({limit_s} s)\n".encode()
                regular = False
                try:
                    mode = os.fstat(2).st_mode
                    regular = stat.S_ISREG(mode)
                    if stat.S_ISFIFO(mode):
                        pipe = os.open("/proc/self/fd/2", os.O_WRONLY | os.O_NONBLOCK)
                        try:
                            os.write(pipe, message)
                        finally:
                            os.close(pipe)
                except OSError:
                    pass
                table_driver._pidfd_send_signal(parent, signal.SIGKILL)
                if regular:
                    os.write(2, message)
        except BaseException:
            os._exit(1)
        os._exit(0)
    os.close(parent)
    os.close(read)
    try:
        yield
        if time.monotonic() >= deadline:
            raise TimeoutError(f"TPC-H load over cap ({limit_s} s)")
    finally:
        os.close(write)
        if os.waitpid(child, 0)[1] and sys.exc_info()[0] is None:
            raise RuntimeError("TPC-H load watchdog failed")


@contextmanager
def http_loader(filename, check, limit_s):
    """Use the load envelope on both sides of the HTTP connection, only during setup."""
    import humemdb

    server = {"time_limit": limit_s} if limit_s is not None else {}
    client = {"timeout": limit_s} if limit_s is not None else {}
    with (
        driver._http_server(filename, check, **server) as (url, token),
        closing(humemdb.connect(url, token=token, **client)) as cx,
    ):
        yield cx


def upload(engine, data, root, counts):
    """Upload the checked fixture via the server API, using the embedded loader's batch size."""
    check_wal(engine)
    for name in tc.tpch.LOAD_ORDER:
        cols = tc.tpch.TABLES[name]
        ddl = ", ".join(f"{col} {engine.TYPES[kind]}" for col, kind in cols)
        engine.exec(f"CREATE TABLE {name} ({ddl})")
        total = 0
        for rows in batched(tc.tpch.read_text_rows(data / f"{name}.tbl", name), hdb.BATCH):
            with tempfile.NamedTemporaryFile(mode="w", dir=root, suffix=".csv", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(col for col, _ in cols)
                writer.writerows(rows)
                f.flush()
                if engine.cx.import_file(f.name, table=name).rows != len(rows):
                    raise ValueError(f"{name}: server import count differs from batch")
            total += len(rows)
        if total != counts[name]:
            raise ValueError(f"{name}: table load count differs from the reference")
    for name, cols, unique in tc.tpch.INDEXES:
        index = tc.tpch.index_name(name, cols, unique)
        engine.exec(f"CREATE {'UNIQUE ' if unique else ''}INDEX {index} ON {name} ({', '.join(cols)})")
    engine.exec("ANALYZE")


@contextmanager
def store(filename, backend, cell, initial, number, bindings, *, suite=None):
    if backend == "postgresql":
        with suite.postgres_store(Path(filename).parent, cell) as connect:
            yield connect
        return
    if backend == "duckdb":
        with suite.duck_store(Path(filename).parent, cell) as connect:
            yield connect
        return
    http = backend == "humemdb_http"
    sqlite = backend == "sqlite"
    if sqlite:
        import sqlean
        import sqlite_pin

        if sqlean.sqlite_version != sqlite_pin.VERSION:
            raise RuntimeError(f"expected SQLite {sqlite_pin.VERSION}")

        def local():
            return sqlean.connect(filename, isolation_level=None, timeout=driver.DEADLINE)
    else:
        import humemdb
        import sqlite_pin

        if humemdb.sqlite_version != sqlite_pin.VERSION:
            raise RuntimeError(f"expected SQLite {sqlite_pin.VERSION}")
        if humemdb.__version__ != hdb.PINNED:
            raise RuntimeError(f"expected HumemDB {hdb.PINNED}")

        def local():
            return time_limits.humemdb_lock_wait(humemdb.connect(filename, durability="relaxed"))

    if suite is None:
        with closing(local()) as db:
            db.execute("PRAGMA journal_mode=WAL").fetchall()
            for name, cols in SCHEMA.items():
                db.execute(f"CREATE TABLE {name} ({cols})")
                placeholders = ",".join("?" for _ in initial[name][0])
                db.executemany(f"INSERT INTO {name} VALUES ({placeholders})", initial[name])

    else:
        engine = tc.engines.SQLiteEngine() if sqlite else hdb.HumemDBEngine()
        filename = str(Path(filename).parent / engine.FILE)
        with load_guard(suite.load_cap_s):
            if http:
                with http_loader(filename, cell.check, suite.load_cap_s) as engine.cx:
                    upload(engine, suite.data, Path(filename).parent, initial)
            elif engine.load(str(suite.data), str(Path(filename).parent))["rows"] != initial:
                raise ValueError("table load counts differ from the reference")

    with ExitStack() as stack:
        if http:
            options = {}
            if suite is not None and suite.row_limit is not None:
                options = {"time_limit": suite.deadline_s, "row_limit": suite.row_limit}
            url, token = stack.enter_context(driver._http_server(filename, cell.check, **options))
        else:
            cell.check(None)

        @contextmanager
        def connect():
            wait = driver.CLIENT_WAIT if suite is None else suite.deadline_s + driver.CLIENT_WAIT - driver.DEADLINE
            cx = humemdb.connect(url, token=token, timeout=wait) if http else local()
            with closing(cx):
                engine = tc.engines.SQLiteEngine() if sqlite else hdb.HumemDBEngine()
                engine.cx = cx
                if sqlite:
                    engine.exec("PRAGMA synchronous=NORMAL")
                if not http:
                    engine.exec(f"PRAGMA busy_timeout={driver.DEADLINE * 1000}")
                check_wal(engine)
                yield (Session(engine, number, bindings) if suite is None else suite.session(engine)), cx

        yield connect


def pilot(backend, clients, *, cell, directory):
    if backend not in ("sqlite", "humemdb", "humemdb_http") or clients not in driver.COUNTS:
        raise ValueError("unsupported deployment or client count")
    queries = tc.tpch.load_queries(directory)
    for number in DIGEST:
        bindings = cases(queries, number)
        initial = fixture()
        streams = [[(i, True)] for i in range(clients)]
        row = checked_trial(backend, cell, initial, streams, number, bindings)
        yield dict(row, backend=backend, mode=f"q{number}")


def checked_trial(backend, cell, initial, streams, number=None, bindings=None, *, suite=None, trace=None):
    row = None
    options = {} if suite is None else {"suite": suite}
    try:
        with (
            tempfile.TemporaryDirectory(dir=getattr(cell, "store_dir", None)) as root,
            store(str(Path(root) / "fixture.db"), backend, cell, initial, number, bindings, **options) as connect,
        ):
            try:
                with cell.cpu_window() as cpu:
                    row = driver.run_trial(
                        connect,
                        "read",
                        initial,
                        streams,
                        initial,
                        trace=trace,
                        deadline_s=suite.deadline_s if suite else None,
                    )
                row["shared_cpu"] = cpu
            except Exception as exc:
                if row is None:
                    raise
                row["errors"].append(f"CPU accounting: {exc}")
                row["ok"] = False
            # The driver skips final snapshots after an error. Check for leaked views even then.
            try:
                with connect() as (session, _):
                    if driver.snapshot(session) != initial:
                        raise ValueError("shared fixture changed")
            except Exception as exc:
                row["errors"].append(f"after trial: {exc}")
                row["ok"] = False
    except Exception as exc:
        if row is None:
            raise
        row["errors"].append(f"cleanup: {exc}")
        row["errors"].extend(getattr(exc, "__notes__", ()))
        row["ok"] = False
    return row
