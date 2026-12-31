"""The several-client cells of the table lane (mmdbbench#898, #1065): `point_read` and `read_modify_write` with `client_runner.CLIENT_COUNTS` clients, one included, on the machinery of
`client_runner`. A client is a process with its own connection where the engine lets several processes use one database, else a thread of the one application
that holds it; each engine class says which (`client_mode`), from its own documentation:

    sqlite, humemdb   processes, one file in WAL mode (https://www.sqlite.org/wal.html); a writer takes `BEGIN IMMEDIATE` and waits (`busy_timeout`)
    duckdb            reads: processes on a read-only file; writes: threads, one cursor each (https://duckdb.org/docs/stable/connect/concurrency)
    surrealdb_embedded threads: one process holds the SurrealKV store
    postgresql, mongodb, arangodb, surrealdb   processes, a connection each

A statement or a commit that the engine refused because another client was writing is retried inside the clock and counted (`is_conflict`)."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.dirname(HERE), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402

WORKLOADS = ("point_read", "read_modify_write")


class Session:
    """One client: an engine object of its own (connection, transaction state) and the lane's own statements."""

    def __init__(self, eng, workload):
        self.eng, self.workload = eng, workload

    def op(self, x):
        eng = self.eng
        if self.workload == "point_read":
            return eng.fetch(f"SELECT * FROM orders WHERE o_orderkey = {eng.ph}", (x,))
        import table_cells

        table_cells.read_modify_write(eng, x)
        return None

    def is_conflict(self, exc):
        return self.eng.is_conflict(exc)

    def close(self):
        self.eng.client_close()


def process_client(backend, ctor, state, workload):
    import table_engines

    eng = table_engines.ENGINES[backend](**ctor)
    eng.__dict__.update(state)
    eng.client_connect(workload == "read_modify_write")
    return Session(eng, workload)


def thread_client(engine, workload):
    return Session(engine.client_thread_copy(), workload)


def opener(eng, workload, mode, clients):
    if mode == "threads":
        eng.client_count = clients
        return thread_client, {"engine": eng, "workload": workload}
    ctor = {"cpus": eng.cpus, "mem_gb": eng.mem_gb, "durability": eng.durability}
    return process_client, {
        "backend": eng.name,
        "ctor": ctor,
        "state": {**eng.client_state(), "client_count": clients},
        "workload": workload,
    }


def run(eng, workload, warm, timed, clients):
    """(client mode, `client_runner.run`'s result) for one of the two workloads on the open engine."""
    mode = eng.client_mode(workload == "read_modify_write")
    many = client_runner.run(
        opener(eng, workload, mode, clients),
        warm,
        timed,
        mode,
        cap=True,
        clients=clients,
        reads=workload == "point_read",
    )
    return mode, many
