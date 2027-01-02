"""Untimed shared-store correctness pilot for #1065. No study results are written."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager, nullcontext
import copy
import json
import os
from pathlib import Path
import random
import re
import secrets
import selectors
import subprocess
import sys
import tempfile
import threading
import time
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parent))
import client_runner  # noqa: E402
import hostjob  # noqa: E402
import small_pass  # noqa: E402
import pilot_limit  # noqa: E402
import time_limits  # noqa: E402

# The kit runs the graph lane four times. Only LSQB and the base graph use the no-GAV arm.
LANES = {
    "table": "table",
    "document": "document",
    "kv": "key_value",
    "lifecycle": "lifecycle",
    "ts": "time_series",
    "text": "text_search",
    "graph": "graph",
    "graph_lsqb": "graph",
    "graph_snb": "graph",
    "graph_snb_bi": "graph",
    "cross_model": "cross_model",
    "vector": "vector",
}
# Existing paths are candidates until exercised. The scope is the concurrent adapter, not
# whether the engine can answer an individual query.
WORKLOADS = {
    "table": [
        ("OLTP", "point_read", "read_modify_write, TPC-C", "other writes"),
        ("OLAP", "", "", "TPC-H"),
    ],
    "document": [
        ("OLTP", "D01", "D04a", "upsert"),
        ("OLAP", "", "", "filter and aggregate"),
    ],
    "kv": [("YCSB", "read, scan", "update, insert, read-modify-write", "")],
    "text": [("search", "aligned T02", "", "concurrent insert and update visibility")],
    "graph": [
        ("OLTP", "", "", "G01-G05 point reads, G10-G14 writes"),
        ("OLAP", "", "", "G06-G09 analytical queries"),
    ],
    "graph_lsqb": [("LSQB", "", "", "Q1-Q9 analytical queries")],
    "graph_snb": [("SNB interactive", "", "", "IC1-IC14, IS1-IS7 and INS1-INS8")],
    "graph_snb_bi": [("SNB BI", "", "", "BI1-BI20 analytical queries")],
    "vector": [("vector", "", "", "search, add, replace and visibility")],
    "ts": [("time series", "", "", "windows and batch appends")],
    "cross_model": [("linked", "", "", "search, traverse, fetch and insert")],
    "lifecycle": [("steady state", "", "", "read, insert, update and delete")],
}
COUNTS = (1, 2, 4)
# The deployments with a cross-model check: `multi_client_cross_model` (HumemDB) and `multi_client_cross_model_native`.
CROSS_MODEL_PILOT = (
    "humemdb",
    "arcadedb_embedded",
    "arcadedb_embedded_native",
    "arcadedb_server",
    "arcadedb_server_native",
    "arangodb",
    "surrealdb_embedded",
    "surrealdb_server",
    "postgresql",
    "composed_qdrant_neo4j_sqlite",
)
TPCC_PILOT = ("sqlite", "humemdb", "duckdb", "surrealdb_embedded")
# Served document databases whose TPC-C check runs in the shared container.
TPCC_SHARED_DOCUMENTS = ("arangodb", "surrealdb")
ARCADE_DOCUMENTS = ("arcadedb_embedded", "arcadedb_embedded_native", "arcadedb_server", "arcadedb_server_native")
DOCUMENT_PILOT = (
    "humemdb",
    "sqlite",
    "surrealdb",
    "surrealdb_embedded",
    "postgresql",
    "mongodb",
    "arangodb",
    *ARCADE_DOCUMENTS,
)
DEADLINE = time_limits.QUERY_LIMIT_S  # one request: server time limits and lock waits
CLIENT_WAIT = time_limits.CLIENT_WAIT_S  # a served client's wait for one reply, above the limit
PILOT = ("sqlite", "humemdb", "humemdb_http", "redis", "postgresql", "surrealdb_embedded")
CONTAINER_KV = ("surrealdb", "arangodb")
ARCADE_KV = ("arcadedb", "arcadedb_jvm")
ARCADE_TS = ("arcadedb_embedded", "arcadedb_embedded_native")
ARCADE_TS_SERVER = ("arcadedb_server", "arcadedb_server_native")
READ_ONLY = {"OLAP", "LSQB", "SNB BI"}
# ArcadeDB without its Graph Analytical View, every build.
ARCADE_NOGAV = (
    "arcadedb_embedded_nogav",
    "arcadedb_embedded_native_nogav",
    "arcadedb_server_nogav",
    "arcadedb_server_native_nogav",
)
# The deployments whose LSQB and SNB reads `multi_client_graph_queries` checks. SNB Interactive has no views-off arm.
GRAPH_QUERIES = (
    "arcadedb_embedded",
    "arcadedb_embedded_native",
    "arcadedb_server",
    "arcadedb_server_native",
    *ARCADE_NOGAV,
    "arangodb",
    "surrealdb_embedded",
    "surrealdb_server",
    "neo4j",
)
# The vector lane's arms whose stores `multi_client_vector_native` opens. The embedded ones share one handle between threads.
VECTOR_EMBEDDED_ARMS = ("arcadedb_jvm", "arcadedb_native", "surrealdb")
VECTOR_NATIVE_ARMS = (*VECTOR_EMBEDDED_ARMS, *ARCADE_TS_SERVER, "surrealdb_server", "arangodb")
# The HumemDB server has no pilot: its concurrent paths are its lane's own cells with 1, 2, and 4 clients (`cell_list` of each lane), and the lifecycle lane
# has none. {(lane, suite): (reads, writes, what those cells leave out)}; the graph suites share the graph lane's cells.
SERVER_CELLS = {
    ("table", "OLTP"): ("point_read", "read_modify_write, TPC-C", "other writes"),
    ("table", "OLAP"): ("TPC-H Q1-Q22", "", ""),
    ("document", "OLTP"): ("D01", "D04a", "other writes"),
    ("document", "OLAP"): ("D08-D19", "", ""),
    ("kv", "YCSB"): ("read, scan", "update, insert, read-modify-write", ""),
    ("ts", "time series"): ("time-series queries", "appends", ""),
    ("text", "search"): ("T01-T08", "", "T09-T11 writes"),
    ("graph", "OLTP"): ("G01-G05", "G10-G14 writes", ""),
    ("graph", "OLAP"): ("G06-G09", "", ""),
    ("graph_lsqb", "LSQB"): ("LSQB Q1-Q9", "", ""),
    ("graph_snb", "SNB interactive"): ("IC1-IC14 and IS1-IS7", "INS1-INS8", ""),
    ("graph_snb_bi", "SNB BI"): ("BI1-BI20", "", ""),
    ("cross_model", "linked"): ("CM01-CM04, CM11 and CM12", "", "CM06-CM10 writes"),
    ("vector", "vector"): ("vector searches", "", "writes between searches"),
}
# The BI requests the read pilots leave out: BI15 writes its weights (HumemDB), or the pinned adapter cannot execute its GDS call (LadybugDB).
BI_EXCLUDED = {"humemdb": ("BI15",), "ladybugdb": ("BI15",)}


def deployment(roster, cls):
    if roster == "vector":
        from vector_lane.engines import ServedEngine

        return "server" if issubclass(cls, ServedEngine) else "embedded"
    return {"in-process": "embedded", "served": "server", "composed": "stack"}[cls.klass]


def client_model(lane, cls):
    if lane == "kv":
        if getattr(cls, "CLIENT_MODE", None) == "threads":
            return "threads, shared handle"
        return "processes, independent sessions"
    engine = cls()
    read = engine.client_mode(False)
    write = engine.client_mode(True)
    if read != write:
        return f"{read} for reads, {write} with separate cursors for writes"
    return "threads, shared handle" if read == "threads" else "processes, independent sessions"


def restriction(lane, backend, candidate):
    if not candidate:
        return "no concurrent workload in this suite"
    if backend in (
        "arcadedb",
        "arcadedb_jvm",
        "arcadedb_embedded",
        "arcadedb_embedded_native",
        "arcadedb_embedded_nogav",
        "arcadedb_embedded_native_nogav",
    ) and (lane, backend) != ("lifecycle", "arcadedb"):  # there the key names the served JVM deployment
        return "one opening process, no separate writer processes"
    if backend == "surrealdb_embedded":
        return "one opening process, shared SDK handle, calls may serialize under the GIL"
    if backend == "duckdb":
        return "one writer process"
    if backend == "ladybugdb":
        return "one shared read-only database, one connection per thread"
    if (lane, backend) in {("lifecycle", "postgresql"), ("ts", "timescaledb")}:
        return "one postmaster, separate sessions on a private socket"
    if backend in ("sqlite", "sqlite_vec1", "humemdb"):
        return "one writer at a time"
    return ""


def matrix():
    for lane, roster in LANES.items():
        registry = small_pass.registry(roster)
        for backend, label in small_pass.ROSTER[roster]:
            if lane == "graph_snb" and backend.endswith("_nogav"):
                continue
            cls = registry[backend]
            for suite, reads, writes, missing in WORKLOADS[lane]:
                analytics = (
                    lane == "table" and suite == "OLAP" and backend in ("sqlite", "humemdb", "duckdb", "postgresql")
                )
                if analytics:
                    reads, missing = "TPC-H Q1-Q22 (stand-in and SF1)", ""
                native = (
                    lane == "table" and suite == "OLAP" and backend in ("arangodb", "surrealdb", "surrealdb_embedded")
                )
                if native:
                    reads, missing = "TPC-H Q1-Q22 (stand-in)", ""
                graph = lane == "graph" and backend in (
                    "humemdb",
                    "ladybugdb",
                    "neo4j",
                    "surrealdb_embedded",
                    "surrealdb_server",
                    "arangodb",
                    *ARCADE_TS,
                    *ARCADE_TS_SERVER,
                    *ARCADE_NOGAV,
                )
                lsqb = lane == "graph_lsqb" and backend in ("humemdb", "ladybugdb")
                vector = lane == "vector" and backend in (
                    "humemdb",
                    "sqlite_vec1",
                    "pgvector",
                    "qdrant",
                    *VECTOR_NATIVE_ARMS,
                )
                if graph and suite == "OLTP":
                    reads, missing = "G01-G05 (micro)", "G10-G14 writes"
                if graph and suite == "OLAP":
                    reads, missing = "G06-G09 (micro)", ""
                if lsqb:
                    reads, missing = "LSQB Q1-Q9 (smoke)", ""
                if vector:
                    # Qdrant builds no graph for a collection this small.
                    # ArangoDB's pilot probes every list of its index.
                    exact = backend in ("qdrant", "arangodb")
                    reads = "exact L2 search (synthetic)" if exact else "indexed L2 search (synthetic)"
                    writes = "disjoint add, replace, delete"
                    missing = "visibility during writes"
                document = lane == "document" and suite == "OLAP" and backend in DOCUMENT_PILOT
                document_oltp = lane == "document" and suite == "OLTP" and backend in DOCUMENT_PILOT
                if document:
                    reads, missing = "D08-D19 (synthetic)", ""
                interactive = lane == "graph_snb" and backend in ("humemdb", "ladybugdb")
                if interactive:
                    reads, missing = "IC1-IC14 and IS1-IS7 (micro)", "INS1-INS8 updates"
                bi = lane == "graph_snb_bi" and backend in BI_EXCLUDED
                if bi:
                    missing = ", ".join(BI_EXCLUDED[backend])
                    reads = f"BI1-BI20 except {missing} (micro)"
                if lane.startswith("graph_") and backend in GRAPH_QUERIES:
                    if lane == "graph_lsqb":
                        lsqb, reads, missing = True, "LSQB Q1-Q9 (smoke)", ""
                    elif lane == "graph_snb":
                        interactive, reads, missing = True, "IC1-IC14 and IS1-IS7 (micro)", "INS1-INS8 updates"
                    else:
                        bi, reads, missing = True, "BI1-BI20 (micro)", ""
                linked = lane == "cross_model" and backend in CROSS_MODEL_PILOT
                if linked:
                    reads = "CM01-CM04, CM11 and CM12 (smoke)"
                    writes = "linked CM06-CM10 (smoke)"
                    missing = ""
                read_pilot = analytics or native or graph or lsqb or vector or document or interactive or bi or linked
                arcade_ts = lane == "ts" and backend in (*ARCADE_TS, *ARCADE_TS_SERVER)
                time_series = lane == "ts" and backend in (
                    *ARCADE_TS,
                    *ARCADE_TS_SERVER,
                    "humemdb",
                    "sqlite",
                    "duckdb",
                    "timescaledb",
                    "surrealdb_embedded",
                    "surrealdb_server",
                    "arangodb",
                )
                if time_series:
                    reads = "time windows on fixed and changing data (stand-in)"
                    writes = "disjoint and ordered append steps"
                    missing = "continuous ingestion without barriers"
                if arcade_ts:
                    reads = "fixed time windows (stand-in)"
                    writes = "disjoint append steps"
                    missing = "non-atomic appends, no cross-table watermark"
                lifecycle = lane == "lifecycle" and backend in (
                    "humemdb",
                    "sqlite",
                    "postgresql",
                    *ARCADE_TS,
                    "arcadedb",
                    "arcadedb_server_native",
                    "arangodb",
                    "surrealdb_embedded",
                    "surrealdb_served",
                )
                if lifecycle:
                    reads = "point reads during changes (smoke)"
                    writes = "rotating and competing inserts, updates and deletes"
                    missing = "continuous writes without barriers"
                candidate = bool(reads or writes)
                # The arm without the view repeats the point reads and runs no writes.
                view_repeat = lane == "graph" and backend.endswith("_nogav") and suite == "OLTP"
                if view_repeat:
                    missing = ""
                text = lane == "text" and backend in (
                    "humemdb",
                    "sqlite",
                    "surrealdb",
                    "surrealdb_embedded",
                    "arangodb",
                    *ARCADE_TS,
                    *ARCADE_TS_SERVER,
                    "elasticsearch",
                )
                # The HumemDB server has no pilot: its concurrent path is its lane's own client cells, which every lane but the lifecycle lane has.
                own_cells = backend == "humemdb_server" and (lane, suite) in SERVER_CELLS
                if own_cells:
                    reads, writes, missing = SERVER_CELLS[(lane, suite)]
                checked = f"{reads}, {writes}" if time_series or vector or linked or lifecycle else "unverified"
                if lane == "kv" and backend in (*PILOT, *CONTAINER_KV, *ARCADE_KV, *ARCADE_TS_SERVER):
                    checked = "read, disjoint update, hot row update"
                elif (lane, suite) == ("table", "OLTP") and backend in TPCC_PILOT:
                    checked = "TPC-C mix (fixture)"
                    if backend == "sqlite":
                        checked = f"point_read, disjoint and hot read_modify_write, {checked}"
                elif (lane, suite, backend) == ("table", "OLTP", "postgresql"):
                    checked = "TPC-C mix (shared PostgreSQL fixture)"
                elif (lane, suite) == ("table", "OLTP") and backend in TPCC_SHARED_DOCUMENTS:
                    checked = "TPC-C mix (shared fixture)"
                elif text:
                    writes = "disjoint T09-T11"
                    missing = "visibility during writes"
                    checked = f"aligned T01-T07 (synthetic), {writes}"
                elif document_oltp:
                    writes, missing = "D04a, D04b, D05, D06 (synthetic)", "same-field races and other writes"
                    checked = "D01, disjoint D04a and D06, disjoint and hot D04b and D05"
                yield {
                    "lane": lane,
                    "suite": suite,
                    "backend": backend,
                    "label": label,
                    "deployment": deployment(roster, cls),
                    "adapter": "path present" if candidate or own_cells else "missing",
                    "concurrent_reads": reads,
                    "concurrent_writes": writes,
                    "missing_concurrent_path": missing,
                    "inapplicable": "writes" if suite in READ_ONLY or view_repeat else "",
                    "client_model": "processes, independent sessions"
                    if own_cells
                    else "threads, shared handle"
                    if (linked and backend.endswith(("_embedded", "_embedded_native")))
                    or ((arcade_ts or document or document_oltp) and backend in ARCADE_TS)
                    or (lifecycle and backend in (*ARCADE_TS, "surrealdb_embedded"))
                    or (text and backend in ARCADE_TS)
                    or (
                        lane in ("graph", "graph_lsqb", "graph_snb", "graph_snb_bi")
                        and backend.startswith("arcadedb_embedded")
                    )
                    or (vector and backend in VECTOR_EMBEDDED_ARMS)
                    or (
                        (document_oltp or graph or text or lane in ("graph_lsqb", "graph_snb", "graph_snb_bi"))
                        and backend == "surrealdb_embedded"
                    )
                    else "processes by default, threads for the pilot, independent sessions"
                    if (lane == "kv" and backend in ARCADE_TS_SERVER) or document_oltp
                    else (
                        {"duckdb": "threads, independent cursors", "surrealdb_embedded": "threads, shared handle"}.get(
                            backend, "threads, independent sessions"
                        )
                    )
                    if read_pilot or time_series or lifecycle
                    else "processes by default, threads for the TPC-C pilot, independent sessions"
                    if (lane, suite) == ("table", "OLTP") and backend in ("postgresql", *TPCC_SHARED_DOCUMENTS)
                    else "processes for T02, threads for synthetic pilots, independent sessions"
                    if text
                    else client_model(lane, cls)
                    if candidate
                    else "unverified",
                    "restriction": "no pilot here: the lane's own cells run it with 1, 2, and 4 clients"
                    if own_cells
                    else restriction(lane, backend, candidate),
                    "pilot": reads if read_pilot and not (vector or linked) else checked,
                }


def coverage():
    """Summarize available operations by suite, without counting local experiments or qualifications."""
    suites = {}
    total = Counter()
    for row in matrix():
        counts = suites.setdefault((row["lane"], row["suite"]), Counter())
        counts["deployments"] += 1
        counts["paths"] += row["adapter"] == "path present"
        counts["pilots"] += row["pilot"] != "unverified"
    lines = [
        "| Lane | Suite | Deployments | Any concurrent path | Pilot |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for (lane, suite), counts in suites.items():
        total.update(counts)
        lines.append(f"| `{lane}` | {suite} | {counts['deployments']} | {counts['paths']} | {counts['pilots']} |")
    lines.append(f"| Total | | {total['deployments']} | {total['paths']} | {total['pilots']} |")
    return "\n".join(lines)


def kv_modules():
    small_pass.registry("key_value")
    import key_value_data as data
    import key_value_engines as engines

    return data, engines


def _http_error(stderr, token):
    return stderr.decode("utf-8", "replace").replace(token, "[redacted]").strip()[-500:]


def _ready_url(stderr, token):
    """Read the pinned server's startup line without waiting forever for a newline."""
    deadline = time.monotonic() + 15
    line = b""
    with selectors.DefaultSelector() as selector:
        selector.register(stderr, selectors.EVENT_READ)
        while b"\n" not in line:
            left = deadline - time.monotonic()
            if left <= 0 or not selector.select(left):
                raise TimeoutError(f"HumemDB did not announce a listening address ({_http_error(line, token)})")
            chunk = os.read(stderr.fileno(), 1)  # leave everything after the startup newline for shutdown diagnostics
            if not chunk:
                raise RuntimeError(f"HumemDB failed to announce a listening address ({_http_error(line, token)})")
            line += chunk
            if len(line) > 8192 and b"\n" not in line:
                raise RuntimeError(f"oversized HumemDB startup line ({_http_error(line, token)})")
        match = re.fullmatch(rb"humemdb serve: .+ on (http://127\.0\.0\.1:[0-9]+)", line.split(b"\n", 1)[0])
        if not match:
            # A traceback may arrive in pieces. Keep its tail and bound both the wait and retained bytes.
            until = time.monotonic() + 0.5
            while (remaining := until - time.monotonic()) > 0 and selector.select(remaining):
                chunk = os.read(stderr.fileno(), 4096)
                if not chunk:
                    break
                line = (line + chunk)[-8192:]
            raise RuntimeError(f"unexpected HumemDB startup line ({_http_error(line, token)})")
    return match[1].decode("ascii")


