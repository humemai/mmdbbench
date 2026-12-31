"""Untimed time-series stand-in checks on a shared store."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from importlib.metadata import version
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402
import sqlite_pin  # noqa: E402

ENGINES = driver.small_pass.registry("time_series")
import table_engines  # noqa: E402
import time_series_cells as cells  # noqa: E402
import time_series_data as data  # noqa: E402

VERSIONS = {"sqlite": sqlite_pin.VERSION, "humemdb": humemdb_pin.VERSION, "duckdb": "2.0.1"}
SURREAL = "surrealdb_embedded"
SERVED = "surrealdb_server"
ARANGO = "arangodb"
SHARED = (SURREAL, *driver.ARCADE_TS)
PROFILES = {"read": "smoke", "append": "micro"}


@dataclass(frozen=True)
class CountCheck:
    sql: str
    before: tuple
    after: tuple

    def run(self, engine):
        (row,) = engine.fetch(self.sql)
        return self.check(row)

    def check(self, row):
        if tuple(row) == self.before:
            return "before"
        if tuple(row) == self.after:
            return "after"
        raise ValueError(f"unexpected counts during append: {tuple(row)}")


@dataclass(frozen=True)
class WindowCheck:
    answers: dict
    committed: bool

    def run(self, engine):
        # Autocommit statements can cross the commit once. An unchanged answer says nothing about when it ran.
        require_new = self.committed
        seen = {}
        for qid, (binding, before, after) in self.answers.items():
            spec = data.QUERIES[qid]
            actual = cells.call(engine, cells.forms_of(engine, qid)[0], qid, binding)
            old = data.equal(actual, before, spec["compare"], spec["key"])
            new = data.equal(actual, after, spec["compare"], spec["key"])
            if not new and (require_new or not old):
                raise ValueError(f"wrong or stale answer for {qid}")
            require_new |= new and not old
            seen[qid] = "same" if old and new else "after" if new else "before"
        return {"committed": self.committed, "answers": seen}


class Session:
    def __init__(self, engine, queries):
        self.engine = engine
        self.queries = queries

    def all_rows(self):
        return self.engine.state_digests().items()

    def read(self, key):
        qid, binding, expected = self.queries[key]
        spec = data.QUERIES[qid]
        form = cells.forms_of(self.engine, qid)[0]
        actual = cells.call(self.engine, form, qid, binding)
        if not data.equal(actual, expected, spec["compare"], spec["key"]):
            raise ValueError(f"wrong answer for {key}")
        return True

    def update(self, key, step):
        if isinstance(step, (CountCheck, WindowCheck)):
            return step.run(self.engine)
        self.engine.append_step(step)
        return "append"


def read_plan(files, profile, clients):
    settings = data.PROFILES[profile]
    params, answers = data.draw_params(files, profile, settings["interval"], log=lambda _: None)
    if data.answers_sha256(answers) != params["answers_sha256"]:
        raise ValueError("answer digest mismatch")
    queries = {}
    for qid in data.QUERY_IDS:
        count = 1 if data.QUERIES[qid]["kind"] == "last" else settings["K"]
        if len(params[qid]) != count:
            raise ValueError(f"wrong binding count for {qid}")
        for i, (binding, answer) in enumerate(zip(params[qid], answers[qid], strict=True)):
            queries[qid, i] = (qid, binding, answer)
    keys = list(queries)
    streams = [[(key, True) for key in keys[i:] + keys[:i]] for i in range(clients)]
    return queries, streams, params["answers_sha256"]


def append_plan(root, manifest, schema, profile, clients):
    settings = data.PROFILES[profile]
    # The untimed check includes the warm steps in the verified plan.
    n = settings["append_warm"] + settings["append_steps"]
    data.make_append(root, manifest, n)
    files = data.files_of(root, "append")
    append_schema, steps = data.read_steps(files)
    if append_schema.to_json() != schema.to_json() or len(steps) != n:
        raise ValueError("append schema or step count mismatch")
    start = data.parse_iso(manifest["generator"]["timestamp_end"])
    interval = data.parse_interval(settings["interval"])
    for i, step in enumerate(steps):
        if step.keys() != schema.m.keys():
            raise ValueError(f"missing measurement in step {i}")
        for name, rows in step.items():
            time_column = schema.columns(name).index("time")
            if len(rows) != settings["scale"] or any(row[time_column] != start + i * interval for row in rows):
                raise ValueError(f"partial or misplaced step {i} for {name}")
    # Disjoint whole steps, with no constraint on the commit order across clients.
    streams = [[(j, steps[j]) for j in range(i, n, clients)] for i in range(clients)]
    return streams, data.table_digests(data.files_of(root) + files)


def ordered_plan(files, streams, expected):
    # One SQL statement gives a single snapshot even when the writer commits between table scans.
    names = sorted(expected)
    sql = "SELECT " + ", ".join(f'(SELECT COUNT(*) FROM "{m}")' for m in names)
    digests = {name: data.TableDigest() for name in names}
    for name, row in data.read_points(files):
        digests[name].add(row)
    ordered = [[] for _ in streams]
    checkpoints = []
    for key, step in sorted(item for stream in streams for item in stream):
        before = tuple(digests[name].n for name in names)
        for name, rows in step.items():
            for row in rows:
                digests[name].add(row)
        counts = CountCheck(sql, before, tuple(digests[name].n for name in names))
        for client, stream in enumerate(ordered):
            stream.append((key, step if client == key % len(ordered) else counts))
        checkpoints.append({name: digest.to_json() for name, digest in digests.items()})
    if checkpoints[-1] != expected:
        raise ValueError("ordered append plan does not match the input files")
    return ordered, checkpoints


def window_plan(root, schema, profile, streams, checkpoints):
    """Move each query's upper bound to include the new timestamp. Derive answers from the input files."""
    series, (start, end) = data.load_cpu(data.files_of(root) + data.files_of(root, "append"))
    fields = [name for name, _ in schema.m["cpu"][1]]
    stride = data.parse_interval(data.PROFILES[profile]["interval"])
    times = list(range(start, end + stride, stride))
    if any(t != times for t, _ in series.values()):
        raise ValueError("missing or duplicate cpu timestamp")

    def prefix(stop):
        return {
            host: (ts[:stop], {name: col[:stop] for name, col in cols.items()}) for host, (ts, cols) in series.items()
        }

    frames = []
    rounds = [[] for _ in streams]
    for i, index in enumerate(range(len(times) - len(checkpoints), len(times))):
        old, new = prefix(index), prefix(index + 1)
        frame = {}
        for qid, spec in data.QUERIES.items():
            (binding,) = data.draw_bindings(qid, 1, len(series), start, times[index], stride, fields)
            if "end" in binding:
                binding["end"] = times[index] + stride
            if "start" in binding:
                binding["start"] = binding["end"] - spec["hours"] * data.HOUR
            frame[qid] = (binding, data.oracle(qid, binding, old, fields), data.oracle(qid, binding, new, fields))
        frames.append(frame)
        for stream, output in zip(streams, rounds, strict=True):
            key, task = stream[i]
            output.append((key, WindowCheck(frame, False) if isinstance(task, CountCheck) else task))
            output.append((key, WindowCheck(frame, True)))
    return rounds, [state for state in checkpoints for _ in range(2)], data.answers_sha256(frames)


