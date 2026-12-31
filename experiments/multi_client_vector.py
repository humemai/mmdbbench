"""Untimed indexed L2 reads and write visibility on synthetic snapshots."""

import argparse
from contextlib import ExitStack, contextmanager, nullcontext
from functools import partial
from importlib.metadata import version as package_version
import json
from pathlib import Path
from queue import SimpleQueue
import random
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostjob  # noqa: E402
import humemdb_pin  # noqa: E402
import time_limits  # noqa: E402
import multi_client as driver  # noqa: E402
import pilot_limit  # noqa: E402
from vector_lane import changes, containers, engines, scoring, vec1_ext  # noqa: E402

REQUESTS = 16
SEED = 3
# The served engines run only inside shared_pilot.py, which verifies one budget for driver and server.
SERVED = ("pgvector", "qdrant")
# The server, extension, and client versions of the pinned images and packages.
SERVED_VERSIONS = {
    "pgvector": {"server": "19", "extension": "1.0.0", "pgvector": "0.5.1", "psycopg": "3.3.11"},
    "qdrant": {"server": "1.21.0", "qdrant-client": "1.21.0"},
}


def plans(clients):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    rng = np.random.default_rng(SEED)
    base = rng.standard_normal((128, 128), dtype=np.float32)
    queries = rng.standard_normal((max(driver.COUNTS) * REQUESTS, base.shape[1]), dtype=np.float32)
    # Score the original rows exhaustively before any client opens the index.
    truth = []
    for query in queries:
        scores = scoring.exact_scores_matrix("l2", base, query)
        cutoff = np.partition(scores, scoring.K - 1)[scoring.K - 1]
        truth.append(set(np.flatnonzero(scores <= cutoff)))
    streams = []
    for client in range(clients):
        keys = list(range(client * REQUESTS, (client + 1) * REQUESTS))
        random.Random(SEED + client).shuffle(keys)
        streams.append([(key, True) for key in keys])
    return base, queries, truth, streams


def stored_rows(engine):
    """Every stored ID with its float32 bytes, read from the table or collection and not through the vector index."""
    arm = getattr(engine, "arm", None)
    if arm == "pgvector":
        rows = engine.cx.execute("SELECT id, embedding FROM t").fetchall()
        return [(key, value.to_numpy().astype(np.float32).tobytes()) for key, value in rows]
    if arm == "qdrant":
        # One page holds the whole fixture. A next page would mean unexpected points.
        points, more = engine.cl.scroll(engine.COLLECTION, limit=1000, with_vectors=True)
        if more is not None:
            raise ValueError("more points than one page")
        return [(point.id, np.array(point.vector, dtype=np.float32).tobytes()) for point in points]
    if arm not in (None, "humemdb", "sqlite_vec1"):
        import multi_client_vector_native

        return multi_client_vector_native.stored_rows(engine)
    return engine.cx.execute("SELECT id, embedding FROM vec").fetchall()


class Session:
    def __init__(self, engine, rows, queries, truth, hits):
        self.rows = rows
        self.engine = engine
        self.queries = queries
        self.truth = truth
        self.hits = hits

    def all_rows(self):
        yield from stored_rows(self.engine)

    def read(self, key):
        ids = self.engine.search(self.queries[key], scoring.K)
        if len(ids) != scoring.K or len(set(ids)) != scoring.K or any(not 0 <= i < self.rows for i in ids):
            raise ValueError(f"invalid top-{scoring.K} for query {key}: {ids}")
        answer = set(ids)
        hits = len(self.truth[key] & answer)
        # A single swapped response can leave the trial's mean recall above target.
        if any(len(other & answer) > hits for other in self.truth):
            raise ValueError(f"query {key} matched a different query better")
        self.hits[key] = hits
        return True


def build(engine, cfg, base):
    builder = engine(cfg)
    builder.open()
    try:
        builder.load(base)
        builder.build_index()
    finally:
        builder.close()


def store(cfg, base):
    import humemdb

    if humemdb.__version__ != humemdb_pin.VERSION:
        raise RuntimeError(f"expected {humemdb_pin.REQUIREMENT}, got {humemdb.__version__}")
    build(engines.HumemDB, cfg, base)

    @contextmanager
    def connect():
        engine = engines.HumemDB(cfg)
        engine.open(existing=True)
        try:
            engine.cx.execute(f"PRAGMA busy_timeout={driver.DEADLINE * 1000}")
            if engine.cx.execute("PRAGMA busy_timeout").fetchone()[0] != driver.DEADLINE * 1000:
                raise RuntimeError("unexpected busy timeout")
            yield engine
        finally:
            # The lane's close checkpoints the WAL, which requires exclusive access.
            engine.cx.close()

    return connect