def _stop_http(server, tl, token, pending):
    try:
        with tl.term_deferred():
            if server.poll() is None:
                server.terminate()
            try:
                _, errors = server.communicate(timeout=10)
            except subprocess.TimeoutExpired as exc:
                server.kill()
                _, errors = server.communicate()
                raise TimeoutError(f"HumemDB shutdown timed out ({_http_error(errors, token)})") from exc
            if server.returncode:
                raise RuntimeError(f"HumemDB exited with code {server.returncode} ({_http_error(errors, token)})")
    except Exception as exc:
        # Never replace an interrupt or the original startup failure with cleanup diagnostics.
        if pending is None:
            raise
        pending.add_note(f"HumemDB cleanup: {exc}")


@contextmanager
def _http_server(filename, check=None, *, time_limit=None, row_limit=None):
    """Start a loopback child with a private token and an OS-assigned port. It inherits the driver's cgroup."""
    token = secrets.token_hex(32)
    env = {k: v for k, v in os.environ.items() if not k.startswith("HUMEMDB_")}
    cmd = [sys.executable, "-I", "-m", "humemdb", "serve", str(filename), "--listen", "127.0.0.1:0"]
    # The server's own limits (30 s for a request, 5 s for a write to wait its turn) are below the query limit.
    cmd.extend(["--time-limit", str(DEADLINE if time_limit is None else time_limit), "--write-wait", str(DEADLINE)])
    if row_limit is not None:
        cmd.extend(["--row-limit", str(row_limit)])
    # A killed driver cannot run cleanup. Check for an earlier exit after installing the parent-death signal.
    parent_check = 'test "$PPID" = "$1" && shift && exec "$@"'
    cmd = ["setpriv", "--pdeathsig", "KILL", "--", "sh", "-c", parent_check, "check-parent", str(os.getpid()), *cmd]
    _, engines = kv_modules()
    with ExitStack() as stack:
        with engines.tl.term_deferred():
            server = stack.enter_context(
                subprocess.Popen(
                    cmd, stderr=subprocess.PIPE, env={**env, "HUMEMDB_TOKEN": token}, start_new_session=True
                )
            )
            # If an interrupt preempts graceful cleanup, kill before Popen.__exit__ waits.
            stack.callback(server.kill)
            stack.push(lambda kind, exc, tb: _stop_http(server, engines.tl, token, exc))
        url = _ready_url(server.stderr, token)
        if check:
            check(server.pid)
        yield url, token
        if server.poll() is not None:
            raise RuntimeError(f"HumemDB exited during the trial (exit {server.returncode})")