class SurrealWindows:
    # A commit between per-host requests could mix snapshots during a window check.
    FORMS = {**ENGINES[SURREAL].FORMS, "lastpoint": ["lastpoint_correlated"]}

    def lastpoint_correlated(self, qid, binding):
        cols = ["hostname", "time", *self.cpu_fields()]
        rows = self.q(
            f"SELECT hostname, (SELECT {', '.join(cols)} FROM cpu WHERE hostname = $parent.hostname "
            "ORDER BY time DESC LIMIT 1)[0] AS latest FROM (SELECT hostname FROM cpu GROUP BY hostname) "
            "ORDER BY hostname"
        )
        return [tuple(row["latest"][c] for c in cols) for row in rows]


class SurrealStore(SurrealWindows, ENGINES[SURREAL]):
    pass


class SurrealServer(SurrealWindows, ENGINES[SERVED]):
    def _retry(self, sql, vars=None):
        # Expose every conflict, including those the single-client lane would retry.
        return self.cx.query(sql, vars).execute()[-1]


class SurrealSession(Session):
    def all_rows(self):
        # The load assigns numeric IDs. Subsequent inserts use generated IDs outside those ranges.
        for name in self.engine.schema.m:
            columns = self.engine.schema.columns(name)
            digest = data.TableDigest()
            for row in self.engine.q(f"SELECT {', '.join(columns)} FROM {name}"):
                digest.add(tuple(row.get(c) for c in columns))
            yield name, digest.to_json()

    def update(self, key, step):
        if isinstance(step, CountCheck):
            counts = ", ".join(f"(SELECT VALUE count() FROM {m} GROUP ALL)[0]" for m in sorted(self.engine.schema.m))
            return step.check(self.engine.q(f"RETURN [{counts}]"))
        return super().update(key, step)


