"""Untimed SQLite table checks with the lane's own point reads and transactions."""

import argparse
from contextlib import closing, contextmanager
import importlib
import json
from pathlib import Path
import random
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402
import sqlite_pin  # noqa: E402

SQLite = driver.small_pass.registry("table")["sqlite"]
import table_clients  # noqa: E402
import table_engines  # noqa: E402


def plans(clients):
    # Two orders per customer. Integer-valued prices and balances stay exact in SQLite REAL.
    orders = {key: (key, key // 2, 100 + key) for key in range(100)}
    initial = {("orders", key): row for key, row in orders.items()}
    initial.update({("customer", key): (key, 1000 + key) for key in range(50)})
    reads = [[(key, [orders[key]]) for key in random.Random(i).sample(list(orders), 16)] for i in range(clients)]
    yield "read", initial, reads, initial
    for mode in ("disjoint", "hot"):
        expected = initial.copy()
        streams = []
        for i in range(clients):
            keys = random.Random(i).sample(range(16 * i, 16 * (i + 1)), 16) if mode == "disjoint" else [0] * 16
            streams.append([(key, None) for key in keys])
            for key in keys:
                _, customer, price = expected["orders", key]
                expected["orders", key] = (key, customer, price + 1)
                _, balance = expected["customer", customer]
                expected["customer", customer] = (customer, balance - 1)
        yield mode, initial, streams, expected


class Session(table_clients.Session):
    def all_rows(self):
        for table in ("orders", "customer"):
            for row in self.eng.query(f"SELECT * FROM {table}"):
                yield (table, row[0]), row

    def read(self, key):
        return self.op(key)

    def update(self, key, _):
        self.op(key)


def store(path, mode, initial):
    import sqlean

    if sqlean.sqlite_version != sqlite_pin.VERSION:
        raise RuntimeError(f"expected SQLite {sqlite_pin.VERSION}, got {sqlean.sqlite_version}")
    with closing(sqlean.connect(path)) as cx:
        cx.execute("PRAGMA journal_mode=WAL")
        cx.execute("CREATE TABLE orders (o_orderkey INTEGER PRIMARY KEY, o_custkey INTEGER, o_totalprice REAL)")
        cx.execute("CREATE TABLE customer (c_custkey INTEGER PRIMARY KEY, c_acctbal REAL)")
        cx.executemany(
            "INSERT INTO orders VALUES (?, ?, ?)", (row for (table, _), row in initial.items() if table == "orders")
        )
        cx.executemany(
            "INSERT INTO customer VALUES (?, ?)", (row for (table, _), row in initial.items() if table == "customer")
        )
        cx.commit()

    @contextmanager
    def connect():
        writes = mode != "read"
        eng = SQLite(durability="bounded")
        eng.path = str(path)
        eng.BUSY_TIMEOUT_S = driver.DEADLINE
        try:
            eng.client_connect(writes)
            settings = eng.settings()
            timeout = eng.query("PRAGMA busy_timeout")[0][0]
            if (
                settings["journal_mode"] != "WAL"
                or settings["synchronous"] != "NORMAL"
                or timeout != driver.DEADLINE * 1000
            ):
                raise RuntimeError(f"unexpected SQLite settings {settings}, busy_timeout={timeout}")
            workload = "read_modify_write" if writes else "point_read"
            yield Session(eng, workload), eng.cx
        finally:
            eng.close()

    return connect


def pilot(clients):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    importlib.import_module("table_cells")  # warm the lane's lazy import before any request starts
    for mode, initial, streams, expected in plans(clients):
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            connect = store(Path(temp) / "table.sqlite", mode, initial)
            result = driver.run_trial(connect, mode, initial, streams, expected)
        yield {
            "backend": "sqlite",
            "lane": "table",
            "client_model": "one thread per connection",
            "deadline_s": driver.DEADLINE,
            **result,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