@contextmanager
def http_sessions(filename, check=None):
    import humemdb

    _, engines = kv_modules()
    with _http_server(filename, check) as (url, token):

        @contextmanager
        def connect():
            with closing(humemdb.connect(url, token=token, timeout=CLIENT_WAIT)) as cx:
                if (
                    cx.execute("PRAGMA journal_mode").fetchone()[0] != "wal"
                    or cx.execute("PRAGMA synchronous").fetchone()[0] != 1
                ):
                    raise RuntimeError("expected WAL and synchronous=NORMAL")
                yield engines.SQLSession(cx), cx

        yield connect


def _load_sql_store(root, count, backend):
    _, engines = kv_modules()
    (root / "inputs.json").write_text(json.dumps({"recordcount": count}))
    if backend == "humemdb":
        import humemdb
        import humemdb_pin

        if humemdb.__version__ != humemdb_pin.VERSION:
            raise RuntimeError(f"expected {humemdb_pin.REQUIREMENT}, got {humemdb.__version__}")
        engine = engines.KVHumemDB()
    else:
        engine = engines.KVSQLite()
    engine.load(root, root)
    return str(root / engine.FILE)


@contextmanager
def embedded_store(root, count, backend):
    _, engines = kv_modules()
    filename = _load_sql_store(root, count, backend)

    @contextmanager
    def connect():
        session = engines.humemdb_session(filename) if backend == "humemdb" else engines.sqlite_session(filename, False)
        try:
            session.cx.execute(f"PRAGMA busy_timeout={DEADLINE * 1000}")
            if session.cx.execute("PRAGMA busy_timeout").fetchall()[0][0] != DEADLINE * 1000:
                raise RuntimeError("unexpected busy timeout")
            if session.cx.execute("PRAGMA journal_mode").fetchall()[0][0] != "wal":
                raise RuntimeError("expected WAL")
            yield session, session.cx
        finally:
            session.close()

    yield connect