def arcade_settings(owner):
    observed = owner.settings()
    if owner.ARCADEDB_BUILD == "native":
        args = (owner.ai.effective_native_args() or "").split()
    else:
        import jpype

        factory = jpype.JClass("java.lang.management.ManagementFactory")
        args = list(map(str, factory.getRuntimeMXBean().getInputArguments()))
    heap = [
        a
        for a in args
        if a.startswith(("-Xmx", "-Xms", "-XX:MaxHeapSize=", "-XX:InitialHeapSize=", "-XX:MinHeapSize="))
    ]
    if observed["txWalFlush"] != 0 or heap != [f"-Xmx{observed['heap']}"]:
        raise ValueError(f"unexpected ArcadeDB settings: {observed}, heap arguments {heap}")
    return dict(observed, heap_args=heap, version=observed["arcadedb_package"], append_atomic=owner.APPEND_ATOMIC)


@contextmanager
def arcade_sessions(root, backend, schema, queries):
    owner = ENGINES[backend](durability="bounded", mem_gb=2)
    for dep in owner.EXTRA_DEPS:
        package, pin = dep.split("==")
        if version(package) != pin:
            raise ValueError(f"unexpected {package} version")
    lib = owner._lib()

    @contextmanager
    def connect():
        yield Session(owner, queries), id(owner.db)

    @contextmanager
    def opened(create=False):
        opener = lib.create_database if create else lib.open_database
        try:
            owner.db = owner.cx = opener(str(root / "db"), **owner._kw())
            # The JVM wheel restores Python's SIGINT and SIGTERM handlers but leaves SIGHUP with HotSpot.
            if owner.ARCADEDB_BUILD == "jvm" and threading.current_thread() is threading.main_thread():
                handler = signal.getsignal(signal.SIGHUP)
                if callable(handler):
                    signal.signal(signal.SIGHUP, handler)
            settings = arcade_settings(owner)
            if create:
                owner.create_schema(schema, with_indexes=False)
                owner.ingest(data.prepare_batches(data.files_of(root), 10_000))
            yield settings
        finally:
            owner.close()

    @contextmanager
    def reopen():
        with opened() as observed, connect() as connection:
            if observed != settings:
                raise ValueError("ArcadeDB settings changed on reopen")
            yield connection

    with opened(create=True) as settings:
        yield connect, reopen, settings


@contextmanager
def surreal_sessions(root, schema, queries):
    packages = {name: version(name) for name in ("surrealdb", "surrealdb-embedded")}
    if set(packages.values()) != {"3.0.0"}:
        raise ValueError(f"unexpected SurrealDB packages: {packages}")
    owner = SurrealStore(durability="bounded", mem_gb=2)

    @contextmanager
    def connect():
        yield SurrealSession(owner, queries), id(owner.db)

    @contextmanager
    def opened():
        try:
            owner._connect(str(root / owner.DIRNAME))
            if owner.db.version() != "surrealdb-4.0.0" or owner.settings() != {"sync": "1s"}:
                raise ValueError("unexpected SurrealDB engine or sync setting")
            with connect() as session:
                yield session
        finally:
            if owner.db is not None:
                owner.db.close()
                owner.db = owner.cx = None

    with opened():
        owner.create_schema(schema, with_indexes=False)
        owner.ingest(data.prepare_batches(data.files_of(root), 10_000))
        yield (
            connect,
            opened,
            {
                **owner.settings(),
                "version": owner.db.version(),
                "packages": packages,
                "lastpoint": owner.FORMS["lastpoint"][0],
            },
        )


class ArangoSession(Session):
    def update(self, key, step):
        if isinstance(step, CountCheck):
            # One AQL statement gives all measurements the same read snapshot.
            counts = ", ".join(f"LENGTH(FOR d IN `{m}` RETURN 1)" for m in sorted(self.engine.schema.m))
            (row,) = self.engine.aql(f"RETURN [{counts}]")
            return step.check(row)
        return super().update(key, step)