def vec1_store(stack, cfg, clients, base):
    import apsw

    if apsw.apswversion() != vec1_ext.APSW_VERSION:
        raise RuntimeError(f"expected apsw {vec1_ext.APSW_VERSION}, got {apsw.apswversion()}")
    build(engines.SqliteVec1, cfg, base)
    # open() sets WAL mode. Concurrent journal setup can fail before the first search.
    # Give each thread its own prepared connection, without locking the queries.
    pool = SimpleQueue()
    for _ in range(clients):
        engine = engines.SqliteVec1(cfg)
        engine.open(existing=True)
        stack.callback(engine.cx.close)
        engine.cx.set_busy_timeout(driver.DEADLINE * 1000)
        pool.put(engine)

    @contextmanager
    def connect():
        yield pool.get_nowait()

    return connect


def setup(backend, stack, cfg, clients, base):
    if backend == "sqlite_vec1":
        return vec1_store(stack, cfg, clients, base), vec1_ext.SQLITE_VERSION, 1.0
    if backend == "humemdb":
        return store(cfg, base), humemdb_pin.VERSION, scoring.TARGET
    raise ValueError(f"unknown vector pilot backend {backend}")


def pilot(clients, backend="humemdb", cache=None):
    base, queries, truth, streams = plans(clients)
    initial = {i: row.tobytes() for i, row in enumerate(base)}
    truth = truth[: clients * REQUESTS]
    hits = [0] * len(truth)
    with tempfile.TemporaryDirectory(dir="/tmp") as temp, ExitStack() as stack:
        cfg = engines.Config(base.shape[1], "l2", 1, mem_gib=1, workdir=cache or temp, path=str(Path(temp) / "vec.db"))
        factory, version, target = setup(backend, stack, cfg, clients, base)

        @contextmanager
        def connect():
            with factory() as engine:
                yield Session(engine, len(base), queries, truth, hits), engine.cx

        result = driver.run_trial(connect, "read", initial, streams, initial)
    recall = sum(hits) / (result["planned"] * scoring.K) if result["ok"] else None
    return {
        "backend": backend,
        "version": version,
        "lane": "vector",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "metric": "l2",
        "seed": SEED,
        "rows": len(base),
        "dimensions": base.shape[1],
        "recall10": recall,
        "recall_target": target,
        **result,
        "ok": result["ok"] and recall >= target,
    }


OPERATIONS = ("add", "replace", "delete")


def verify_index(engine, rows, probes, target, limit=nullcontext):
    """Probe every changed ID from the same committed snapshot, including its old location."""
    keys = np.array(list(rows))
    base = np.stack([np.frombuffer(blob, dtype=np.float32) for blob in rows.values()])
    hits = 0
    for key, query in probes:
        scores = scoring.exact_scores_matrix("l2", base, query)
        cutoff = np.partition(scores, scoring.K - 1)[scoring.K - 1]
        truth = set(keys[scores <= cutoff])
        with limit():
            ids = engine.search(query, scoring.K)
        if len(ids) != scoring.K or len(set(ids)) != scoring.K or not set(ids) <= rows.keys():
            raise ValueError(f"invalid live top-{scoring.K} for {key}: {ids}")
        if rows.get(key) == query.tobytes() and ids[0] != key:
            raise ValueError(f"missing self match for {key}: {ids}")
        if key is not None and key not in truth and ids[0] == key:
            raise ValueError(f"unexpected first neighbor at old location for {key}")
        hits += len(truth.intersection(ids))
    recall = hits / (scoring.K * len(probes))
    if recall < target:
        raise ValueError(f"visibility recall {recall} below {target}")
    return recall


class Writer:
    limits_its_checks = True  # its state check is a scan and one search per probe, each with its own query limit

    def __init__(self, engine, backend, operation, initial, expected, probes, target, recalls, forms=None):
        self.engine = engine
        self.writer = (forms or changes.FORMS)[backend](engine)
        self.writer.prepare()
        self.operation = operation
        self.rows = initial
        self.expected = expected
        self.probes = probes
        self.target = target
        self.recalls = recalls

    def all_rows(self):
        limit = partial(pilot_limit.limit, query="state check")
        recall = verify_index(self.engine, self.rows, self.probes, self.target, limit)
        if self.rows is self.expected:
            self.recalls.append(recall)
        with limit():
            return stored_rows(self.engine)

    def update(self, key, value):
        if self.operation == "delete":
            reply = self.writer.delete(key)
        else:
            reply = getattr(self.writer, self.operation)(key, value)
        # Qdrant can answer a waited write before it is applied, with a status that says so.
        status = getattr(reply, "status", None)
        if status is not None and status != "completed":
            raise TimeoutError(f"the write was not applied: {status}")
        self.rows = self.expected