def _surreal_client(engines):
    class Client(engines.SurrealSession):
        # The lane retries transaction conflicts. Here each failed request must be visible.
        def _q(self, sql, vars=None):
            return self.cx.query(sql, vars).execute()[-1]

        def close(self):
            # The context that opened the SDK connection owns it.
            pass

    return Client


@contextmanager
def surreal_store(root, count):
    from surrealdb import Surreal
    import surreal_common

    data, engines = kv_modules()
    Client = _surreal_client(engines)
    url = surreal_common.with_sync(f"surrealkv://{root / 'surrealkv'}", "bounded")
    with Surreal(url) as cx:
        cx.use(engines.SURREAL_NS, engines.SURREAL_DB)
        loader = Client(cx)
        for _, key, values in data.iter_records(count):
            loader.insert(key, dict(zip(data.FIELDS, values)))

        @contextmanager
        def connect():
            yield Client(cx), id(cx)

        yield connect


@contextmanager
def surreal_sockets(root, cleanup_errors, cell, database):
    """Start a private server, verify its sync policy and open independent sockets."""
    from surrealdb import Surreal
    import surreal_common

    _, engines = kv_modules()
    surreal_common._apply_ws_options()

    @contextmanager
    def connect():
        # Use the SDK directly so a lost socket or write conflict cannot trigger a harness retry.
        with Surreal("ws://127.0.0.1:8000/rpc", timeout=CLIENT_WAIT, reconnect=False) as cx:
            cx.signin({"username": "root", "password": "root"})
            cx.use(engines.SURREAL_NS, database)
            yield cx

    path = f"rocksdb:{root / 'db'}?sync={engines.SURREAL_SYNC['bounded']}"
    command = ["/surreal", "start", "--user", "root", "--pass", "root", "--log", "info", "--no-banner", path]
    env = surreal_common.query_memory_env(cell.memory_mib / 1024)
    with tempfile.TemporaryFile() as log, cell.process(root, command, cleanup_errors, log=log, extra_env=env) as server:
        deadline = time.monotonic() + surreal_common.SETUP_TIMEOUT_S
        # Retry only the readiness probe. Every client operation below gets a single attempt.
        while True:
            try:
                with connect():
                    break
            except Exception:
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)
        startup = os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).decode(errors="replace")
        if surreal_common.sync_readback(startup) != ("background syncing on interval", 1000):
            raise RuntimeError("SurrealDB did not confirm the requested RocksDB sync interval")
        cell.check(server.pid)
        yield connect