def arango_settings(engine):
    sync = {m: engine.db.collection(m).properties().get("sync") for m in engine.schema.m}
    if not sync or any(v is not False for v in sync.values()):
        raise ValueError(f"unexpected ArangoDB collection sync settings: {sync}")
    # arango_database checks the server interval on every start.
    _, engines = driver.kv_modules()
    return {"waitForSync": False, "rocksdb.sync-interval": engines.ARANGO_SYNC_INTERVAL_MS}


@contextmanager
def served_sessions(root, schema, queries, cell, backend):
    arango = backend == ARANGO
    package, pin = ("python-arango", "8.4.0") if arango else ("surrealdb", "3.0.0")
    sdk = version(package)
    if sdk != pin:
        raise ValueError(f"unexpected {package} version: {sdk}")

    @contextmanager
    def opened(initialize):
        errors = []
        service = (
            driver.arango_database(root, initialize, errors, cell, ENGINES[ARANGO].DBNAME)
            if arango
            else driver.surreal_sockets(root, errors, cell, "timeseries")
        )
        try:
            with service as socket:

                @contextmanager
                def connect():
                    with socket() as handle:
                        cls = ENGINES[ARANGO] if arango else SurrealServer
                        engine = cls(durability="bounded", mem_gb=cell.memory_mib / 1024)
                        engine.schema = schema
                        if arango:
                            engine.client, engine.db = handle
                            yield ArangoSession(engine, queries), id(engine.client)
                        else:
                            engine.cx = engine.db = handle
                            yield SurrealSession(engine, queries), id(handle)

                yield connect
        except BaseException as exc:
            for error in errors:
                exc.add_note(error)
            raise
        if errors:
            raise RuntimeError("; ".join(errors))

    @contextmanager
    def reopen():
        with opened(False) as connect, connect() as verify:
            if arango:
                arango_settings(verify[0].engine)
            yield verify

    with opened(True) as connect:
        with connect() as (loader, _):
            owner = loader.engine
            server = owner.db.version()
            if server != ("3.12.15" if arango else "surrealdb-4.1.4"):
                raise ValueError(f"unexpected {backend} server: {server}")
            owner.create_schema(schema, with_indexes=False)
            owner.ingest(data.prepare_batches(data.files_of(root), 10_000))
            settings = arango_settings(owner) if arango else {"sync": "1s", "lastpoint": owner.FORMS["lastpoint"][0]}
        yield connect, reopen, {"version": server, "packages": {package: sdk}, **settings}


ARCADE_SERVED = driver.ARCADE_TS_SERVER


def verify_arcade_server(engine, db_dir, argv):
    settings = engine.settings()
    # With one CPU HotSpot can report a smaller usable heap. Verify the actual launch option as well.
    heap = [
        a
        for a in argv
        if a.startswith(("-Xmx", "-Xms", "-XX:MaxHeapSize=", "-XX:InitialHeapSize=", "-XX:MinHeapSize="))
    ]
    usable = settings["heap_max_bytes_read_back"]
    if (
        settings["txWalFlush"] != 0
        or heap != ["-Xmx1g"]
        or not usable
        or not 0 < usable <= 2**30
        or (engine.ARCADEDB_BUILD == "native" and usable != 2**30)
    ):
        raise ValueError(f"unexpected ArcadeDB server settings: {settings}, heap arguments {heap}")
    if not db_dir.is_dir() or db_dir.is_symlink():
        raise ValueError("ArcadeDB did not use the private store")
    return dict(
        settings, version=engine.version(), append_atomic=engine.APPEND_ATOMIC, retry_reused=False, heap_args=heap
    )


@contextmanager
def arcade_process(cell, root, cmd, env):
    errors = []
    try:
        # SIGTERM can produce a conventional exit code or signal termination after shutdown hooks.
        with (
            tempfile.TemporaryFile() as log,
            cell.process(root, cmd, errors, log=log, extra_env=env, stop_codes=(0, 143, -15)) as child,
        ):
            yield child
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