def changed_plan(clients, operation):
    if operation not in OPERATIONS:
        raise ValueError(operation)
    base, queries, _, _ = plans(clients)
    initial = {i: row.tobytes() for i, row in enumerate(base)}
    expected = initial.copy()
    probes, streams = [], []
    for i in range(clients):
        key = len(base) + i if operation == "add" else i
        if key in initial:
            probes.append((key, base[key]))
        if operation == "delete":
            del expected[key]
        else:
            probes.append((key, queries[i]))
            expected[key] = queries[i].tobytes()
        streams.append([(key, queries[i])])
    # Keep the recall denominator fixed across client counts and operations.
    probes.extend((None, query) for query in queries[len(probes) : REQUESTS])
    return base, initial, expected, probes, streams


def verify_rows(engine, expected, limit=nullcontext):
    with limit():
        rows = stored_rows(engine)
    if len(rows) != len(expected) or dict(rows) != expected:
        raise ValueError("reopened snapshot mismatch")


def verify_reopened(engine, expected, probes, target, limit=nullcontext):
    recall = verify_index(engine, expected, probes, target, limit)
    verify_rows(engine, expected, limit)
    return recall


def visibility(clients, backend, operation, cache=None):
    base, initial, expected, probes, streams = changed_plan(clients, operation)
    recalls = []
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        cfg = engines.Config(base.shape[1], "l2", 1, mem_gib=1, workdir=cache or temp, path=str(Path(temp) / "vec.db"))
        with ExitStack() as stack:
            factory, version, target = setup(backend, stack, cfg, clients, base)

            @contextmanager
            def connect():
                with factory() as engine:
                    yield Writer(engine, backend, operation, initial, expected, probes, target, recalls), engine.cx

            result = driver.run_trial(connect, operation, initial, streams, expected)

        reopened = verified = None
        if result["successful"] == result["planned"]:
            verified = False
            try:
                engine = (engines.SqliteVec1 if backend == "sqlite_vec1" else engines.HumemDB)(cfg)
                engine.open(existing=True)
                try:
                    limit = partial(pilot_limit.limit, query="reopen check", mode=operation, clients=clients)
                    reopened = verify_reopened(engine, expected, probes, target, limit)
                finally:
                    engine.cx.close()
                verified = True
            except Exception as exc:
                result["errors"].append(f"reopen: {exc}")
                result["ok"] = False
    return {
        "backend": backend,
        "version": version,
        "lane": "vector",
        "metric": "l2",
        "seed": SEED,
        "deadline_s": driver.DEADLINE,
        "probes_per_snapshot": len(probes),
        "final_recall10": sorted(recalls),
        "recall_target": target,
        "reopened_recall10": reopened,
        "reopened_verified": verified,
        **result,
    }


def served_config(root):
    return engines.Config(128, "l2", hostjob.cell_cores(), mem_gib=1, workdir=str(root))


def served_versions(backend, server, extension=None):
    packages = ("pgvector", "psycopg") if backend == "pgvector" else ("qdrant-client",)
    got = {"server": server, **{name: package_version(name) for name in packages}}
    if extension is not None:
        got["extension"] = extension
    if got != SERVED_VERSIONS[backend]:
        raise ValueError(f"unexpected {backend} versions: {got}")
    return got