@contextmanager
def surreal_server(root, count, cleanup_errors, cell):
    data, engines = kv_modules()
    Client = _surreal_client(engines)
    with surreal_sockets(root, cleanup_errors, cell, engines.SURREAL_DB) as socket:

        @contextmanager
        def connect():
            with socket() as cx:
                yield Client(cx), id(cx)

        if count:
            with connect() as (loader, _):
                loader._q("DEFINE TABLE usertable SCHEMALESS")
                for _, key, values in data.iter_records(count):
                    loader.insert(key, dict(zip(data.FIELDS, values)))
        yield connect


def _arango_client(url):
    """Disable both HTTP retries and driver failover, retaining the original timeout category."""
    from arango import ArangoClient
    from arango.http import DefaultHTTPClient
    import requests
    from urllib3.exceptions import TimeoutError as HTTPTimeout

    class HTTP(DefaultHTTPClient):
        def send_request(self, *args, **kwargs):
            try:
                return super().send_request(*args, **kwargs)
            except requests.Timeout as exc:
                raise TimeoutError(str(exc)) from exc
            except requests.ConnectionError as exc:
                # With a zero retry budget, urllib3 can wrap a read timeout in MaxRetryError.
                cause = exc.args[0] if exc.args else None
                if isinstance(getattr(cause, "reason", cause), HTTPTimeout):
                    raise TimeoutError(str(exc)) from exc
                raise

    http = HTTP(request_timeout=CLIENT_WAIT, retry_attempts=0)
    return ArangoClient(hosts=url, http_client=http, request_timeout=CLIENT_WAIT, resolver_max_tries=1)


@contextmanager
def arango_database(root, initialize, cleanup_errors, cell, database, flags=()):
    """Run the pinned server directly with a private data directory per trial. `flags` are further server options."""
    import requests

    _, engines = kv_modules()
    common = engines.arango_common
    cores = hostjob.cell_cores()
    env = common.server_env(cores, cell.memory_mib / 1024)
    auth = dict(username="root", password=engines.ARANGO_PASSWORD)
    url = "http://127.0.0.1:8529"

    @contextmanager
    def connect():
        with closing(_arango_client(url)) as cx:
            yield cx, cx.db(database, **auth, verify=True)

    paths = ["--database.directory", str(root / "db"), "--javascript.app-path", str(root / "apps")]
    if initialize:
        (root / "db").mkdir()
        (root / "apps").mkdir()
        # Use the image's initializer with the same paths as the final process.
        subprocess.run(
            [
                "/usr/sbin/arango-init-database",
                *paths,
                "--server.rest-server",
                "false",
                "--database.init-database",
                "true",
                "--log.level",
                "error",
            ],
            env={**os.environ, **env, "ARANGODB_DEFAULT_ROOT_PASSWORD": engines.ARANGO_PASSWORD},
            stdin=subprocess.DEVNULL,
            stdout=sys.stderr,
            check=True,
            timeout=60,
        )
    command = ["arangod", *paths, "--server.options-api", "admin", *flags, *common.pool_flags(cores)]
    with tempfile.TemporaryFile() as log, cell.process(root, command, cleanup_errors, log=log, extra_env=env) as server:
        deadline = time.monotonic() + 60
        while True:
            try:
                options = requests.get(
                    url + "/_admin/options", auth=("root", engines.ARANGO_PASSWORD), timeout=DEADLINE
                )
                options.raise_for_status()
                break
            except requests.RequestException:
                if server.poll() is not None or time.monotonic() >= deadline:
                    raise
                time.sleep(0.1)
        info = options.json()
        if info.get("options", info).get("rocksdb.sync-interval") != engines.ARANGO_SYNC_INTERVAL_MS:
            raise RuntimeError("unexpected ArangoDB RocksDB sync interval")
        cell.check(server.pid)
        if initialize:
            with closing(_arango_client(url)) as cx:
                cx.db("_system", **auth).create_database(database)
        yield connect


@contextmanager
def arango_server(root, count, cleanup_errors, cell):
    data, engines = kv_modules()
    sync = engines.ARANGO_SYNC["bounded"]
    with arango_database(root, bool(count), cleanup_errors, cell, engines.ARANGO_DB) as open_db:

        @contextmanager
        def connect():
            with open_db() as (cx, db):
                col = db.collection(data.TABLE)
                if col.properties().get("sync") is not sync:
                    raise RuntimeError("unexpected ArangoDB waitForSync")
                yield engines.ArangoSession(cx, db, col), id(cx)

        if count:
            with open_db() as (_, db):
                db.create_collection(data.TABLE, sync=sync)
            with connect() as (loader, _):
                for _, key, values in data.iter_records(count):
                    loader.insert(key, dict(zip(data.FIELDS, values)))
        yield connect


def wait_for_redis(client):
    import redis

    limit = time.monotonic() + DEADLINE
    while True:
        try:
            if client.ping():
                return
        except (redis.ConnectionError, redis.TimeoutError) as exc:
            if time.monotonic() >= limit:
                raise TimeoutError("Redis did not answer PING") from exc
        if time.monotonic() >= limit:
            raise TimeoutError("Redis did not answer PING")
        time.sleep(0.02)


@contextmanager
def private_server(root, command, cleanup_errors):
    _, engines = kv_modules()
    cpu_flags = () if "--cpu-period" in hostjob.JOB_LABEL else ("--cpus=1",)
    container = f"mmdb-client-{uuid.uuid4().hex}"
    args = [
        "docker",
        "run",
        *hostjob.JOB_LABEL,
        *hostjob.memory_flags("256m"),
        *cpu_flags,
        "--detach",
        "--rm",
        "--name",
        container,
        "--pull=never",
        "--network=none",
        f"--user={os.getuid()}:{os.getgid()}",
        "--mount",
        f"type=bind,src={root},dst=/pilot",
        *command,
    ]
    try:
        # The server is no child of this process: the watcher of the query limit removes it when it kills the pilot.
        pilot_limit.on_kill(["docker", "rm", "-f", "-v", container])
        # A terminal interrupt must reach the driver, not kill Docker mid-request.
        with engines.tl.term_deferred():
            subprocess.run(args, check=True, capture_output=True, text=True, start_new_session=True)
        yield
    finally:
        # A server that exited first has already been removed by --rm. Keep the trial record.
        with engines.tl.term_deferred():
            try:
                stopped = subprocess.run(
                    ["docker", "stop", container], capture_output=True, text=True, start_new_session=True
                )
                if stopped.returncode:
                    cleanup_errors.append(f"docker stop {container}: {stopped.stderr.strip()}")
            except OSError as exc:
                cleanup_errors.append(f"docker stop {container}: {exc}")


