"""Use the table lane's transactions and a separate, host-checked PostgreSQL session per client."""

from contextlib import ExitStack
from pathlib import Path
from queue import SimpleQueue
import tempfile

import multi_client_tpcc as mix
from tpch_streams import checked_postgres


class SharedPostgres(mix.table_engines.PostgresEngine):
    def client_mode(self, writes):
        return "threads"

    def client_thread_copy(self):
        return self.sessions.get_nowait()


def connection(cx, cell):
    import psycopg

    engine = SharedPostgres(mem_gb=cell.memory_mib / 1024, durability="bounded")
    engine.psycopg = psycopg
    engine.cx = cx
    engine.schema = mix.tpcc.SCHEMA
    return engine


def pilot(backend, clients, *, cell, warehouses, full, lane_retries=False):
    if backend != "postgresql" or clients not in mix.driver.COUNTS or warehouses not in (1, 2):
        raise ValueError("invalid PostgreSQL transaction pilot")
    data = Path("/data")
    mix.tpcc.check_data(data, warehouses)
    with tempfile.TemporaryDirectory(dir=cell.store_dir) as tmp:
        loader = connection(None, cell)
        with checked_postgres(Path(tmp), cell, loader) as open_pg:
            with open_pg() as (cx, _):
                loader.cx = cx
                cx.execute("SET statement_timeout = 0")
                if loader.load_tables(cx) != mix.load_counts(data):
                    raise ValueError("incorrect PostgreSQL load counts")
                # All clients are live before the first transaction. Each thread takes one connection.
                loader.sessions = SimpleQueue()
                with ExitStack() as stack:
                    for _ in range(clients):
                        session, _pid = stack.enter_context(open_pg())
                        client = connection(session, cell)
                        ok, bad = client.settings_ok()
                        if not ok:
                            raise ValueError(f"unexpected PostgreSQL settings: {bad}")
                        loader.sessions.put(client)
                    row = mix.run_mix(loader, warehouses, clients, full, lane_retries)
                    if not loader.sessions.empty():
                        raise RuntimeError("unused PostgreSQL client")
            # A fresh connection must see the committed state on the same live server.
            with open_pg() as (snapshot, _), mix.pilot_limit.limit(query="store check", clients=clients):
                verdict = mix.tpcc.verdict(connection(snapshot, cell), row["pending_check"])
    yield {
        **mix.summarize(backend, row, verdict),
        "mode": "tpcc",
        "statement_timeout_s": mix.driver.DEADLINE,
        "snapshot": "new connection on the same postmaster",
    }
