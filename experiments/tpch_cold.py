"""One untimed single-client check through the table executor and the shared pilot."""

from contextlib import ExitStack, closing
import json
import os
from pathlib import Path
import tempfile
import time

import cell_budget
import memory_peak
import pagecache
import sqlite_pin
import tpch_streams as streams

tc = streams.tc
table = streams.table


class HTTP(table.hdb.HumemDBEngine):
    """Read-only SQL fixture. The engine's transaction API is not available over HTTP."""

    has_txn = False
    TPCC = False
    klass = "served"
    server_in_scope = True

    def __init__(self, check, *, row_limit=None, **kwargs):
        super().__init__(**kwargs)
        self._check = check
        self.row_limit = row_limit
        self.stack = ExitStack()

    def check_budget(self, pid):
        self.server_member = None
        self._check(pid)
        # A scoped driver can read both host PIDs directly. The container pilot
        # instead needs the host relay above to resolve the private namespace.
        if cell_budget.hostjob.DRIVER_SCOPE_ENV in os.environ:
            self.server_member = cell_budget.scoped_pair(pid)["server"]

    def upload_store(self, suite, store):
        import humemdb

        db = Path(store) / self.FILE
        with (
            table.driver._http_server(str(db), self.check_budget) as (url, token),
            closing(humemdb.connect(url, token=token)) as self.cx,
        ):
            table.upload(self, suite.data, db.parent, suite.counts)
            if self.query("PRAGMA wal_checkpoint(TRUNCATE)")[0][0] != 0:
                raise RuntimeError("HTTP checkpoint busy")
        wal = Path(str(db) + "-wal")
        if not db.stat().st_size or (wal.exists() and wal.stat().st_size):
            raise RuntimeError("HTTP load not fully checkpointed")

    def _connect(self, path):
        import humemdb

        self.humemdb = humemdb
        url, token = self.stack.enter_context(
            table.driver._http_server(path, self.check_budget, time_limit=tc.core.CAP_S, row_limit=self.row_limit)
        )
        self.cx = self.stack.enter_context(closing(humemdb.connect(url, token=token, timeout=tc.core.CAP_S)))
        table.check_wal(self)

    def close(self):
        self.stack.close()


class Postgres(tc.engines.PostgresEngine):
    """Run the pinned server beside the client, on loopback inside the private cell."""

    def __init__(self, cell, **kwargs):
        import psycopg

        super().__init__(**kwargs)
        self.psycopg = psycopg
        self.cell = cell
        self.stack = ExitStack()
        self.errors = []

    def start(self, root, *, load):
        # The image's temporary initialization server does not listen on TCP.
        (root / "pg").mkdir(mode=0o700)
        commit = self.CLASS_SETTINGS[self.durability]["synchronous_commit"]
        command = [
            "postgres",
            "-p",
            "5433",
            "-c",
            "listen_addresses=127.0.0.1",
            "-c",
            f"synchronous_commit={commit}",
            *self.memory_flags(),
        ]
        self.server = self.stack.enter_context(self.cell.process(root, command, self.errors))
        deadline = time.monotonic() + 30
        while True:
            try:
                cx = self.psycopg.connect(
                    host="127.0.0.1",
                    port=5433,
                    dbname="postgres",
                    user="postgres",
                    password="bench",
                    autocommit=True,
                    connect_timeout=2,
                )
                break
            except self.psycopg.OperationalError:
                if self.server.poll() is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)
        with closing(cx):
            if load:
                cx.execute(f"CREATE DATABASE {self.DBNAME}")
        self.port = 5433
        self.client_connect(writes=load)
        self.stack.callback(self.client_close)

    def settings_ok(self):
        result = super().settings_ok()
        # PostgreSQL forks a backend for the query connection. Check it as
        # well as the postmaster after setup, before COPY or the first query.
        self.cell.check(self.server.pid, connection=self.cx.info.backend_pid)
        return result

    def upload_store(self, suite, store):
        if suite.data != Path("/data"):
            raise ValueError("the PostgreSQL loader requires the verified /data mount")
        try:
            self.start(store, load=True)
            if not self.settings_ok()[0]:
                raise ValueError("unexpected PostgreSQL loader settings")
            if self.load_tables(self.cx) != suite.counts:
                raise ValueError("table load counts differ from the reference")
        finally:
            self.close()

    def open(self, store, run_dir, writable):
        # PostgreSQL writes on startup and Q15 also creates and drops a view.
        pagecache.copytree(str(Path(store) / "data"), str(Path(run_dir) / "data"))
        self.start(Path(run_dir), load=False)

    def run_stats(self):
        return {}  # No separate server container to add to the shared meter.

    def close(self):
        self.stack.close()
        if self.errors:
            raise RuntimeError("; ".join(self.errors))