@contextmanager
def redis_store(root, count, cleanup_errors, cell=None):
    import redis
    from redis.backoff import NoBackoff
    from redis.retry import Retry

    data, engines = kv_modules()
    # A private socket in a new directory. No port, external URL, image pull, or existing database.
    socket = root / "redis.sock"
    directory = root if cell else Path("/pilot")
    options = [
        "--port",
        "0",
        "--unixsocket",
        str(directory / "redis.sock"),
        "--unixsocketperm",
        "600",
        "--dir",
        str(directory),
        "--save",
        "",
        "--appendonly",
        "yes",
        "--appendfsync",
        "everysec",
    ]
    args = ["--entrypoint", "redis-server", engines.KVRedis.IMAGE, *options]
    server = (
        cell.service(root, ["redis-server", *options], cleanup_errors)
        if cell
        else private_server(root, args, cleanup_errors)
    )
    with server as pid:
        with redis.Redis(
            unix_socket_path=str(socket), retry=Retry(NoBackoff(), 0), socket_timeout=1, socket_connect_timeout=1
        ) as probe:
            wait_for_redis(probe)
        if cell:
            cell.check(pid)

        @contextmanager
        def connect():
            with redis.Redis(
                unix_socket_path=str(socket),
                max_connections=1,
                retry=Retry(NoBackoff(), 0),
                socket_timeout=CLIENT_WAIT,
                socket_connect_timeout=DEADLINE,
            ) as client:
                ident = client.client_id()
                yield engines.RedisSession(client), ident
                if client.client_id() != ident:
                    raise RuntimeError("Redis changed the connection")

        with connect() as (loader, _):
            settings = loader.r.config_get("appendonly", "appendfsync")
            if settings != {"appendonly": "yes", "appendfsync": "everysec"}:
                raise RuntimeError(f"unexpected durability settings: {settings}")
            for _, key, values in data.iter_records(count):
                loader.insert(key, dict(zip(data.FIELDS, values)))
            engines.wait_persistence_idle(loader.r)
        yield connect


@contextmanager
def postgres_server(
    root, cleanup_errors, cell=None, *, memory_flags=("-c", "shared_buffers=32MB"), check_connections=False
):
    if check_connections and cell is None:
        raise ValueError("PostgreSQL connection checks require a shared cell")
    approval = threading.Lock()

    import psycopg

    _, engines = kv_modules()
    # The official image uses a temporary cluster on 5432 during initdb.
    # Only the final server listens on this socket. The outer directory remains private.
    sockets = root / "pg"
    sockets.mkdir(mode=0o700, exist_ok=True)  # a restart reuses the data directory
    port = 5433
    engine = engines.KVPostgres
    settings = engine.CLASS_SETTINGS["bounded"]
    args = [
        "--mount",
        f"type=bind,src={sockets},dst=/run/postgresql",
        "--env",
        "PGDATA=/pilot/data",
        "--env",
        "POSTGRES_PASSWORD=bench",
        engine.IMAGE,
    ]
    command = [
        "postgres",
        "-p",
        str(port),
        "-c",
        "listen_addresses=",
        "-c",
        "unix_socket_permissions=0700",
        *memory_flags,
        "-c",
        "lc_messages=C",
        *(flag for key, value in settings.items() for flag in ("-c", f"{key}={value}")),
    ]

    @contextmanager
    def connect():
        with psycopg.connect(
            host=str(sockets),
            port=port,
            dbname="postgres",
            user="postgres",
            autocommit=True,
            connect_timeout=DEADLINE,
            options=f"-c statement_timeout={DEADLINE * 1000}",
        ) as cx:
            if check_connections:
                # One host approval channel. Release it before any queries or client barriers.
                with approval:
                    cell.check(pid, connection=cx.info.backend_pid)
            for name, value in settings.items():
                if cx.execute(f"SHOW {name}").fetchone()[0] != value:
                    raise RuntimeError(f"unexpected PostgreSQL {name}")
            # SHOW rewrites a duration in its largest unit (300 s reads "5min"), so compare the milliseconds.
            query = "SELECT setting::int FROM pg_settings WHERE name = 'statement_timeout'"
            if cx.execute(query).fetchone()[0] != DEADLINE * 1000:
                raise RuntimeError("unexpected PostgreSQL statement_timeout")
            yield cx, cx.info.backend_pid

    if os.getuid() == 0:
        raise RuntimeError("run the private PostgreSQL pilot as a non-root user")
    # libpq also reads three startup settings outside the connection option table.
    names = {opt.envvar.decode() for opt in psycopg.pq.Conninfo.get_defaults() if opt.envvar}
    inherited = sorted((names | {"PGTZ", "PGDATESTYLE", "PGGEQO"}).intersection(os.environ))
    if inherited:
        raise RuntimeError(f"unset {', '.join(inherited)} for the private socket pilot")
    server = (
        cell.service(root, command, cleanup_errors) if cell else private_server(root, [*args, *command], cleanup_errors)
    )
    with server as pid:
        # Wait only for startup. Never retry a workload operation.
        limit = time.monotonic() + 30
        while True:
            try:
                with psycopg.connect(
                    host=str(sockets), port=port, dbname="postgres", user="postgres", connect_timeout=1
                ):
                    break
            except psycopg.OperationalError as exc:
                if time.monotonic() >= limit:
                    raise TimeoutError("PostgreSQL did not accept a local connection") from exc
                time.sleep(0.1)
        if cell and not check_connections:
            cell.check(pid)
        yield connect


@contextmanager
def postgres_store(root, count, cleanup_errors, cell=None):
    data, engines = kv_modules()
    engine = engines.KVPostgres
    with postgres_server(root, cleanup_errors, cell) as open_pg:

        @contextmanager
        def connect():
            with open_pg() as (cx, pid):
                yield engines.PGSession(cx), pid

        with connect() as (loader, _):
            loader.cx.execute(engine.TABLE_DDL)
            for _, key, values in data.iter_records(count):
                loader.insert(key, dict(zip(data.FIELDS, values)))
        yield connect


# Operation and write pattern of each document trial, in order.
DOCUMENT_CASES = (
    ("D01", "read"),
    ("D04a", "disjoint"),
    ("D04b", "disjoint"),
    ("D04b", "hot"),
    ("D05", "disjoint"),
    ("D05", "hot"),
    ("D06", "disjoint"),
)