@contextmanager
def pgvector_store(root, cell, errors, base):
    """The lane's server settings, loader, and HNSW index. Load `base` when given, then yield a connection factory."""
    from pgvector.psycopg import register_vector

    cfg = served_config(root)
    command = engines.PgVector(cfg).docker_args()
    flags = tuple(command[command.index("postgres") + 1 :])
    facts = {}
    with driver.postgres_server(root, errors, cell, memory_flags=flags) as open_pg:

        @contextmanager
        def session():
            with open_pg() as (cx, pid):
                engine = engines.PgVector(cfg)
                engine.cx = cx
                register_vector(cx)
                facts["settings"] = engine.verify_durability()
                yield engine, pid

        with open_pg() as (cx, _):
            if base is not None:
                cx.execute("CREATE EXTENSION vector")
            extension = cx.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'").fetchone()[0]
            server = cx.execute("SHOW server_version").fetchone()[0].split()[0].split(".")[0]
            facts["versions"] = served_versions("pgvector", server, extension)
        if base is not None:
            with session() as (loader, _):
                loader.cx.execute("SET statement_timeout = 0")  # the request deadline is not a load limit
                loader.load(base)
                loader.build_index()

        @contextmanager
        def connect():
            import psycopg

            with session() as (engine, pid):
                # The planner would scan a table this small. The pilot checks the index, so rule the scan out.
                engine.cx.execute("SET enable_seqscan = off")
                op = engine.OPS[cfg.metric][1]
                with psycopg.ClientCursor(engine.cx) as cursor:
                    query = f"EXPLAIN SELECT id FROM t ORDER BY embedding {op} %s LIMIT %s"
                    cursor.execute(query, (np.zeros(cfg.dim, dtype=np.float32), scoring.K))
                    plan = " ".join(row[0] for row in cursor.fetchall())
                if "Index Scan using t_embedding_idx" not in plan:
                    raise ValueError(f"the search does not use the HNSW index: {plan}")
                facts["index"] = {
                    "type": "hnsw",
                    "ef_search": engine.cx.execute("SHOW hnsw.ef_search").fetchone()[0],
                    "enable_seqscan": "off",
                }
                yield engine, pid

        yield connect, facts


def tcp_connections(port, tables=("/proc/net/tcp", "/proc/net/tcp6")):
    """Established client sockets to a loopback port of this network namespace. gRPC uses dual-stack sockets."""
    count = 0
    for table in tables:
        if table.endswith("tcp6") and not Path(table).exists():  # a host without IPv6
            continue
        with open(table) as sockets:
            next(sockets)
            count += sum(f[2].endswith(f":{port:04X}") and f[3] == "01" for f in map(str.split, sockets))
    return count


@contextmanager
def qdrant_store(root, cell, errors, base):
    """One private server with the lane's collection and default index settings. Load `base` when given."""
    from qdrant_client import QdrantClient

    cfg = served_config(root)
    facts = {}
    env = {
        "QDRANT__STORAGE__STORAGE_PATH": str(root / "storage"),
        "QDRANT__STORAGE__SNAPSHOTS_PATH": str(root / "snapshots"),
        "QDRANT__SERVICE__HOST": "127.0.0.1",
        "QDRANT__TELEMETRY_DISABLED": "true",
        **time_limits.QDRANT_SERVER_ENV,
    }

    @contextmanager
    def connect(timeout=driver.DEADLINE):
        engine = engines.Qdrant(cfg)
        # One channel with a private subchannel pool gives every client its own TCP connection.
        engine.cl = QdrantClient(
            host="127.0.0.1",
            port=6333,
            grpc_port=6334,
            prefer_grpc=True,
            timeout=timeout,
            pool_size=1,
            grpc_options={"grpc.use_local_subchannel_pool": 1},
        )
        engine.ef = None  # the server's default search breadth
        try:
            yield engine, id(engine.cl)
        finally:
            engine.cl.close()

    with (
        (root / "qdrant.log").open("a+b") as log,
        cell.process(root, ["/qdrant/qdrant"], errors, log=log, extra_env=env) as child,
    ):
        # Startup and load are not requests: they get the lane's own client timeout.
        with connect(600) as (engine, _):
            engines.wait_until(engine.cl.get_collections, "qdrant", seconds=30)
            cell.check(child.pid)
            facts["versions"] = served_versions("qdrant", engine.cl.info().version)
            if base is not None:
                engine.load(base)
                engine.build_index()
            info = engine.cl.get_collection(engine.COLLECTION)
            facts["settings"] = engine.durability_readback()
            facts["index"] = {
                "type": "qdrant default",
                "hnsw_ef": engine.ef,
                # Zero: the collection is under the indexing threshold and every search is exact.
                "indexed_vectors_count": info.indexed_vectors_count,
                "indexing_threshold_kb": info.config.optimizer_config.indexing_threshold,
            }
        yield connect, facts


