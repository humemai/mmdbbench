"""PostgreSQL and MongoDB document checks on the lane's server settings, with no replay.

Both run inside the shared pilot's container: the server starts from the lane's pinned image, and the Python driver and the
server share one budget. The case loop, the comparisons and the restart check are those of `multi_client_document`.
"""

from contextlib import contextmanager
from importlib.metadata import version
import json
import os
import subprocess
import sys

import multi_client as driver
import multi_client_document as document

SERVER = {"postgresql": "19.0", "mongodb": "9.0.9"}
CLIENT = {"postgresql": ("psycopg", "3.3.11"), "mongodb": ("pymongo", "4.20.3")}
MONGO_PORT = 27017
STARTUP_S = 30
# pymongo sends a failed read or write again unless told not to. A retry would hide the failure.
MONGO_NO_RETRY = {"retryWrites": False, "retryReads": False, "max_adaptive_retries": 0}


def lane_engine(backend, cell):
    # The lane sizes its loader by the CPUs it is placed on.
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))))
    return document.ENGINES[backend](cpus=cpus, durability="bounded", mem_gb=cell.memory_mib / 1024)


def client_package(backend):
    name, pinned = CLIENT[backend]
    if version(name) != pinned:
        raise ValueError(f"unexpected {name} version: {version(name)}")
    return {name: pinned}


def verified_settings(engine):
    """Read the lane's settings back from this client's connection."""
    seen = engine.settings()
    wrong = {key: seen.get(key) for key, value in engine.expected_settings().items() if seen.get(key) != value}
    if wrong:
        raise RuntimeError(f"unexpected {engine.name} settings: {wrong}")
    return seen


@contextmanager
def postgres_store(root, session, works, cell, *, create):
    """Start the private server on `root`, loading it first with `create`."""
    import psycopg

    settings = {"packages": client_package("postgresql")}
    errors = []

    def engine(cx):
        client = lane_engine("postgresql", cell)
        client.psycopg, client.cx = psycopg, cx
        return client

    try:
        flags = lane_engine("postgresql", cell).memory_flags()
        with driver.postgres_server(root, errors, cell, memory_flags=flags) as open_pg:

            @contextmanager
            def connect():
                with open_pg() as (cx, pid):
                    client = engine(cx)
                    verified_settings(client)
                    yield session(client), pid

            with open_pg() as (cx, _):
                first = engine(cx)
                server = cx.execute("SHOW server_version").fetchone()[0].split()[0]
                if server != SERVER["postgresql"]:
                    raise ValueError(f"unexpected postgresql version: {server}")
                if create:
                    first.load_rows(cx, ((key, json.dumps(doc)) for key, doc in works.items()))
                    if cx.execute("SELECT count(*) FROM works").fetchone()[0] != len(works):
                        raise RuntimeError("the load lost documents")
                settings.update(verified_settings(first), version=server)
            yield connect, settings
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


def mongo_load(lane, engine, client, works):
    """The lane's bulk loader and indexes. The loader runs beside the server, inside the same budget."""
    lines = "".join(json.dumps(doc) + "\n" for doc in works.values()).encode("utf-8")
    command = lane.mongoimport_command(lane.import_workers(engine.cpus))
    loader = subprocess.run(command, input=lines, capture_output=True, timeout=120)
    if loader.returncode:
        raise RuntimeError(f"mongoimport failed ({loader.returncode}): {loader.stderr.decode(errors='replace')[-500:]}")
    engine.bind(client)
    if engine.coll.count_documents({}) != len(works):
        raise RuntimeError("the load lost documents")
    engine.coll.create_indexes(lane.index_models())


@contextmanager
def mongo_store(root, session, works, cell, *, create):
    """Start a private single-node replica set on `root`, loading it first with `create`."""
    import pymongo

    settings = {"packages": client_package("mongodb"), **MONGO_NO_RETRY}
    owner = lane_engine("mongodb", cell)
    lane = sys.modules[type(owner).__module__]
    owner.port, owner.cname = MONGO_PORT, None
    directory = root / "db"
    directory.mkdir(exist_ok=not create)
    command = ["mongod", *owner.server_flags(), "--dbpath", str(directory), "--port", str(MONGO_PORT)]
    uri = f"mongodb://127.0.0.1:{MONGO_PORT}/?directConnection=true"
    errors = []

    @contextmanager
    def connect():
        client = lane_engine("mongodb", cell)
        limit = driver.DEADLINE * 1000
        with pymongo.MongoClient(
            uri, maxPoolSize=1, socketTimeoutMS=limit, serverSelectionTimeoutMS=limit, **MONGO_NO_RETRY
        ) as cl:
            client.bind(cl)
            verified_settings(client)
            if cl.options.retry_writes or cl.options.retry_reads:
                raise RuntimeError("the MongoDB client would retry")
            # With one pooled connection, the server's id of it identifies this client.
            yield session(client), cl.admin.command("hello")["connectionId"]

    try:
        with open(root / "mongod.log", "a+b") as log, cell.process(root, command, errors, log=log) as process:
            # Waits for startup only, and initiates the replica set on the first one.
            # The lane's startup clients have no socket timeout. This bounds each of their commands.
            with pymongo.timeout(STARTUP_S):
                cl = owner._connect(initiate=create, wait_s=STARTUP_S)
            try:
                cell.check(process.pid)
                server = cl.server_info()["version"]
                if server != SERVER["mongodb"]:
                    raise ValueError(f"unexpected mongodb version: {server}")
                if create:
                    mongo_load(lane, owner, cl, works)
                owner.bind(cl)
                settings.update(verified_settings(owner), version=server)
            finally:
                cl.close()
            yield connect, settings
    except BaseException as exc:
        for error in errors:
            exc.add_note(error)
        raise
    if errors:
        raise RuntimeError("; ".join(errors))


def postgres_scan(engine):
    rows = engine.cx.execute("SELECT id, doc FROM works").fetchall()
    return len(rows), rows


def mongo_scan(engine):
    rows = list(engine.coll.find({}, {"_id": 0}))
    return len(rows), ((doc.get("id"), doc) for doc in rows)


def conflict_of(backend):
    if backend == "mongodb":
        # WriteConflict. The server resolves conflicts of single-document writes itself, so one at a client is news.
        return lambda exc: getattr(exc, "code", None) == 112
    import psycopg

    engine = document.ENGINES[backend](durability="bounded")
    engine.psycopg = psycopg
    return engine.is_conflict


STORES = {"postgresql": (postgres_store, postgres_scan), "mongodb": (mongo_store, mongo_scan)}


def trial(root, backend, plan, works, cell):
    store, scan = STORES[backend]

    def open_store(session, *, create):
        return store(root, session, works, cell, create=create)

    result = document.engine_trial(plan, works, cell, open_store=open_store, scan=scan, conflict=conflict_of(backend))
    return dict(result, backend=backend, version=SERVER[backend], client_model="one thread per connection")


def pilot(backend, clients, *, cell):
    if backend not in STORES or clients not in driver.COUNTS:
        raise ValueError("unsupported server document trial")
    yield from document.engine_pilot(clients, cell, lambda root, plan, works: trial(root, backend, plan, works, cell))
