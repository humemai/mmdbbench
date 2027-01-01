"""The several-client cells of the table lane (mmdbbench#898, #1065): `point_read` and `read_modify_write` with `client_runner.CLIENT_COUNTS` clients, one included, on the machinery of
`client_runner`. A client is a process with its own connection where the engine lets several processes use one database, else a thread of the one application
that holds it; each engine class says which (`client_mode`), from its own documentation:

    sqlite, humemdb   processes, one file in WAL mode (https://www.sqlite.org/wal.html); a writer takes `BEGIN IMMEDIATE` and waits (`busy_timeout`)
    duckdb            reads: processes on a read-only file; writes: threads, one cursor each (https://duckdb.org/docs/stable/connect/concurrency)
    surrealdb_embedded threads: one process holds the SurrealKV store
    postgresql, mongodb, arangodb, surrealdb   processes, a connection each

A statement or a commit that the engine refused because another client was writing is retried inside the clock and counted (`is_conflict`)."""

import os
import re
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.dirname(HERE), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402
import table_native as nat  # noqa: E402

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


_VIEW = re.compile(r"create\s+view\s+(\w+)", re.I)


class QuerySession(Session):
    """One client of a TPC-H query. An operation is the whole script of the query; the view that Q15 creates gets a name of the client's own, since the
    clients share one database."""

    def __init__(self, eng, n, stmts):
        self.eng, self.n, self.views, self.dirty = eng, n, [], False
        for name in [m[1] for s in stmts for m in [_VIEW.search(s)] if m]:
            own = f"{name}_{os.getpid()}_{threading.get_ident()}"
            stmts = [re.sub(rf"\b{name}\b", own, s) for s in stmts]
            self.views.append(own)
        self.stmts = stmts

    def op(self, x):
        eng = self.eng
        eng.query_no = self.n
        if self.dirty:  # a refused attempt may have left the view behind
            for view in self.views:
                eng.exec(f"DROP VIEW IF EXISTS {view}")
            self.dirty = False
        return eng.script(self.stmts)

    def finish(self, answer):
        return nat.plain_rows(answer)

    def is_conflict(self, exc):
        self.dirty = bool(self.views)
        return self.eng.is_conflict(exc)


def _session(eng, workload, query):
    return QuerySession(eng, *query) if query else Session(eng, workload)


def process_client(backend, ctor, state, workload, writes, query=None):
    import table_engines

    eng = table_engines.ENGINES[backend](**ctor)
    eng.__dict__.update(state)
    eng.client_connect(writes)
    return _session(eng, workload, query)


def thread_client(engine, workload, query=None):
    return _session(engine.client_thread_copy(), workload, query)


def opener(eng, workload, mode, clients, writes=False, query=None):
    if mode == "threads":
        eng.client_count = clients
        return thread_client, {"engine": eng, "workload": workload, "query": query}
    ctor = {"cpus": eng.cpus, "mem_gb": eng.mem_gb, "durability": eng.durability}
    return process_client, {
        "backend": eng.name,
        "ctor": ctor,
        "state": {**eng.client_state(), "client_count": clients},
        "workload": workload,
        "writes": writes,
        "query": query,
    }


def run(eng, workload, warm, timed, clients):
    """(client mode, `client_runner.run`'s result) for one of the two workloads on the open engine."""
    writes = workload == "read_modify_write"
    mode = eng.client_mode(writes)
    many = client_runner.run(
        opener(eng, workload, mode, clients, writes),
        warm,
        timed,
        mode,
        cap=True,
        clients=clients,
        reads=workload == "point_read",
    )
    return mode, many


def run_query(eng, n, stmts, clients):
    """(client mode, `client_runner.run_reads`'s result) for TPC-H query `n` on the open engine. Q15 writes (its view)."""
    writes = n == 15
    mode = eng.client_mode(writes)
    return mode, client_runner.run_reads(
        opener(eng, f"q{n:02d}", mode, clients, writes, (n, stmts)), [n], mode, clients
    )