def served_trial(clients, backend, mode, cell):
    """One trial on a fresh server store. `mode` is `read` or one of the write operations."""
    hits, recalls = [], []
    if mode == "read":
        base, queries, truth, streams = plans(clients)
        initial = expected = {i: row.tobytes() for i, row in enumerate(base)}
        probes = []
        truth = truth[: clients * REQUESTS]
        hits = [0] * len(truth)
    else:
        base, initial, expected, probes, streams = changed_plan(clients, mode)
    target = scoring.TARGET
    # ArcadeDB, SurrealDB and ArangoDB: their stores, the write forms of their lane arm, and their write conflicts.
    native, arm, forms, conflict = None, backend, None, None
    if backend not in SERVED:
        import multi_client_vector_native as native

        arm, forms, conflict = native.ARMS[backend], native.FORMS, native.conflict_of(backend)
    store = native.store(backend) if native else {"pgvector": pgvector_store, "qdrant": qdrant_store}[backend]
    shared = native is not None and backend in native.EMBEDDED
    errors, sockets = [], []

    with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as temp:
        root = Path(temp)
        with store(root, cell, errors, base) as (factory, facts):

            @contextmanager
            def connect():
                with factory() as (engine, ident):
                    if mode == "read":
                        session = Session(engine, len(base), queries, truth, hits)
                    else:
                        session = Writer(engine, arm, mode, initial, expected, probes, target, recalls, forms)
                    if backend == "qdrant":
                        rows = session.all_rows

                        def all_rows():
                            yield from rows()
                            sockets.append(tcp_connections(6334))

                        session.all_rows = all_rows
                    yield session, ident

            trace = []
            with cell.cpu_window() as cpu:
                result = driver.run_trial(
                    connect, mode, initial, streams, expected, shared_handle=shared, trace=trace, conflict=conflict
                )
            result["conflicts"] = sum(t["outcome"] == "conflict" for t in trace)

        reopened = verified = None
        if result["successful"] == result["planned"]:
            verified = False
            try:
                limit = partial(pilot_limit.limit, query="restart check", mode=mode, clients=clients)
                with store(root, cell, errors, None) as (factory, _), factory() as (engine, _):
                    if mode == "read":
                        verify_rows(engine, expected, limit)
                        # Every planned query again, under the same rules as before the restart.
                        again = [0] * len(truth)
                        session = Session(engine, len(base), queries, truth, again)
                        for key in range(len(truth)):
                            with limit():
                                session.read(key)
                        reopened = sum(again) / (len(truth) * scoring.K)
                        if reopened < target:
                            raise ValueError(f"reopened read recall {reopened} below {target}")
                    else:
                        reopened = verify_reopened(engine, expected, probes, target, limit)
                verified = True
            except Exception as exc:
                reopened = None
                result["errors"].append(f"restart: {type(exc).__name__}: {exc}")

    row = {
        "backend": backend,
        "lane": "vector",
        "client_model": "threads sharing one handle" if shared else "one thread per connection",
        "metric": "l2",
        "seed": SEED,
        "rows": len(base),
        "dimensions": base.shape[1],
        "deadline_s": driver.DEADLINE,
        "probes_per_snapshot": len(probes) if probes else None,
        "recall_target": target,
        **facts,
        **result,
        "reopened_recall10": reopened,
        "reopened_verified": verified,
        # A shutdown that timed out or failed was not a clean restart, whatever the data says. An embedded store is only reopened.
        **({} if shared else {"restart_verified": verified is True and not errors}),
        "shared_cpu": cpu,
    }
    if mode == "read":
        row["recall10"] = sum(hits) / (row["planned"] * scoring.K) if row["successful"] == row["planned"] else None
        if row["recall10"] is not None and row["recall10"] < target:
            errors.append(f"read recall {row['recall10']} below {target}")
    else:
        row["final_recall10"] = sorted(recalls)
    if backend == "qdrant":
        row["server_connections"] = max(sockets, default=0)
        # The first count can precede the last client's connection, the maximum cannot miss it once all finished.
        if row["final_snapshots_verified"] == clients and row["server_connections"] < clients:
            errors.append(f"{row['server_connections']} server connections for {clients} clients")
    row["errors"] = [*row["errors"], *errors]
    row["ok"] = not row["errors"] and row["successful"] == row["planned"] and verified is True
    return row


def served_pilot(backend, clients, *, cell=None):
    import multi_client_vector_native

    if backend not in (*SERVED, *multi_client_vector_native.ARMS) or cell is None:
        raise ValueError("a served vector pilot needs shared_pilot.py and its verified budget")
    for mode in ("read", *OPERATIONS):
        yield served_trial(clients, backend, mode, cell)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("humemdb", "sqlite_vec1"), default="humemdb")
    parser.add_argument("--clients", type=int, nargs="+", choices=driver.COUNTS, default=driver.COUNTS)
    parser.add_argument("--changes", action="store_true", help="check disjoint writes instead of static reads")
    args = parser.parse_args()
    containers.install_term_handlers()
    ok = True
    with tempfile.TemporaryDirectory() as cache:
        for count in args.clients:
            for op in OPERATIONS if args.changes else (None,):
                result = visibility(count, args.backend, op, cache) if op else pilot(count, args.backend, cache)
                print(json.dumps(result), flush=True)
                ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