def engine_for(backend, cell, *, row_limit=None):
    options = dict(mem_gb=cell.memory_mib / 1024, durability="bounded")
    if backend == "postgresql":
        return Postgres(cell, **options)
    if backend == "duckdb":
        import duckdb

        if duckdb.__version__ != streams.VERSION:
            raise ValueError("unexpected DuckDB version")
        return tc.engines.DuckDBEngine(**options)
    if backend == "sqlite":
        import sqlean

        if sqlean.sqlite_version != sqlite_pin.VERSION:
            raise ValueError("unexpected SQLite version")
        return tc.engines.SQLiteEngine(**options)
    import humemdb

    if humemdb.sqlite_version != sqlite_pin.VERSION or humemdb.__version__ != table.hdb.PINNED:
        raise ValueError("unexpected HumemDB or SQLite version")
    if backend == "humemdb_http":
        return HTTP(cell.check, row_limit=row_limit, **options)
    if backend == "humemdb":
        return table.hdb.HumemDBEngine(**options)
    raise ValueError("unsupported cold query deployment")


def passed(row):
    return (
        row.get("outcome") in ("answered", "rewrite")
        and all(row.get(field) for field in ("valid", "answer_ok", "answer_cold_ok", "settings_ok"))
        and "close_error" not in row
        and row.get("cache_drop_outcome") == "dropped"
        and row.get("cache_drop_pages_after") == 0
        and row.get("cache_drop_restart_done") is True
        and row.get("cpu_source") == "shared_cgroup"
        and row.get("mem_source") == "cgroup"
        and row.get("cpu_window_s") is not None
        and row.get("mem_owned_mib") is not None
        and row.get("store_allocated_bytes", 0) > 0
    )


def watchdog(backend, number, bundle, row_limit=None, *, shm_bytes=None):
    def emit(row, hard=False):
        if hard:
            # The table watchdog runs on a timer thread. Stop this disposable driver, not just the timer.
            report = {key: row[key] for key in ("outcome", "cap_s", "error") if key in row}
            if row_limit is not None:
                report["http_row_limit"] = row_limit
            failure = dict(
                backend=backend, clients=1, mode="tpch_cold", query=number, bundle=bundle, ok=False, report=report
            )
            if shm_bytes is not None:
                failure["shm_bytes"] = shm_bytes
            try:
                print(json.dumps(failure), flush=True)
            finally:
                os._exit(124)

    return emit


def pilot(backend, clients, *, cell, inputs, number, shm_bytes=None):
    if clients != 1 or cell.store_dir is None or number not in streams.NUMBERS:
        raise ValueError("expected one client, a private store, and a query from 1 to 22")
    suite = streams.Suite(*inputs, backend, cold=True)
    row_limit = suite.row_limit if backend == "humemdb_http" else None
    group = memory_peak._cgroup_of("self", "/proc")
    if not group:
        raise RuntimeError("missing driver cgroup")
    name = f"q{number:02d}"
    desc = next(c for c in tc.cell_list([backend], "tpch_small") if c["workload"] == name)
    with tempfile.TemporaryDirectory(dir=cell.store_dir) as root:
        work = Path(root)
        store, run = work / "loaded", work / "query"
        store.mkdir()
        run.mkdir()
        loader = engine_for(backend, cell)
        if backend in ("humemdb_http", "postgresql"):
            loader.upload_store(suite, store)
        else:
            cell.check(None)
            if loader.load(str(suite.data), str(store))["rows"] != suite.counts:
                raise ValueError("table load counts differ from the reference")
        _, answers = suite.bindings[0, number]
        (work / f"q{number}.json").write_text(json.dumps(answers))
        row = tc.execute(
            desc,
            engine_for(backend, cell, row_limit=row_limit),
            str(store),
            str(run),
            {name: {"form": suite.forms[number]}},
            {number: {"stmts": suite.first_queries[number - 1]}},
            None,
            None,
            str(work),
            ",".join(map(str, sorted(os.sched_getaffinity(0)))),
            watchdog(backend, number, suite.bundle, row_limit, shm_bytes=shm_bytes),
            shared_group=group,
        )
        row["store_allocated_bytes"] = sum(f.stat().st_blocks * 512 for f in run.rglob("*") if f.is_file())
        # Keep correctness and accounting evidence, without producing a score or a latency row.
        fields = (
            "outcome",
            "valid",
            "answer_ok",
            "answer_note",
            "answer_cold_ok",
            "digest_stable",
            "settings_ok",
            "store_allocated_bytes",
            "error",
            "close_error",
            "invalid_reason",
        )
        report = {k: v for k, v in row.items() if k in fields or k.startswith(("cache_drop_", "mem_", "cpu_"))}
        report.pop("cpu_s", None)  # process lifetime, not the shared CPU window
        report.pop("cpu_ms_per_op", None)
        if row_limit is not None:
            report["http_row_limit"] = row_limit
    yield dict(
        backend=backend, clients=1, mode="tpch_cold", query=number, bundle=suite.bundle, ok=passed(row), report=report
    )