@contextmanager
def arcade_http(root, backend, schema, queries, cell):
    import lean_http
    import time
    import time_series_engines as lane

    engine = ENGINES[backend]
    owner = engine(durability="bounded", mem_gb=2)
    if "requests==" + version("requests") not in engine.EXTRA_DEPS:
        raise ValueError("unexpected requests version")

    class Client(lean_http.LeanSession):
        def request(self, method, url, *, timeout=None, **kwargs):
            limit = driver.DEADLINE if timeout is None else min(timeout, driver.DEADLINE)
            return super().request(method, url, timeout=limit, **kwargs)

    url = "http://127.0.0.1:2480"
    home = "/home/arcadedb"
    db_root = root / "databases"
    db_root.mkdir()
    flags = owner.java_opts() + f" -Darcadedb.server.databaseDirectory={db_root}"
    if owner.ARCADEDB_BUILD == "jvm":
        cmd = [home + "/bin/server.sh"]
        env = dict(JAVA_OPTS=flags, ARCADEDB_OPTS_GC="", ARCADEDB_PID=str(root / "db.pid"))
    else:
        cmd = [
            home + "/bin/arcadedb",
            "-Duser.home=" + home,
            "-Dorg.jline.terminal.dumb=true",
            "-Djava.util.logging.config.file=" + home + "/config/arcadedb-log.properties",
            *flags.split(),
        ]
        env = {}

    @contextmanager
    def connect():
        worker = engine(durability="bounded", mem_gb=2)
        worker.url_ = url
        worker.schema = schema
        worker.http = Client(retry_reused=False)
        worker.http.auth = (owner.USER, owner.PASSWORD)
        try:
            yield Session(worker, queries), id(worker.http)
        finally:
            worker.http.close()

    @contextmanager
    def opened(create):
        with arcade_process(cell, root, cmd, env) as child:
            end = time.monotonic() + 60
            with connect() as (session, _):
                e = session.engine
                while child.poll() is None and time.monotonic() < end:
                    try:
                        response = e.http.get(url + "/api/v1/ready", timeout=1)
                        if 200 <= response.status_code < 300:
                            break
                    except OSError:
                        pass
                    time.sleep(0.2)
                else:
                    raise RuntimeError(f"ArcadeDB did not become ready, exit status {child.poll()}")
                cell.check(child.pid)
                if create:
                    e.server_command("create database " + lane.ARCADE_DB)
                    e.create_schema(schema, with_indexes=False)
                    e.ingest(data.prepare_batches(data.files_of(root), 10_000))
                argv = Path(f"/proc/{child.pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
                actual = verify_arcade_server(e, db_root / lane.ARCADE_DB, argv)
            yield actual

    @contextmanager
    def reopen():
        with opened(False) as observed, connect() as check:
            if observed != settings:
                raise RuntimeError(f"settings changed {observed}")
            yield check

    with opened(True) as settings:
        yield connect, reopen, settings


def served_pilot(backend, clients, *, cell, mode):
    if (
        backend not in (SERVED, ARANGO, *ARCADE_SERVED)
        or clients not in driver.COUNTS
        or mode not in (*PROFILES, "ordered", "windows")
    ):
        raise ValueError("unsupported served time-series trial")
    with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
        result = trial(Path(work) / "fixture", backend, mode, clients, cell=cell)
    yield dict(result, restart_verified=result["reopened_verified"])


@contextmanager
def store(root, backend, mode, schema, initial, queries):
    if backend in driver.ARCADE_TS:
        with arcade_sessions(root, backend, schema, queries) as sessions:
            yield sessions
        return
    if backend == SURREAL:
        with surreal_sessions(root, schema, queries) as sessions:
            yield sessions
        return
    engine = ENGINES[backend]
    directory = root / "store"
    directory.mkdir()
    loader = engine(durability="bounded", mem_gb=2) if backend == "duckdb" else engine(durability="bounded")
    try:
        loaded = loader.load(root, directory)
    finally:
        loader.close()
    if loaded["rows"] != {name: table["rows"] for name, table in initial.items()}:
        raise ValueError("wrong load counts")

    if backend == "duckdb":
        with duck_sessions(loader, directory, mode, schema, queries) as sessions:
            yield sessions
        return

    @contextmanager
    def connect():
        client = engine(durability="bounded")
        client.schema = schema
        client.path = str(directory / client.FILE)
        client.BUSY_TIMEOUT_S = driver.DEADLINE
        try:
            client.client_connect(mode != "read")
            settings = client.settings()
            timeout = client.query("PRAGMA busy_timeout")[0][0]
            if (
                settings["journal_mode"] != "WAL"
                or settings["synchronous"] != "NORMAL"
                or timeout != driver.DEADLINE * 1000
                or client.version() != f"{backend} {VERSIONS[backend]}"
            ):
                raise ValueError(f"unexpected {client.version()} settings: {settings}, timeout={timeout}")
            yield Session(client, queries), client.cx
        finally:
            client.close()

    yield connect, connect, {}


@contextmanager
def duck_sessions(owner, directory, mode, schema, queries):
    # The table adapter's client_connect is for read-only processes. Use its
    # per-thread cursors here so all writers share one database and worker pool.
    owner.schema = schema
    if owner.version() != f"duckdb {VERSIONS['duckdb']}":
        raise ValueError(f"unexpected {owner.version()}")

    def start():
        owner.cx = owner.duckdb.connect(
            str(directory / owner.FILE), read_only=mode == "read", config=owner.duckdb_config()
        )

    @contextmanager
    def connect():
        client = owner.client_thread_copy()
        try:
            yield Session(client, queries), client.cx
        finally:
            client.close()

    @contextmanager
    def reopen():
        start()
        try:
            yield Session(owner, queries), owner.cx
        finally:
            owner.close()

    start()
    try:
        settings = owner.settings()
        if settings["threads"] != table_engines.cell_cores():
            raise ValueError(f"unexpected DuckDB settings: {settings}")
        yield connect, reopen, settings
    finally:
        owner.close()


@contextmanager
def timescale_store(root, schema, initial, queries, cell, open_pg):
    engine = ENGINES["timescaledb"]
    setup = {}

    @contextmanager
    def connect(create=False):
        with open_pg() as (cx, pid):
            client = engine(durability="bounded", mem_gb=cell.memory_mib / 1024)
            client.cx = cx
            client.schema = schema
            if create:
                cx.execute("SET statement_timeout = 0")
                client.create_schema(schema, with_indexes=False)
                client.ingest(data.prepare_batches(data.files_of(root), 10_000))
                client.exec("ANALYZE")
                client.exec("CHECKPOINT")
                if client.counts() != {name: table["rows"] for name, table in initial.items()}:
                    raise ValueError("wrong hypertable counts")
            settings = client.settings()
            if any(settings.get(k) != v for k, v in client.expected_settings().items()):
                raise ValueError(f"unexpected TimescaleDB settings: {settings}")
            info = dict(settings, version=client.version(), hypertables=client.hypertables())
            if create:
                setup.update(info)
            elif info != setup:
                raise ValueError("TimescaleDB settings or hypertables changed")
            yield Session(client, queries), pid

    with connect(create=True):
        pass
    yield connect, connect, setup


def timescale_pilot(backend, clients, *, cell, mode):
    """Use a fresh private postmaster per trial. The final snapshot uses a new backend on that server."""
    if backend != "timescaledb" or clients not in driver.COUNTS or mode not in (*PROFILES, "ordered", "windows"):
        raise ValueError("unsupported TimescaleDB trial")
    loader = ENGINES[backend](durability="bounded", mem_gb=cell.memory_mib / 1024)
    errors = []
    result = None
    try:
        with (
            tempfile.TemporaryDirectory(dir="/tmp") as work,
            driver.postgres_server(
                Path(work),
                errors,
                cell,
                memory_flags=(*loader.memory_flags(), "-c", "timescaledb.telemetry_level=off"),
                check_connections=True,
            ) as open_pg,
        ):
            result = trial(Path(work) / "fixture", backend, mode, clients, cell=cell, open_pg=open_pg)
    except BaseException as exc:
        if result is None or not isinstance(exc, Exception):
            for error in errors:
                exc.add_note(error)
            raise
        errors.append(f"cleanup: {type(exc).__name__}: {exc}")
    if errors:
        result["errors"].extend(errors)
        result["ok"] = False
    yield dict(result, snapshot="new connection on the same postmaster", statement_timeout_s=driver.DEADLINE)


def digest_diff(expected, actual):
    """Retain the first failed observation without asking the database to repeat it."""
    return {
        name: {"expected": expected.get(name), "observed": actual.get(name)}
        for name in sorted(expected.keys() | actual.keys())
        if expected.get(name) != actual.get(name)
    }


def trial(root, backend, mode, clients, *, cell=None, open_pg=None):
    if backend in (*driver.ARCADE_TS, *ARCADE_SERVED) and mode not in PROFILES:
        raise ValueError("ArcadeDB time-series appends are not atomic across measurements")
    root.mkdir()
    profile = PROFILES["append" if mode in ("ordered", "windows") else mode]
    settings = data.PROFILES[profile]
    manifest = data.generate(root, settings["scale"], interval=settings["interval"], standin=True)
    files = data.files_of(root)
    schema, _, _ = data.prepare_batches(files, settings["batch_points"])
    initial = manifest["tables"]
    if initial != data.table_digests(files):
        raise ValueError("load digest mismatch")
    checkpoints = None
    if mode == "read":
        queries, streams, answer_hash = read_plan(files, profile, clients)
        expected = initial
    else:
        streams, expected = append_plan(root, manifest, schema, profile, clients)
        queries = answer_hash = None
        if mode in ("ordered", "windows"):
            streams, checkpoints = ordered_plan(files, streams, expected)
        if mode == "windows":
            streams, checkpoints, answer_hash = window_plan(root, schema, profile, streams, checkpoints)

    trace = []
    result = None
    try:
        if backend == "timescaledb":
            sessions = timescale_store(root, schema, initial, queries, cell, open_pg)
        elif backend in ARCADE_SERVED:
            sessions = arcade_http(root, backend, schema, queries, cell)
        elif backend in (SERVED, ARANGO):
            sessions = served_sessions(root, schema, queries, cell, backend)
        else:
            sessions = store(root, backend, mode, schema, initial, queries)
        with sessions as (connect, reopen, settings):
            result = driver.run_trial(
                connect,
                mode,
                initial,
                streams,
                expected,
                shared_handle=backend in SHARED,
                trace=trace,
                checkpoints=checkpoints,
                checkpoint_diff=digest_diff,
            )
    except Exception as exc:
        if result is None:
            raise
        result["errors"].append(f"store close: {type(exc).__name__}: {exc}")
        result["errors"].extend(getattr(exc, "__notes__", ()))
        result["ok"] = False
        reopen = None
    observed = reopened = None
    # A stopped client may have committed only part of its stream. The full plan no longer predicts the state.
    if result["successful"] == result["planned"] and reopen is not None:
        reopened = False
        try:
            with reopen() as (session, _):
                observed = driver.snapshot(session)
                if mode == "windows":
                    streams[0][-1][1].run(session.engine)
        except Exception as exc:
            result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
            result["errors"].extend(getattr(exc, "__notes__", ()))
        else:
            reopened = observed == expected
            if not reopened:
                result["errors"].append("reopened snapshot mismatch")
    result["ok"] = result["ok"] and reopened is True and result["final_snapshots_verified"] == clients
    return {
        "backend": backend,
        "version": settings["version"]
        if backend in ("timescaledb", *SHARED, SERVED, ARANGO, *ARCADE_SERVED)
        else VERSIONS[backend],
        **({"settings": settings} if settings else {}),
        "lane": "time_series",
        "cell": mode,
        "profile": profile,
        "generator_kind": manifest["generator"]["kind"],
        "client_model": {
            **dict.fromkeys(SHARED, "threads sharing one SDK handle"),
            "duckdb": "one cursor per thread",
        }.get(backend, "one thread per connection"),
        "deadline_s": driver.DEADLINE,
        "answers_sha256": answer_hash,
        "initial": initial,
        "expected": expected,
        "observed": observed,
        "reopened_verified": reopened,
        "trace": trace,
        **result,
    }


def pilot(clients, backend="sqlite", *, ordered=False, windows=False):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in (*VERSIONS, *SHARED):
        raise ValueError(f"unknown time-series pilot backend {backend}")
    if ordered and windows:
        raise ValueError("choose one ordered check")
    modes = ("windows",) if windows else ("ordered",) if ordered else PROFILES
    for mode in modes:
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            result = trial(Path(temp) / "data", backend, mode, clients)
        yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=(*VERSIONS, *SHARED), default="sqlite")
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument("--ordered", action="store_true", help="Run only the ordered append and count check.")
    checks.add_argument("--windows", action="store_true", help="Check moving query windows during ordered appends.")
    args = parser.parse_args()
    if args.backend == "arcadedb_embedded":
        return jvm_cli(args)
    return run(args, sys.stdout)


def run(args, output):
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.backend, ordered=args.ordered, windows=args.windows):
            print(json.dumps(result), file=output, flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


def jvm_cli(args):
    # Keep fd 1 redirected through JVM shutdown. AOT cache creation can write after Python exits.
    with os.fdopen(os.dup(1), "w", encoding="utf-8") as results:
        os.dup2(2, 1)
        return run(args, results)


if __name__ == "__main__":
    sys.exit(main())
