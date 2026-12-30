"""Untimed G01-G09 reads with independent connections to one embedded graph."""

import argparse
from contextlib import contextmanager, nullcontext
from importlib.metadata import version
import json
import os
from pathlib import Path
import random
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402

ENGINES = driver.small_pass.registry("graph")
HumemDB = ENGINES["humemdb"]
import graph_cells  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engine_humemdb as humem  # noqa: E402
import table_engines  # noqa: E402

CELLS = ("G01", "G02", "G03", "G04", "G05")
ANALYTICS = "G06-G09"


def streams(graph, cell, clients):
    """Vary the starting vertex for point reads and the query order for analytics."""
    if cell == ANALYTICS:
        # These queries have no parameters. Every client runs the same work.
        queries = graph_cells.OLAP
        answers = {q: getattr(graph, graph_cells.BY_ID[q]["oracle"])() for q in queries}
        return [[(q, answers[q]) for q in queries[i:] + queries[:i]] for i in range(clients)]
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
        if self.cell == ANALYTICS:
            return self.eng.cypher(binding, ())
        return self.eng.cypher(self.cell, binding)


class LadybugSession(Session):
    def all_rows(self):
        query = self.eng._rows
        yield from snapshot(
            {
                "person": query("MATCH (p:Person) RETURN p.id,p.first_name,p.city"),
                "knows": query("MATCH (p:Person)-[r:KNOWS]->(q:Person) RETURN p.id,q.id,r.since"),
                "message": query("MATCH (m:Message) RETURN m.id"),
                "has_creator": query("MATCH (m:Message)-[:HAS_CREATOR]->(p:Person) RETURN m.id,p.id"),
                "tag": query("MATCH (t:Tag) RETURN t.id"),
                "has_tag": query("MATCH (m:Message)-[:HAS_TAG]->(t:Tag) RETURN m.id,t.id"),
            }
        )


def fixture(root):
    data.generate(root, "micro")
    tables = data.read_tables(root)
    expected = {
        **tables,
        "message": [(mid,) for mid, _ in tables["message"]],
        "has_creator": tables["message"],
    }
    return dict(snapshot(expected)), data.Graph(tables)


@contextmanager
def ladybug_store(root, cell):
    import ladybug

    initial, graph = fixture(root)
    engine = ENGINES["ladybugdb"]
    # The adapter sizes its worker pool from the cell quota within this placement.
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))))
    loader = engine(cpus=cpus, mem_gb=1)
    try:
        loader.load(root, root)
    finally:
        loader.close()
    loader._db(str(root / loader.FILE), read_only=True)
    db = loader.db
    try:
        loader.cx.close()
        loader.cx = None

        @contextmanager
        def connect():
            eng = engine(cpus=cpus, mem_gb=1)
            eng.cx = ladybug.Connection(db)
            try:
                yield LadybugSession(eng, cell), eng.cx
            finally:
                eng.cx.close()

        yield connect, initial, graph
    finally:
        db.close()
        loader.close()


def store(root, cell):
    initial, graph = fixture(root)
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

    return connect, initial, graph


def pilot(clients, backend="humemdb"):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in ("humemdb", "ladybugdb"):
        raise ValueError(f"unknown graph pilot backend {backend}")
    release = version("ladybug") if backend == "ladybugdb" else humem.PINNED
    for cell in (*CELLS, ANALYTICS):
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            root = Path(temp)
            opened = ladybug_store(root, cell) if backend == "ladybugdb" else nullcontext(store(root, cell))
            with opened as (connect, initial, graph):
                plans = streams(graph, cell, clients)
                result = driver.run_trial(connect, "read", initial, plans, initial)
        yield {
            "backend": backend,
            "version": release,
            "lane": "graph",
            "cell": cell,
            "profile": "micro",
            "client_model": "one thread per connection",
            "deadline_s": driver.DEADLINE,
            **(
                {"query_order": [[q for q, _ in stream] for stream in plans]}
                if cell == ANALYTICS
                else {"bindings": [stream[0][0] for stream in plans]}
            ),
            **result,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("humemdb", "ladybugdb"), default="humemdb")
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.backend):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
