"""Untimed correctness pilots with a single verified Docker allowance for driver and database."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import signal
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import distribution

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cell_budget  # noqa: E402
import hostjob  # noqa: E402
import memory_peak  # noqa: E402
import multi_client  # noqa: E402
import one_container  # noqa: E402
from one_container import bind  # noqa: E402
import pagecache  # noqa: E402

BASE = "python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016"
# The served ArcadeDB arms without the Graph Analytical View: the deployments of the two above, which only `--graph` runs.
GRAPH_ARCADE_SERVER_NOGAV = ("arcadedb_server_nogav", "arcadedb_server_native_nogav")
ARCADE_TS = (*multi_client.ARCADE_TS_SERVER, *GRAPH_ARCADE_SERVER_NOGAV)
TIME_SERIES = ("timescaledb", "surrealdb_server", *multi_client.ARCADE_TS_SERVER)
# Server images that need the Python base image's glibc loader.
MUSL_IMAGES = ("arangodb", "timescaledb", *ARCADE_TS)
COMPOSED = "composed_qdrant_neo4j_sqlite"
VECTOR = ("pgvector", "qdrant")
# The databases whose vector pilot needs `--vector`: the others of the same names run other checks without it.
VECTOR_NATIVE = (
    "arcadedb_embedded",
    "arcadedb_embedded_native",
    *multi_client.ARCADE_TS_SERVER,
    "surrealdb_embedded",
    "surrealdb_server",
    "arangodb",
)
VECTOR_MODES = ("read", "add", "replace", "delete")
RESTART = (*multi_client.CONTAINER_KV, "surrealdb_server", "neo4j", *ARCADE_TS, *VECTOR, "elasticsearch")
TEXT_PILOTS = (
    "surrealdb",
    "surrealdb_embedded",
    "arangodb",
    "arcadedb_embedded",
    "arcadedb_embedded_native",
    *ARCADE_TS,
    "elasticsearch",
)
SERVED = {
    "redis",
    "postgresql",
    "humemdb_http",
    COMPOSED,
    "neo4j",
    "mongodb",
    *TIME_SERIES,
    *GRAPH_ARCADE_SERVER_NOGAV,
    *multi_client.CONTAINER_KV,
    *VECTOR,
    "elasticsearch",
}
# The document pilots that start the lane's server in the shared container and restart it. SurrealDB server is in RESTART.
DOCUMENT_SERVERS = ("postgresql", "mongodb")
ARCADE_DOCUMENTS = ("arcadedb_embedded", "arcadedb_embedded_native")
# The document pilots that `multi_client_document_native` runs.
DOCUMENT_NATIVE = ("arangodb", *ARCADE_DOCUMENTS, *ARCADE_TS)
DOCUMENT_PILOTS = ("surrealdb", "surrealdb_embedded", *DOCUMENT_SERVERS, *DOCUMENT_NATIVE)
MEMORY_MIB = 2048
# The names of the graph lane's embedded ArcadeDB arms, which only `--graph-suite` runs.
GRAPH_ARCADE_EMBEDDED = (
    "arcadedb_embedded",
    "arcadedb_embedded_native",
    "arcadedb_embedded_nogav",
    "arcadedb_embedded_native_nogav",
)


class Cell:
    """Inside Docker. The host must approve the actual processes before a trial can proceed."""

    memory_mib = MEMORY_MIB
    cpu_window = staticmethod(memory_peak.shared_cpu_window)
    store_dir = None

    @staticmethod
    def check(server, *, connection=None):
        request = {"driver": os.getpid(), "server": server}
        if connection is not None:
            request["connection"] = connection
        print(json.dumps(request), flush=True)
        if sys.stdin.readline() != "ok\n":
            raise RuntimeError("no budget verification from the host")

    @staticmethod
    @contextmanager
    def service(root, command, errors):
        with Cell.process(root, command, errors) as child:
            yield child.pid

    @staticmethod
    @contextmanager
    def process(root, command, errors, *, log=None, extra_env=None, stop_codes=(0,), stop_s=10):
        pg = command[0] == "postgres"
        env = os.environ.copy()
        env.update(extra_env or {})
        if pg:
            env.update(PGDATA=str(root / "data"), POSTGRES_PASSWORD="bench", PGHOST=str(root / "pg"))
            # The official entry point initializes a temporary cluster before exec'ing postgres.
            command = ["docker-entrypoint.sh", *command, "-c", f"unix_socket_directories={root}/pg,/var/run/postgresql"]
        with subprocess.Popen(
            command,
            env=env,
            cwd=root,
            stdin=subprocess.DEVNULL,
            stdout=log if log is not None else sys.stderr,
            stderr=log,
        ) as child:
            try:
                yield child
                if child.poll() is not None:
                    errors.append(f"server exited during trial ({child.returncode})")
            finally:
                if child.poll() is None:
                    child.send_signal(signal.SIGINT if pg else signal.SIGTERM)
                    try:
                        child.wait(timeout=stop_s)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        errors.append("shutdown timed out")
                if child.wait() not in stop_codes:
                    errors.append(f"server exit {child.returncode}")
                if log is not None and (errors or sys.exc_info()[0] is not None):
                    end = os.fstat(log.fileno()).st_size
                    print(os.pread(log.fileno(), 2048, max(0, end - 2048)).decode(errors="replace"), file=sys.stderr)


def store_mounted(mountinfo="/proc/self/mountinfo"):
    # A bind mount can have the same device as the container root.
    with open(mountinfo) as mounts:
        return any(line.split()[4] == "/store" for line in mounts)


def _lifecycle_deployment(args):
    """The lifecycle module for a database other than PostgreSQL, else None."""
    if not getattr(args, "lifecycle", None) or args.backend == "postgresql":
        return None
    import multi_client_lifecycle_deployments

    return multi_client_lifecycle_deployments


def is_vector(args):
    return args.backend in VECTOR or getattr(args, "vector", False)


def fresh_store(args):
    """Whether every trial has its own store. A failed one still needs its budget checks, and the others still run."""
    arcade_kv = not getattr(args, "time_series", None) and args.backend in (*multi_client.ARCADE_KV, *ARCADE_TS)
    return bool(
        arcade_kv
        or getattr(args, "cross_model", None)
        or _lifecycle_deployment(args)
        or is_vector(args)
        or getattr(args, "document", False)
        or getattr(args, "graph", False)
        or getattr(args, "text", False)
        or getattr(args, "native_draws", None)
    )


def inside(args):
    os.nice(15)
    cell = Cell()
    if getattr(args, "bind_store", False):
        root = Path("/store")
        info = root.stat()
        if not store_mounted() or info.st_uid != os.getuid() or info.st_mode & 0o077 or any(root.iterdir()):
            raise RuntimeError("expected a fresh private store mount")
        pagecache.check_placement(root)
        cell.store_dir = root
    pilot = multi_client.pilot
    kwargs = {}
    shm_bytes = None
    lifecycle = getattr(args, "lifecycle", None)
    ts = getattr(args, "time_series", None)
    arcade_kv = not ts and args.backend in (*multi_client.ARCADE_KV, *ARCADE_TS)
    document = getattr(args, "document", False)
    text = getattr(args, "text", False)
    graph = getattr(args, "graph", False)
    cross = getattr(args, "cross_model", None)
    if cross:
        import multi_client_cross_model_native

        pilot = multi_client_cross_model_native.cell_pilot
        kwargs["mode"] = cross
    elif lifecycle and args.backend != "postgresql":
        import multi_client_lifecycle_deployments

        pilot = multi_client_lifecycle_deployments.pilot
        kwargs["mode"] = lifecycle
    elif text:
        import multi_client_text_reads

        pilot = multi_client_text_reads.cell_pilot
    elif graph and getattr(args, "graph_suite", None):
        import multi_client_graph_queries

        pilot = multi_client_graph_queries.container_pilot
        kwargs["suite"] = args.graph_suite
    elif graph:
        import multi_client_graph
        import multi_client_graph_queries

        pilot = multi_client_graph.container_pilot
        if args.backend in multi_client_graph_queries.BASE_BACKENDS:
            pilot = multi_client_graph_queries.container_pilot
            kwargs["suite"] = "base"
    elif is_vector(args):
        import multi_client_vector

        pilot = multi_client_vector.served_pilot
    elif document:
        if getattr(args, "analytics", False):
            import multi_client_document_reads

            pilot = multi_client_document_reads.cell_pilot
        elif args.backend in DOCUMENT_NATIVE:
            import multi_client_document_native

            pilot = multi_client_document_native.pilot
        elif args.backend in DOCUMENT_SERVERS:
            import multi_client_server_document

            pilot = multi_client_server_document.pilot
        else:
            import multi_client_surreal_document

            pilot = multi_client_surreal_document.pilot
    elif arcade_kv:
        import multi_client_arcade_kv

        pilot = multi_client_arcade_kv.pilot
    elif args.tpch_streams or getattr(args, "tpcc_warehouses", None) or lifecycle or ts:
        import tpch_streams

        if args.backend in ("postgresql", "timescaledb"):
            shm = os.statvfs("/dev/shm")
            shm_bytes = shm.f_frsize * shm.f_blocks
            if shm_bytes != tpch_streams.tc.engines.PG_TABLE_SHM_BYTES:
                raise RuntimeError(f"unexpected PostgreSQL /dev/shm capacity: {shm_bytes}")
        if ts:
            import multi_client_ts

            pilot = multi_client_ts.timescale_pilot if args.backend == "timescaledb" else multi_client_ts.served_pilot
            kwargs["mode"] = ts
        elif lifecycle:
            import multi_client_lifecycle

            pilot = multi_client_lifecycle.postgres_pilot
            kwargs["mode"] = lifecycle
        elif args.tpch_streams and args.backend in tpch_streams.NATIVE:
            import multi_client_tpch_native

            pilot = multi_client_tpch_native.pilot
            kwargs["inputs"] = (*args.tpch_streams, args.native_draws)
        elif args.tpch_streams:
            pilot = tpch_streams.pilot
            if args.cold_query:
                import tpch_cold

                pilot = tpch_cold.pilot
                kwargs["number"] = args.cold_query
                kwargs["shm_bytes"] = shm_bytes
            kwargs["inputs"] = args.tpch_streams
        else:
            if args.backend == "postgresql":
                import tpcc_postgres as transactions
            else:
                import multi_client_tpcc_documents as transactions

            pilot = transactions.pilot
            kwargs.update(warehouses=args.tpcc_warehouses, full=args.tpcc_full, lane_retries=args.lane_retries)
    elif args.tpch_dir:
        import multi_client_tpch

        pilot = multi_client_tpch.pilot
        kwargs["directory"] = args.tpch_dir
    failed = False
    for count in args.clients:
        for row in pilot(args.backend, count, cell=cell, **kwargs):
            if shm_bytes is not None:
                row["shm_bytes"] = shm_bytes
            print(json.dumps(row), flush=True)
            if not row["ok"]:
                if not (fresh_store(args) or getattr(args, "tpcc_warehouses", None)):
                    return 1
                # These trials each have a fresh store. Keep the failure and try the other cases.
                failed = True
    return int(failed)


def create_command(args, engines, mask, store=None, *, libraries=None):
    image = {"redis": engines.KVRedis.IMAGE, "postgresql": engines.KVPostgres.IMAGE}.get(args.backend, BASE)
    lifecycle_module = _lifecycle_deployment(args)
    if lifecycle_module:
        image = lifecycle_module.image(args.backend) if args.backend in lifecycle_module.SERVED else BASE
    elif args.backend in VECTOR:
        from vector_lane import engines as vector_engines

        image = {"pgvector": vector_engines.PG_IMAGE, "qdrant": vector_engines.QDRANT_IMAGE}[args.backend]
    elif args.backend in ARCADE_TS and not getattr(args, "time_series", None):
        import arcadedb_build

        engine = engines.ENGINES[args.backend.removesuffix("_nogav")]  # the same server, the graph lane's arm
        image = engine.IMAGE
        if image != arcadedb_build.image(engine.ARCADEDB_BUILD):
            raise ValueError("the key-value pilot requires the pinned ArcadeDB image")
    elif args.backend in ("timescaledb", *ARCADE_TS):
        image = multi_client.small_pass.registry("time_series")[args.backend].IMAGE
    elif args.backend in ("surrealdb", "surrealdb_server"):
        image = engines.SURREAL_IMAGE
    elif args.backend == "arangodb":
        image = engines.ARANGO_IMAGE
    elif args.backend == "neo4j":
        image = multi_client.small_pass.registry("graph")["neo4j"].IMAGE
    elif args.backend == "elasticsearch":
        image = sys.modules[multi_client.small_pass.registry("text_search")["elasticsearch"].__module__].ES_IMAGE
    elif args.backend == "mongodb":
        image = sys.modules[multi_client.small_pass.registry("document")["mongodb"].__module__].MONGO_IMAGE
    if args.backend != COMPOSED and not re.fullmatch(r"[\w./:-]+@sha256:[0-9a-f]{64}", image):
        raise ValueError("the shared pilot requires a pinned image digest")
    cross = getattr(args, "cross_model", None)
    if cross and args.backend == "postgresql":
        from vector_lane import engines as vector_engines

        image = vector_engines.PG_IMAGE
    elif args.backend == COMPOSED:
        import composed_image

        image = composed_image.tag()  # built here from pinned digests, so it has no registry digest
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    runtime = Path(sys.base_prefix).resolve()
    # uv can put the requested wheels in a second site-packages directory.
    wheel = {
        "duckdb": "duckdb",
        "redis": "redis",
        "postgresql": "psycopg",
        "timescaledb": "psycopg",
        "sqlite": "sqlean.py",
        "surrealdb_embedded": "surrealdb",
        "surrealdb": "surrealdb",
        "surrealdb_server": "surrealdb",
        "neo4j": "neo4j",
        "arangodb": "python-arango",
        "arcadedb": "arcadedb",
        "arcadedb_jvm": "arcadedb-jvm",
        "arcadedb_embedded": "arcadedb-jvm",
        "arcadedb_embedded_native": "arcadedb",
        "arcadedb_server": "requests",
        "arcadedb_server_native": "requests",
        "arcadedb_server_nogav": "requests",
        "arcadedb_server_native_nogav": "requests",
        "pgvector": "psycopg",
        "elasticsearch": "elasticsearch",
        "qdrant": "qdrant-client",
        "mongodb": "pymongo",
        COMPOSED: "qdrant-client",
        "arcadedb_embedded_nogav": "arcadedb-jvm",
        "arcadedb_embedded_native_nogav": "arcadedb",
    }.get(args.backend, "humemdb")
    if lifecycle_module:
        wheel = lifecycle_module.WHEELS[args.backend]
    packages = Path(distribution(wheel).locate_file("")).resolve()
    if (
        packages.name != "site-packages"
        or not runtime.name.startswith("cpython-")
        or not (runtime / "bin" / version).is_file()
    ):
        raise ValueError("use a uv-managed Python and a separate environment for packages")

    mounts = []
    flags = []
    if cross:
        flags = ["--cross-model", cross]
        if args.backend == "postgresql":
            mounts = ["--shm-size", str(engines.tl.PG_TABLE_SHM_BYTES)]
        elif args.backend == COMPOSED:
            # Neo4j resolves its own host name, which a container without a network cannot.
            mounts = ["--hostname", "localhost", "--env", "NO_PROXY=127.0.0.1", "--env", "no_proxy=127.0.0.1"]
    elif getattr(args, "vector", False):
        flags = ["--vector"]
    elif args.backend == "pgvector":
        # The lane's server asks for this shared memory at a 1 GiB setting. It counts against the cell's limit.
        mounts = ["--shm-size", "1g"]
    elif args.backend == "qdrant":
        mounts = ["--env", "NO_PROXY=127.0.0.1", "--env", "no_proxy=127.0.0.1"]
    elif getattr(args, "text", False):
        flags = ["--text"]
        if args.backend == "elasticsearch":
            mounts = ["--env", "NO_PROXY=127.0.0.1", "--env", "no_proxy=127.0.0.1"]
    elif getattr(args, "document", False):
        flags = ["--document", *(["--analytics"] if getattr(args, "analytics", False) else [])]
        if args.backend == "postgresql":
            mounts = ["--shm-size", str(engines.tl.PG_TABLE_SHM_BYTES)]
    elif getattr(args, "graph", False):
        flags = ["--graph"]
        if getattr(args, "graph_suite", None):
            flags += ["--graph-suite", args.graph_suite]
        if args.backend == "neo4j":
            # Neo4j resolves its own host name, which a container without a network cannot.
            mounts = ["--hostname", "localhost"]
    elif getattr(args, "lifecycle", None) or getattr(args, "time_series", None):
        if args.backend in ("postgresql", "timescaledb"):
            mounts = ["--shm-size", str(engines.tl.PG_TABLE_SHM_BYTES)]
        flags = (
            ["--time-series", args.time_series]
            if getattr(args, "time_series", None)
            else ["--lifecycle", args.lifecycle]
        )
    elif getattr(args, "tpcc_warehouses", None):
        mounts = bind(Path(args.tpcc_data).resolve(strict=True), "/data")
        if args.backend == "postgresql":
            mounts += ["--shm-size", str(engines.tl.PG_TABLE_SHM_BYTES)]
        flags = ["--tpcc-warehouses", str(args.tpcc_warehouses)]
        if args.tpcc_full:
            flags.append("--tpcc-full")
        if args.lane_retries:
            flags.append("--lane-retries")
    elif getattr(args, "tpch_streams", None):
        data, bundle = args.tpch_streams
        target = "/data" if args.backend == "postgresql" else "/tables"
        mounts = bind(Path(data).resolve(strict=True), target) + bind(
            Path(bundle).resolve(strict=True), "/streams.json"
        )
        flags = ["--tpch-streams", target, "/streams.json"]
        if args.backend == "postgresql":
            mounts += ["--shm-size", str(engines.tl.PG_TABLE_SHM_BYTES)]
        if getattr(args, "native_draws", None):
            mounts += bind(Path(args.native_draws).resolve(strict=True), "/draws.json")
            flags.extend(["--native-draws", "/draws.json"])
        if getattr(args, "cold_query", None):
            flags.extend(["--cold-query", str(args.cold_query)])
    elif getattr(args, "tpch_dir", None):
        mounts = bind(Path(args.tpch_dir).resolve(strict=True), "/queries")
        flags = ["--tpch-dir", "/queries"]
    if store is not None:
        mounts += bind(store, "/store", writable=True)
        flags.append("--bind-store")
    python = f"/runtime/bin/{version}"
    entry = python
    prefix = []
    if args.backend in MUSL_IMAGES or (lifecycle_module and args.backend == "arcadedb"):
        # The server image uses musl. Give only the Python driver the pinned glibc loader.
        if libraries is None:
            raise ValueError(f"{args.backend} needs the Python base libraries")
        # Docker can inject the host's HTTP proxy even with networking disabled.
        mounts += bind(libraries, "/glibc") + ["--env", "NO_PROXY=127.0.0.1", "--env", "no_proxy=127.0.0.1"]
        entry = "/glibc/ld-linux-x86-64.so.2"
        prefix = ["--library-path", "/glibc:/runtime/lib", python]
    return [
        "docker",
        "create",
        *hostjob.JOB_LABEL,
        *hostjob.memory_flags(f"{MEMORY_MIB}m"),
        *one_container.confinement(mask),
        "-i",
        "--init",
        "--network=none",
        "--pull=never",
        "--workdir=/tmp",
        "--env",
        "HOME=/tmp",
        "--env",
        f"{hostjob.CELL_CORES_ENV}={hostjob.cores_of(mask)}",
        *bind(runtime, "/runtime"),
        *bind(packages, f"/runtime/lib/{version}/site-packages"),
        *bind(HERE, "/bench"),
        *mounts,
        "--entrypoint",
        entry,
        image,
        *prefix,
        "-I",
        "-B",
        "/bench/shared_pilot.py",
        args.backend,
        "--inside",
        *flags,
        "--clients",
        *map(str, args.clients),
    ]


def verify(cid, backend, mask, request, proc=Path("/proc"), root=Path("/sys/fs/cgroup"), *, served=None):
    """Resolve container process IDs within this exact scope, then use the regular host preflight."""
    parent = f"/system.slice/docker-{cid}.scope"
    group = root / parent.lstrip("/")
    service = request["server"]
    if (service is not None) != (backend in SERVED if served is None else served):
        raise ValueError("unexpected service count")
    services = [] if service is None else [service]
    if "connection" in request:
        services.append(request["connection"])
    wanted = {request["driver"], *services}
    members = {}
    for raw in (group / "cgroup.procs").read_text().split():
        try:
            lines = (proc / raw / "status").read_text(errors="replace").split("\n")
        except (FileNotFoundError, ProcessLookupError):
            continue  # transient helper, never accept a missing process root
        for line in lines:
            if line.startswith("NSpid:"):
                local = int(line.split()[-1])
                if local in wanted:
                    if local in members:
                        raise ValueError("ambiguous container PID")
                    members[local] = int(raw)
    if members.keys() != wanted:
        raise ValueError("pilot process missing from the container")
    return cell_budget.check(
        argparse.Namespace(
            parent=parent,
            cpus=mask,
            cores=hostjob.cores_of(mask),
            memory_mib=MEMORY_MIB,
            clients=1,
            client=[members[request["driver"]]],
            servers=len(services),
            server=[members[pid] for pid in services],
        ),
        proc=proc,
        root=root,
    )


def relay(child, cid, args, mask):
    evidence = []
    streams = getattr(args, "tpch_streams", None)
    transactions = getattr(args, "tpcc_warehouses", None)
    lifecycle = getattr(args, "lifecycle", None)
    ts = getattr(args, "time_series", None)
    document = getattr(args, "document", False)
    graph = getattr(args, "graph", False)
    text = getattr(args, "text", False)
    table = bool(getattr(args, "tpch_dir", None) or streams)
    cold = getattr(args, "cold_query", None)

    cross = getattr(args, "cross_model", None)

    def modes(count):
        if cross:
            import multi_client_cross_model_native

            return multi_client_cross_model_native.modes(cross, count)
        if text:
            return ("read", "T09", "T10", "T11")
        if graph and getattr(args, "graph_suite", None):
            import multi_client_graph_queries

            return ((multi_client_graph_queries.cell_name(args.graph_suite), "read"),)
        if graph:
            import multi_client_graph

            return tuple((name, "read") for name in (*multi_client_graph.CELLS, multi_client_graph.ANALYTICS))
        if is_vector(args):
            return VECTOR_MODES
        if document:
            return (("analytics", "read"),) if getattr(args, "analytics", False) else multi_client.DOCUMENT_CASES
        if lifecycle or ts:
            return (lifecycle or ts,)
        if transactions:
            return ("tpcc",)
        if streams:
            return ("tpch_cold",) if cold else ("tpch",)
        return ("q15", "q17") if table else (plan[0] for plan in multi_client.plans(count))

    restart = args.backend in ("humemdb_http", *RESTART) and (not table or bool(streams))
    restart = restart or (document and args.backend in DOCUMENT_SERVERS)
    lifecycle_module = _lifecycle_deployment(args)
    if lifecycle_module:
        restart = args.backend in lifecycle_module.SERVED
    if cross:
        import multi_client_cross_model_native

        restart = args.backend in multi_client_cross_model_native.SERVERS
    cold_pg = bool(cold and args.backend == "postgresql")
    stream_pg = not cross and bool(
        args.backend == "timescaledb"
        or ((streams or transactions or lifecycle) and not cold and args.backend == "postgresql")
    )

    def identity(check, role, index=0):
        member = check[role][index]
        return member["pid"], member["start_ticks"]

    expected = iter((count, mode) for count in args.clients for mode in modes(count))
    current = next(expected, None)
    failed = False
    for line in child.stdout:
        if current is None:
            raise ValueError("unexpected trial")
        # A PostgreSQL stream trial also opens a loader and a final snapshot connection.
        checks = current[0] + 2 if stream_pg else (2 if restart or cold_pg else 1)
        row = json.loads(line)
        if row.get("over_limit"):
            # The watcher of `pilot_limit` ended the driver: keep the record, the other trials of this container are not run.
            # The record's own facts name the stalled request; `trial` names the scheduled trial that it was part of.
            trial = {"clients": current[0], "mode": current[1]}
            print(json.dumps({**row, "backend": args.backend, "trial": trial, "budget_checks": evidence}), flush=True)
            raise SystemExit(1)
        if "driver" in row:
            if len(evidence) >= checks:
                raise ValueError("extra budget checks")
            # The composed stack has two server processes; the second goes in the connection slot.
            if ("connection" in row) != (cold_pg or stream_pg or args.backend == COMPOSED):
                raise ValueError("unexpected PostgreSQL connection count")
            served = {"served": args.backend in lifecycle_module.SERVED} if lifecycle_module else {}
            check = verify(cid, args.backend, mask, row, **served)
            if evidence:
                if identity(evidence[0], "clients") != identity(check, "clients"):
                    raise ValueError("driver changed during trial")
                same_server = identity(evidence[0], "servers") == identity(check, "servers")
                if stream_pg:
                    if not same_server:
                        raise ValueError("postmaster changed during streams")
                    connection = identity(check, "servers", 1)
                    if any(identity(prev, "servers", 1) == connection for prev in evidence):
                        raise ValueError("repeated PostgreSQL connection")
                elif same_server or (
                    args.backend == COMPOSED and identity(evidence[0], "servers", 1) == identity(check, "servers", 1)
                ):
                    raise ValueError("server did not change during restart")
            evidence.append(check)
            child.stdin.write("ok\n")
            child.stdin.flush()
            continue
        if cold and row.get("query") != cold:
            raise ValueError("unexpected cold query")
        observed = (row["cell"], row["mode"]) if document or graph else row["mode"]
        if row["backend"] != args.backend or (row["clients"], observed) != current:
            raise ValueError("unexpected trial")
        # A failed shutdown can prevent the second check. Keep its failure and the original budget receipt.
        if (row["ok"] or transactions or row.get("restart_verified")) and len(evidence) != checks:
            raise ValueError("missing or extra budget checks")
        # A graph query trial whose database failed to load or start sent nothing, so it may have no receipt.
        may_not_start = graph or cross or lifecycle_module
        unstarted = bool(may_not_start) and not row["ok"] and row.get("planned") == 0
        if fresh_store(args) and not evidence and not unstarted:
            raise ValueError("missing or extra budget checks")
        restarts = args.backend in RESTART or (document and args.backend in DOCUMENT_SERVERS)
        if lifecycle_module:
            restarts = args.backend in lifecycle_module.SERVED
            if row["ok"] and not restarts and row.get("reopened_verified") is not True:
                raise ValueError(f"missing {args.backend} reopen snapshot")
        if row["ok"] and restarts and row.get("restart_verified") is not True:
            raise ValueError(f"missing {args.backend} restart snapshot")
        print(json.dumps({**row, "budget_checks": evidence}), flush=True)
        if not row["ok"]:
            if not (transactions or fresh_store(args)):
                raise RuntimeError("shared check failed")
            failed = True
        evidence = []
        current = next(expected, None)
    if child.wait() != int(failed) or evidence or current is not None:
        raise RuntimeError("incomplete shared pilot")
    if failed:
        raise SystemExit(1)


def launch(args, engines, mask):
    if getattr(args, "lifecycle", None) and ("TABLELANES_PG_IMAGE" in os.environ or "LIFELANE_PG_IMAGE" in os.environ):
        raise ValueError("the lifecycle pilot requires the pinned PostgreSQL image")
    if _lifecycle_deployment(args) and any(
        name in os.environ
        for name in (
            "LIFELANE_ARCADEDB_IMAGE",
            "LIFELANE_ARANGODB_IMAGE",
            "LIFELANE_SURREAL_IMAGE",
            "KV_ARANGODB_IMAGE",
        )
    ):
        raise ValueError("the lifecycle pilot requires the pinned server images")
    if getattr(args, "tpcc_warehouses", None) and not getattr(args, "tpcc_data", None):
        import multi_client_tpcc as mix

        if "TABLELANES_PG_IMAGE" in os.environ:
            raise ValueError("the transaction pilot requires the pinned PostgreSQL image")
        if any(
            name in os.environ
            for name in (
                "KV_ARANGODB_IMAGE",
                "KV_SURREALDB_IMAGE",
                "TABLELANES_ARANGO_IMAGE",
                "TABLELANES_SURREALDB_IMAGE",
            )
        ):
            raise ValueError("the transaction pilot requires the pinned server images")
        with tempfile.TemporaryDirectory(dir=args.store_parent) as tmp:
            data = mix.tpcc.data_dir(tmp, args.tpcc_warehouses)
            return launch(argparse.Namespace(**vars(args), tpcc_data=data), engines, mask)
    if (
        args.backend == "arangodb"
        and getattr(args, "time_series", None)
        and (
            "KV_ARANGODB_IMAGE" in os.environ
            or "TABLELANES_ARANGO_IMAGE" in os.environ
            or engines.ARANGO_IMAGE != multi_client.small_pass.registry("time_series")[args.backend].IMAGE
        )
    ):
        raise ValueError("the time-series pilot requires the pinned ArangoDB image")
    if getattr(args, "cross_model", None) and any(
        name in os.environ for name in ("KV_ARANGODB_IMAGE", "KV_SURREALDB_IMAGE", "KV_ARCADEDB_IMAGE")
    ):
        raise ValueError("the cross-model pilot requires the pinned server images")
    if (
        getattr(args, "text", False)
        and args.backend == "arangodb"
        and ("KV_ARANGODB_IMAGE" in os.environ or "TABLELANES_ARANGO_IMAGE" in os.environ)
    ):
        raise ValueError("the text pilot requires the pinned ArangoDB image")
    if (
        getattr(args, "document", False)
        and args.backend == "surrealdb"
        and ("KV_SURREALDB_IMAGE" in os.environ or "DOCLANES_SURREALDB_IMAGE" in os.environ)
    ):
        raise ValueError("the document pilot requires the pinned SurrealDB image")
    if getattr(args, "graph", False) and (
        "GRAPHLANES_NEO4J_IMAGE" in os.environ or "DOCLANES_SURREALDB_IMAGE" in os.environ
    ):
        raise ValueError("the graph pilot requires the pinned images")
    if (
        getattr(args, "graph_suite", None)
        or getattr(args, "vector", False)
        or (getattr(args, "graph", False) and args.backend == "arangodb")
    ) and any(
        name in os.environ
        for name in (
            "KV_ARCADEDB_IMAGE",
            "KV_ARANGODB_IMAGE",
            "KV_SURREALDB_IMAGE",
            "TABLELANES_ARANGO_IMAGE",
            "TABLELANES_SURREALDB_IMAGE",
        )
    ):
        raise ValueError("the graph and vector pilots require the pinned images")
    if getattr(args, "document", False) and (
        (args.backend == "postgresql" and "TABLELANES_PG_IMAGE" in os.environ)
        or (args.backend == "mongodb" and "DOCLANES_MONGO_IMAGE" in os.environ)
    ):
        raise ValueError("the document pilot requires the pinned server image")
    if getattr(args, "document", False) and (
        (args.backend == "arangodb" and ("KV_ARANGODB_IMAGE" in os.environ or "DOCLANES_ARANGO_IMAGE" in os.environ))
        or (args.backend in ARCADE_TS and "TABLELANES_ARCADEDB_IMAGE" in os.environ)
    ):
        raise ValueError("the document pilot requires the pinned server image")
    if (
        getattr(args, "text", False)
        and args.backend == "surrealdb"
        and ("KV_SURREALDB_IMAGE" in os.environ or "TABLELANES_SURREALDB_IMAGE" in os.environ)
    ):
        raise ValueError("the text pilot requires the pinned SurrealDB image")
    if getattr(args, "text", False) and args.backend == "elasticsearch" and "TEXTLANE_ES_IMAGE" in os.environ:
        raise ValueError("the text pilot requires the pinned Elasticsearch image")
    if args.backend == "surrealdb_server" and (
        "KV_SURREALDB_IMAGE" in os.environ
        or "TABLELANES_SURREALDB_IMAGE" in os.environ
        or engines.SURREAL_IMAGE != multi_client.small_pass.registry("time_series")[args.backend].IMAGE
    ):
        raise ValueError("the time-series pilot requires the pinned SurrealDB image")
    if getattr(args, "native_draws", None) and any(
        name in os.environ
        for name in ("KV_SURREALDB_IMAGE", "KV_ARANGODB_IMAGE", "TABLELANES_SURREALDB_IMAGE", "TABLELANES_ARANGO_IMAGE")
    ):
        raise ValueError("the native table pilot requires the pinned server images")
    if args.backend == "timescaledb" and "TSLANE_TIMESCALE_IMAGE" in os.environ:
        raise ValueError("the time-series pilot requires the pinned TimescaleDB image")
    if args.backend not in MUSL_IMAGES and not (getattr(args, "lifecycle", None) and args.backend == "arcadedb"):
        return _launch(args, engines, mask)
    with tempfile.TemporaryDirectory(prefix="mmdb-python-") as temp:
        libraries = Path(temp).resolve() / "libs"
        with engines.tl.term_deferred():
            source = subprocess.check_output(
                ["docker", "create", *hostjob.JOB_LABEL, "--network=none", "--pull=never", BASE, "true"],
                text=True,
                start_new_session=True,
            ).strip()
            if not re.fullmatch("[0-9a-f]{64}", source):
                raise ValueError("invalid Python container ID")
            try:
                subprocess.run(
                    ["docker", "cp", f"{source}:/usr/lib/x86_64-linux-gnu", str(libraries)],
                    check=True,
                    start_new_session=True,
                    timeout=60,
                )
            finally:
                subprocess.run(
                    ["docker", "rm", "-v", source], check=True, stdout=subprocess.DEVNULL, start_new_session=True
                )
        return _launch(args, engines, mask, libraries=libraries)


def _launch(args, engines, mask, *, libraries=None):
    parent = getattr(args, "store_parent", None)
    store = None
    identity = None
    cid = None
    child = None
    try:
        with engines.tl.term_deferred():
            if parent is not None:
                parent = Path(parent).resolve(strict=True)
                pagecache.check_placement(parent)
                store = Path(tempfile.mkdtemp(prefix="mmdb-store-", dir=parent))
                identity = store.lstat()
            cmd = create_command(args, engines, mask, store, libraries=libraries)
            output = subprocess.check_output(cmd, text=True, start_new_session=True).strip()
            if not re.fullmatch("[0-9a-f]{64}", output):
                raise ValueError("invalid container ID")
            cid = output
            child = subprocess.Popen(
                ["docker", "start", "-ai", cid],
                text=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                start_new_session=True,
            )
        relay(child, cid, args, mask)
    finally:
        with engines.tl.term_deferred():
            try:
                if cid:
                    subprocess.run(
                        ["docker", "rm", "-fv", cid],
                        check=True,
                        stdout=subprocess.DEVNULL,
                        timeout=30,
                        start_new_session=True,
                    )
                if identity is not None:
                    if not os.path.samestat(identity, store.lstat()):
                        raise RuntimeError("private store changed during trial")
                    if cid:
                        shutil.rmtree(store)
                    else:
                        store.rmdir()
            finally:
                if child:
                    child.kill()
                    child.wait()
                    child.stdout.close()
                    child.stdin.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "backend",
        choices=(
            *multi_client.PILOT,
            *multi_client.CONTAINER_KV,
            *multi_client.ARCADE_KV,
            *ARCADE_DOCUMENTS,
            "surrealdb_served",
            "duckdb",
            "neo4j",
            "mongodb",
            *GRAPH_ARCADE_EMBEDDED,
            *GRAPH_ARCADE_SERVER_NOGAV,
            *TIME_SERIES,
            *VECTOR,
            "elasticsearch",
            COMPOSED,
        ),
    )
    parser.add_argument("--clients", type=int, choices=multi_client.COUNTS, nargs="+", default=multi_client.COUNTS)
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--bind-store", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--store-parent", type=Path, help="place a private store under this host directory")
    parser.add_argument(
        "--cold-query", type=int, choices=range(1, 23), metavar="N", help="check one cold query from the first stream"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--graph", action="store_true", help="check Neo4j or SurrealDB graph reads")
    parser.add_argument(
        "--graph-suite", choices=("lsqb", "snb", "snb-bi"), help="with --graph, check the reads of this suite"
    )
    group.add_argument("--document", action="store_true", help="check document reads and writes")
    group.add_argument(
        "--cross-model", choices=("read", "changes", "CM07", "CM10"), help="check the linked cross-model operations"
    )
    group.add_argument("--vector", action="store_true", help="check ArcadeDB, SurrealDB or ArangoDB vector search")
    parser.add_argument("--analytics", action="store_true", help="with --document, check the D08-D19 reads instead")
    group.add_argument("--text", action="store_true", help="check text searches and writes")
    group.add_argument(
        "--time-series",
        choices=("read", "append", "ordered", "windows"),
        help="check TimescaleDB, ArangoDB, served ArcadeDB or served SurrealDB",
    )
    group.add_argument("--lifecycle", choices=("steady", "writers"), help="check lifecycle changes")
    group.add_argument(
        "--tpcc-warehouses",
        type=int,
        choices=(1, 2),
        help="check the PostgreSQL, ArangoDB or served SurrealDB transaction mix",
    )
    parser.add_argument("--tpcc-full", action="store_true", help="use the full transaction count on this fixture")
    parser.add_argument(
        "--lane-retries", action="store_true", help="separate diagnostic with the table lane's conflict retries"
    )
    group.add_argument("--tpch-dir", help="run table analytics using the directory of TPC-H validation queries")
    group.add_argument(
        "--tpch-streams",
        nargs=2,
        metavar=("TABLES", "ANSWERS"),
        help="use checked TPC-H inputs (stand-in or SF1)",
    )
    parser.add_argument(
        "--native-draws", help="the checked qgen parameters, for --tpch-streams on ArangoDB or SurrealDB (stand-in)"
    )
    args = parser.parse_args()
    if args.cross_model:
        import multi_client_cross_model_native

        if args.backend not in multi_client_cross_model_native.BACKENDS:
            parser.error(f"--cross-model requires one of {', '.join(multi_client_cross_model_native.BACKENDS)}")
    elif args.backend == COMPOSED:
        parser.error(f"{COMPOSED} requires --cross-model")
    if args.document and args.backend not in DOCUMENT_PILOTS:
        parser.error(f"--document requires one of {', '.join(DOCUMENT_PILOTS)}")
    if args.vector and args.backend not in VECTOR_NATIVE:
        parser.error(f"--vector requires one of {', '.join(VECTOR_NATIVE)}")
    if args.analytics and not args.document:
        parser.error("--analytics requires --document")
    if args.backend in ARCADE_DOCUMENTS and not (
        args.document or args.graph or args.vector or args.text or args.lifecycle or args.cross_model
    ):
        parser.error(f"{args.backend} requires --document, --graph or --vector")
    if args.backend == "surrealdb_served" and not args.lifecycle:
        parser.error("surrealdb_served requires --lifecycle")
    if args.backend == "mongodb" and not args.document:
        parser.error("mongodb requires --document")
    if args.graph_suite:
        import multi_client_graph_queries

        if not args.graph or args.backend not in multi_client_graph_queries.backends(args.graph_suite):
            parser.error("--graph-suite requires --graph and a database of that suite")
    elif args.graph and args.backend not in (
        "neo4j",
        "surrealdb_embedded",
        "surrealdb_server",
        "arangodb",
        *GRAPH_ARCADE_EMBEDDED,
        *ARCADE_TS,
    ):
        parser.error("--graph requires a graph database that this pilot starts")
    if (
        args.backend in GRAPH_ARCADE_EMBEDDED
        and not args.graph
        and not (
            (args.document or args.vector or args.text or args.lifecycle or args.cross_model)
            and args.backend in ARCADE_DOCUMENTS
        )
    ):
        parser.error("the embedded ArcadeDB graph arms require --graph")
    if args.backend in GRAPH_ARCADE_SERVER_NOGAV and not args.graph:
        parser.error("the ArcadeDB server arms without the view require --graph")
    if args.backend == "neo4j" and not args.graph:
        parser.error("neo4j requires --graph")
    if args.text and args.backend not in TEXT_PILOTS:
        parser.error(f"--text requires one of {', '.join(TEXT_PILOTS)}")
    if args.backend == "elasticsearch" and not args.text:
        parser.error("elasticsearch requires --text")
    if (args.tpcc_full or args.lane_retries) and not args.tpcc_warehouses:
        parser.error("--tpcc-full and --lane-retries require --tpcc-warehouses")
    native = args.backend in ("arangodb", "surrealdb", "surrealdb_embedded") and args.tpch_streams is not None
    if native != (args.native_draws is not None):
        parser.error("--native-draws goes with --tpch-streams on ArangoDB or SurrealDB, and only there")
    if (
        not (args.graph or args.text or args.vector or args.lifecycle or args.cross_model)
        and args.backend not in ("arangodb", *ARCADE_TS)
        and bool(args.time_series) != (args.backend in TIME_SERIES)
    ):
        parser.error("--time-series requires TimescaleDB, ArangoDB, served ArcadeDB or served SurrealDB")
    if args.backend in ARCADE_TS and args.time_series not in (None, "read", "append"):
        parser.error("ArcadeDB commits each measurement separately, use read or append")
    module = _lifecycle_deployment(args)
    if module and args.backend not in module.BACKENDS:
        parser.error("--lifecycle requires postgresql, ArcadeDB, ArangoDB or SurrealDB")
    if args.tpcc_warehouses and args.backend not in ("postgresql", "arangodb", "surrealdb"):
        parser.error("--tpcc-warehouses requires postgresql, arangodb or surrealdb")
    if args.cold_query and (
        not args.tpch_streams
        or args.clients != [1]
        or args.backend not in ("sqlite", "duckdb", "humemdb", "humemdb_http", "postgresql")
        or not (args.bind_store if args.inside else args.store_parent)
    ):
        parser.error("--cold-query needs --tpch-streams, --clients 1, --store-parent and a supported table backend")
    if args.bind_store and not args.inside:
        parser.error("--bind-store is internal")
    if args.store_parent is not None and (
        args.inside
        or not (
            args.tpch_dir
            or args.tpch_streams
            or args.tpcc_warehouses
            or args.document
            or args.cross_model
            or args.vector
            or args.graph
            or args.text
            or _lifecycle_deployment(args)
            or args.backend in (*RESTART, *multi_client.ARCADE_KV)
        )
    ):
        parser.error("--store-parent requires a host table or a supported restart pilot")
    if args.tpch_dir is not None or args.tpch_streams is not None:
        allowed = {"sqlite", "humemdb", "humemdb_http"}
        if args.tpch_streams:
            allowed.update(("duckdb", "postgresql", "arangodb", "surrealdb", "surrealdb_embedded"))
        if args.backend not in allowed or not all(args.tpch_streams or [args.tpch_dir]):
            parser.error("table checks require input paths and a supported table backend")
    elif args.backend == "duckdb":
        parser.error("DuckDB requires --tpch-streams")
    _, engines = multi_client.kv_modules()
    engines.tl.install_term_handlers()
    if args.inside:
        if args.backend in ("arcadedb_jvm", *GRAPH_ARCADE_EMBEDDED):
            # Keep AOT cache diagnostics off the JSON control channel through JVM shutdown.
            sys.stdout = os.fdopen(os.dup(1), "w", encoding="utf-8")
            os.dup2(2, 1)
        return inside(args)
    mask = os.environ.get(hostjob.HELPER_CPUS_ENV) or ",".join(map(str, sorted(os.sched_getaffinity(0))))
    if hostjob.CELL_CORES_ENV not in os.environ:
        parser.error("set MMDB_CELL_CORES to the shared CPU budget")
    launch(args, engines, mask)
    return 0


if __name__ == "__main__":
    sys.exit(main())