def snapshot(session):
    # A session whose check sends many queries arms the limit for each of them itself.
    own = getattr(session, "limits_its_checks", False)
    with nullcontext() if own else pilot_limit.limit(query="state check"):
        records = list(session.all_rows())
    rows = dict(records)
    if len(records) != len(rows):
        raise ValueError("duplicate key at checkpoint")
    return rows


def _items(value):
    """The rows that one snapshot entry holds: a digest entry is (row count, hash), a grouped entry is a container."""
    if isinstance(value, tuple) and len(value) == 2 and type(value[0]) is int:
        return value[0]
    return len(value) if isinstance(value, (dict, list, set)) else None


def check_initial(session, initial):
    """Raise when a new connection does not see the loaded data. Its snapshot is released before that."""
    seen = snapshot(session)
    if seen == initial:
        return
    differ = [k for k, v in initial.items() if k in seen and seen[k] != v]
    # One entry can hold many rows, such as every edge of one type: name the sizes of the first that differ.
    sizes = "".join(
        f"; {k!r} has {_items(seen[k])} items for {_items(initial[k])}"
        for k in differ[:3]
        if _items(initial[k]) is not None
    )
    message = (
        f"initial snapshot mismatch: {len(seen)} entries for {len(initial)}, "
        f"{len(initial.keys() - seen.keys())} missing, {len(differ)} different{sizes}"
    )
    del seen
    raise ValueError(message)


def acknowledged(mode, initial, streams, trace, apply):
    """Replay each client's acknowledged prefix. Hot writes must give the same state in any order across clients."""
    rows = copy.deepcopy(initial)
    certain = True
    offsets = [0] * len(streams)
    stopped = set()
    for request in trace:
        client = request["client"]
        if client in stopped:
            raise ValueError("request after a failure")
        key, fields = streams[client][offsets[client]]
        offsets[client] += 1
        if request["key"] != key:
            raise ValueError("request out of order")
        if request["outcome"] not in ("success", "deadline"):
            # A timeout or lost reply can follow a commit. Keep the failed trial without inferring data loss.
            if mode != "read" and request["outcome"] != "conflict":
                certain = False
            stopped.add(client)
        elif mode != "read":
            apply(rows, key, fields)
    return rows if certain else None


def observe(connect, check, errors):
    """Run `check` on a new connection. Keep a failed scan as an error so the check after reopening still runs."""
    try:
        with connect() as (observer, _):
            return check(observer)
    except Exception as exc:
        errors.append(f"observer: {type(exc).__name__}: {exc}")
        return None


def matches(observer, target):
    actual = snapshot(observer)
    return actual == target if target is not None else None


def plans(clients):
    data, _ = kv_modules()
    size = data.PROFILES["micro"]["recordcount"]
    initial = {key: dict(zip(data.FIELDS, values)) for _, key, values in data.iter_records(size)}
    keys = list(initial)
    yield (
        "read",
        initial,
        [[(key, initial[key]) for key in random.Random(data.SEED + i).sample(keys, 16)] for i in range(clients)],
        initial,
    )

    for mode in ("disjoint", "hot"):
        expected = {key: fields.copy() for key, fields in initial.items()}
        streams = []
        for i in range(clients):
            field = data.FIELDS[i]
            stream = []
            for j in range(16):
                key = keys[1 + i * 16 + j] if mode == "disjoint" else keys[0]
                value = data.value(key, field, j + 1)
                stream.append((key, {field: value}))
                expected[key][field] = value
            streams.append(stream)
        yield mode, initial, streams, expected


def run_trial(
    connect,
    mode,
    initial,
    streams,
    expected,
    *,
    shared_handle=False,
    trace=None,
    deadline_s=None,
    checkpoints=None,
    checkpoint_diff=None,
    conflict=None,
):
    """Optional checkpoints require one request per client per round and a common state after it."""
    if checkpoints is not None and any(len(stream) != len(checkpoints) for stream in streams):
        raise ValueError("one request per checkpoint required")
    deadline_s = DEADLINE if deadline_s is None else deadline_s
    clients = len(streams)
    barrier = threading.Barrier(clients, timeout=5 * deadline_s)
    drain_timeout = deadline_s * (1 + max(map(len, streams)))
    planned = sum(map(len, streams))
    checked = []
    identities = set()
    events = []
    errors = []
    outcomes = Counter()
    gate = threading.Lock()

    def worker(index):
        drained = False
        try:
            with connect() as (session, ident):
                with gate:
                    if shared_handle and identities and ident not in identities:
                        raise ValueError("clients expected one shared handle")
                    if not shared_handle and ident in identities:
                        raise ValueError("clients share a connection")
                    identities.add(ident)
                check_initial(session, initial)
                barrier.wait()
                for position, (key, fields) in enumerate(streams[index]):
                    # The gate is never held across a database call.
                    with gate:
                        started = time.monotonic()
                        events.append(1)
                        if trace is not None:
                            request = dict(client=index, key=key, start=len(events))
                            trace.append(request)
                    try:
                        with pilot_limit.limit(deadline_s, mode=mode, clients=clients, client=index, key=key):
                            if mode == "read":
                                if session.read(key) != fields:
                                    raise ValueError(f"wrong read of {key}")
                            else:
                                action = session.update(key, fields)
                                if checkpoints is not None and trace is not None:
                                    request["action"] = action
                        result = "success"
                    except Exception as exc:
                        result = "conflict" if conflict and conflict(exc) else "error"
                        sqlite_name = getattr(exc, "sqlite_errorname", "") or ""
                        # The pinned HumemDB binding has no sqlite_errorname. Match its SQLite diagnostics only.
                        humemdb_busy = (
                            type(exc).__module__ == "humemdb"
                            and type(exc).__name__ == "OperationalError"
                            and str(exc).startswith(
                                (
                                    "SQLite: database is locked",
                                    "SQLite: database table is locked",
                                    "SQLite: database schema is locked",
                                    "SQLite: database is busy",
                                )
                            )
                        )
                        apsw_busy = type(exc).__module__ == "apsw" and type(exc).__name__ in (
                            "BusyError",
                            "LockedError",
                        )
                        if sqlite_name.startswith(("SQLITE_BUSY", "SQLITE_LOCKED")) or humemdb_busy or apsw_busy:
                            result = "busy"
                        pg_timeout = getattr(exc, "sqlstate", None) == "57014" and "statement timeout" in str(exc)
                        http_timeout = type(exc).__module__ == "humemdb" and getattr(exc, "code", None) == "timeout"
                        ws_timeout = (
                            type(exc).__module__ == "surrealdb.errors" and type(exc).__name__ == "TransportTimeoutError"
                        )
                        grpc_timeout = (
                            type(exc).__module__.startswith("grpc")
                            and getattr(exc, "code", None) is not None
                            and exc.code().name == "DEADLINE_EXCEEDED"
                        )
                        mongo_timeout = (
                            type(exc).__module__ == "pymongo.errors" and getattr(exc, "timeout", False) is True
                        )
                        if (
                            pg_timeout
                            or grpc_timeout
                            or http_timeout
                            or ws_timeout
                            or mongo_timeout
                            or isinstance(exc, TimeoutError)
                            or type(exc).__name__ == "TimeoutError"
                        ):
                            result = "timeout"
                        with gate:
                            errors.append(f"client {index}, {key}: {exc}")
                    finally:
                        with gate:
                            elapsed = time.monotonic() - started
                            events.append(-1)
                            if elapsed > deadline_s:
                                outcomes["late"] += 1
                                if result == "success":
                                    result = "deadline"
                            outcomes[result] += 1
                            if trace is not None:
                                request.update(end=len(events), outcome=result, late=elapsed > deadline_s)
                    if result != "success":
                        if checkpoints is not None:
                            # Do not let a failed client meet the others at a different barrier.
                            barrier.abort()
                            return
                        break
                    if checkpoints is not None:
                        barrier.wait()
                        actual = snapshot(session)
                        if actual != checkpoints[position]:
                            if trace is not None and checkpoint_diff is not None:
                                request["checkpoint_mismatch"] = checkpoint_diff(checkpoints[position], actual)
                            raise ValueError(f"snapshot mismatch after round {position}")
                        if trace is not None:
                            request["checkpoint_verified"] = True
                        barrier.wait()
                barrier.wait(timeout=drain_timeout)
                drained = True
                # A failed write may have committed. Only compare with the full plan on success.
                if outcomes["success"] == planned:
                    if snapshot(session) != expected:
                        raise ValueError("final snapshot mismatch")
                    with gate:
                        checked.append(index)
        except Exception as exc:
            if not drained:
                barrier.abort()
            with gate:
                errors.append(f"client {index}: {type(exc).__name__}: {exc}")

    client_runner.import_numpy()  # before the client threads (its docstring)
    with ThreadPoolExecutor(max_workers=clients) as workers:
        list(workers.map(worker, range(clients)))
    active = peak = 0
    for event in events:
        active += event
        peak = max(active, peak)
    attempted = len(events) // 2
    return {
        "final_snapshots_verified": len(checked),
        "mode": mode,
        "clients": clients,
        "connections": len(identities),
        "planned": planned,
        "attempted": attempted,
        "successful": outcomes["success"],
        "failed": attempted - outcomes["success"],
        "unfinished": planned - attempted,
        "busy": outcomes["busy"],
        "timeouts": outcomes["timeout"],
        "late": outcomes["late"],
        "peak_in_flight": peak,
        "errors": errors,
        "ok": not errors and outcomes["success"] == planned,
    }


