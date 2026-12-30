"""Untimed G01-G09 or LSQB reads with independent connections to one embedded graph."""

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
import graph_lsqb as lsqb  # noqa: E402
import table_engines  # noqa: E402

CELLS = ("G01", "G02", "G03", "G04", "G05")
ANALYTICS = "G06-G09"
LSQB = "LSQB1-LSQB9"


def streams(graph, cell, clients):
    """Vary the starting vertex for point reads and the query order for analytics."""
    if cell in (ANALYTICS, LSQB):
        # These queries have no parameters. Every client runs the same work.
        if cell == LSQB:
            queries = lsqb.IDS
            answers = graph
        else:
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


def lsqb_fixture(root, backend):
    """Derive physical snapshots from the source rows, including duplicate edges."""
    lsqb.generate(root, "smoke")
    nodes, edges = lsqb.read_data(root)
    if backend == "ladybugdb":
        nodes["Message"] = [i for label in lsqb.MESSAGES for i in nodes[label]]
        nodes = {name: nodes[name] for name in lsqb.LB_NODES}
        rels = {name: [pair for f in files for pair in edges[f]] for name, (_, _, files) in lsqb.LB_RELS.items()}
    else:
        rels = {lsqb.humem_rel(t, a, b): edges[f] for f, t, a, b in lsqb.EDGES}
    expected = {name: sorted((i,) for i in ids) for name, ids in nodes.items()}
    expected.update({name: sorted(pairs) for name, pairs in rels.items()})
    _, golden = lsqb.draw_params(root)
    return expected, {q: golden[q][0] for q in lsqb.IDS}


class LsqbSession:
    def __init__(self, eng, backend):
        self.eng = eng
        self.backend = backend

    def all_rows(self):
        if self.backend == "ladybugdb":
            for name in lsqb.LB_NODES:
                yield name, sorted(self.eng._rows(f"MATCH (n:{name}) RETURN n.id"))
            for name, (src, dst, _) in lsqb.LB_RELS.items():
                query = f"MATCH (a:{src})-[:{name}]->(b:{dst}) RETURN a.id,b.id"
                yield name, sorted(self.eng._rows(query))
        else:
            for name in lsqb.NODES:
                yield name, sorted(self.eng.query(f"SELECT id FROM {name}"))
            for _, t, a, b in lsqb.EDGES:
                name = lsqb.humem_rel(t, a, b)
                yield name, sorted(self.eng.query(f"SELECT src, dst FROM {name}"))

    def read(self, query):
        if self.backend == "ladybugdb":
            return self.eng.cypher(query, ())
        return self.eng.cypher_per_pair(query, ())


@contextmanager
def ladybug_store(root, cell):
    import ladybug

    initial, graph = lsqb_fixture(root, "ladybugdb") if cell == LSQB else fixture(root)
    engine = (lsqb.ENGINES if cell == LSQB else ENGINES)["ladybugdb"]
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
                session = LsqbSession(eng, "ladybugdb") if cell == LSQB else LadybugSession(eng, cell)
                yield session, eng.cx
            finally:
                eng.cx.close()

        yield connect, initial, graph
    finally:
        db.close()
        loader.close()


def store(root, cell):
    initial, graph = lsqb_fixture(root, "humemdb") if cell == LSQB else fixture(root)
    engine = lsqb.ENGINES["humemdb"] if cell == LSQB else HumemDB
    loader = engine(durability="bounded")
    try:
        loader.load(root, root)
    finally:
        loader.close()

    @contextmanager
    def connect():
        eng = engine(durability="bounded")
        eng.path = str(root / eng.FILE)
        try:
            eng.client_connect(False)
            if eng.version() != f"humemdb {humem.PINNED}":
                raise RuntimeError(f"unexpected version {eng.version()}")
            settings = eng.settings()
            if settings["journal_mode"] != "WAL" or settings["synchronous"] != "NORMAL":
                raise RuntimeError(f"unexpected HumemDB settings {settings}")
            session = LsqbSession(eng, "humemdb") if cell == LSQB else Session(eng, cell)
            yield session, eng.cx
        finally:
            eng.close()

    return connect, initial, graph


def pilot(clients, backend="humemdb", *, suite="base"):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in ("humemdb", "ladybugdb"):
        raise ValueError(f"unknown graph pilot backend {backend}")
    release = version("ladybug") if backend == "ladybugdb" else humem.PINNED
    if suite not in ("base", "lsqb"):
        raise ValueError(f"unknown graph suite {suite}")
    cells = (LSQB,) if suite == "lsqb" else (*CELLS, ANALYTICS)
    for cell in cells:
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            root = Path(temp)
            opened = ladybug_store(root, cell) if backend == "ladybugdb" else nullcontext(store(root, cell))
            with opened as (connect, initial, graph):
                plans = streams(graph, cell, clients)
                result = driver.run_trial(connect, "read", initial, plans, initial)
        yield {
            "backend": backend,
            "version": release,
            "lane": "graph_lsqb" if cell == LSQB else "graph",
            "cell": cell,
            "profile": "smoke" if cell == LSQB else "micro",
            "form": "cypher_per_pair" if cell == LSQB and backend == "humemdb" else "cypher",
            "client_model": "one thread per connection",
            "deadline_s": driver.DEADLINE,
            **(
                {"query_order": [[q for q, _ in stream] for stream in plans]}
                if cell in (ANALYTICS, LSQB)
                else {"bindings": [stream[0][0] for stream in plans]}
            ),
            **result,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("base", "lsqb"), default="base")
    parser.add_argument("--backend", choices=("humemdb", "ladybugdb"), default="humemdb")
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.backend, suite=args.suite):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
