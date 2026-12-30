"""Untimed G01-G05 reads on the graph lane's micro fixture with independent HumemDB connections."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import random
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402

HumemDB = driver.small_pass.registry("graph")["humemdb"]
import graph_cells  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engine_humemdb as humem  # noqa: E402
import table_engines  # noqa: E402

CELLS = ("G01", "G02", "G03", "G04", "G05")


def streams(graph, cell, clients):
    """Use distinct starts and answers so a swapped response cannot pass the check."""
    starts = sorted(graph.adj)
    random.Random(data.PARAM_SEED).shuffle(starts)
    oracle = getattr(graph, graph_cells.BY_ID[cell]["oracle"])
    seen = set()
    plans = []
    for start in starts:
        binding = (start,)
        if cell == "G02":
            binding += (graph.first[min(graph.adj[start])],)
        elif cell == "G03":
            if start == starts[0]:
                continue
            binding += (starts[0],)
        answer = oracle(*binding)
        if tuple(answer) in seen:
            continue
        seen.add(tuple(answer))
        plans.append([(binding, answer)])
        if len(plans) == clients:
            return plans
    raise ValueError(f"{cell}: insufficient distinct answers for {clients} clients")


def snapshot(tables):
    for table, rows in tables.items():
        for row in rows:
            yield (table, row[:2] if table in ("knows", "has_tag") else row[0]), row


class Session:
    def __init__(self, eng, cell):
        self.eng = eng
        self.cell = cell

    def all_rows(self):
        tables = {
            "person": self.eng.query("SELECT id, first_name, city FROM Person"),
            "knows": self.eng.query("SELECT src, dst, since FROM KNOWS"),
            "message": self.eng.query("SELECT id FROM Message"),
            "has_creator": self.eng.query("SELECT src, dst FROM HAS_CREATOR"),
            "tag": self.eng.query("SELECT id FROM Tag"),
            "has_tag": self.eng.query("SELECT src, dst FROM HAS_TAG"),
        }
        yield from snapshot(tables)

    def read(self, binding):
        return self.eng.cypher(self.cell, binding)


def store(root, cell):
    data.generate(root, "micro")
    tables = data.read_tables(root)
    expected = {
        **tables,
        "message": [(mid,) for mid, _ in tables["message"]],
        "has_creator": tables["message"],
    }
    initial = dict(snapshot(expected))
    loader = HumemDB(durability="bounded")
    try:
        loader.load(root, root)
    finally:
        loader.close()

    @contextmanager
    def connect():
        eng = HumemDB(durability="bounded")
        eng.path = str(root / eng.FILE)
        try:
            eng.client_connect(False)
            if eng.version() != f"humemdb {humem.PINNED}":
                raise RuntimeError(f"unexpected version {eng.version()}")
            settings = eng.settings()
            if settings["journal_mode"] != "WAL" or settings["synchronous"] != "NORMAL":
                raise RuntimeError(f"unexpected HumemDB settings {settings}")
            yield Session(eng, cell), eng.cx
        finally:
            eng.close()

    return connect, initial, data.Graph(tables)


def pilot(clients):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    for cell in CELLS:
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            connect, initial, graph = store(Path(temp), cell)
            plans = streams(graph, cell, clients)
            result = driver.run_trial(connect, "read", initial, plans, initial)
        yield {
            "backend": "humemdb",
            "version": humem.PINNED,
            "lane": "graph",
            "cell": cell,
            "profile": "micro",
            "client_model": "one thread per connection",
            "deadline_s": driver.DEADLINE,
            "bindings": [stream[0][0] for stream in plans],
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