def pilot(backend, clients, *, cell=None):
    if backend not in PILOT and not (cell and backend in CONTAINER_KV):
        raise ValueError(f"unknown pilot backend {backend}")
    if clients not in COUNTS:
        raise ValueError(f"client count must be one of {COUNTS}")
    for mode, initial, streams, expected in plans(clients):
        cleanup_errors = []
        try:
            parent = cell.store_dir if backend in CONTAINER_KV else None
            with tempfile.TemporaryDirectory(dir=parent or "/tmp") as temp:
                servers = {"redis": redis_store, "postgresql": postgres_store}
                shared = backend == "surrealdb_embedded"
                restart = backend in ("humemdb_http", *CONTAINER_KV)
                if shared:
                    store = surreal_store(Path(temp), len(initial))
                elif restart:
                    if backend == "humemdb_http":
                        filename = _load_sql_store(Path(temp), len(initial), "humemdb")

                    def open_store(load):
                        if backend == "humemdb_http":
                            return http_sessions(filename, cell.check) if cell else http_sessions(filename)
                        opener = arango_server if backend == "arangodb" else surreal_server
                        return opener(Path(temp), len(initial) if load else 0, cleanup_errors, cell)

                    store = open_store(True)
                elif backend in servers:
                    store = servers[backend](Path(temp), len(initial), cleanup_errors, cell)
                else:
                    store = embedded_store(Path(temp), len(initial), backend)
                trial = result = None
                try:
                    with store as connect:
                        if cell and backend not in servers and not restart:
                            cell.check(None)
                        with cell.cpu_window() if cell else nullcontext() as cpu:
                            trial = run_trial(connect, mode, initial, streams, expected, shared_handle=shared)
                        # Only a complete trial can be followed by a shutdown or restart failure.
                        result = trial
                        if cell:
                            result["shared_cpu"] = cpu
                    if restart:
                        result["restart_verified"] = False
                        if result["ok"] and not cleanup_errors:
                            with open_store(False) as reopened, reopened() as (session, _):
                                if snapshot(session) != expected:
                                    name = {"humemdb_http": "HumemDB HTTP", "arangodb": "ArangoDB"}.get(
                                        backend, "SurrealDB"
                                    )
                                    raise ValueError(f"{name} snapshot changed after restart")
                            result["restart_verified"] = not cleanup_errors
                except Exception as exc:
                    if trial is not None and result is None:
                        # A late operation can fail a trial without adding a worker error.
                        exc.add_note(json.dumps({"backend": backend, "trial": trial}))
                    if not restart or result is None:
                        raise
                    # Keep completed operations and any worker errors even if shutdown or restart failed.
                    result["restart_verified"] = False
                    label = {"humemdb_http": "HTTP", "arangodb": "ArangoDB"}.get(backend, "SurrealDB")
                    cleanup_errors.append(f"{label} shutdown or restart: {type(exc).__name__}: {exc}")
                    cleanup_errors.extend(getattr(exc, "__notes__", ()))
        except BaseException as exc:
            if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
                exc.add_note(str(exc.stderr).strip())
            for error in cleanup_errors:
                print(error, file=sys.stderr, flush=True)
            raise
        if cleanup_errors:
            result["errors"].extend(cleanup_errors)
            result["ok"] = False
        model = "threads sharing one SDK handle" if shared else "one thread per connection"
        yield {"backend": backend, "client_model": model, "deadline_s": DEADLINE, **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("matrix", "coverage", *PILOT))
    parser.add_argument("--clients", type=int, choices=COUNTS, nargs="+", default=COUNTS)
    args = parser.parse_args()
    if args.command == "coverage":
        print(coverage())
        return 0
    if args.command == "matrix":
        print(json.dumps(list(matrix()), indent=2))
        return 0
    _, engines = kv_modules()
    engines.tl.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(args.command, count):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
