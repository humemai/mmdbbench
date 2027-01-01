"""Untimed SNB Interactive and BI reads on a shared embedded micro graph."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as driver  # noqa: E402

driver.small_pass.registry("graph")
import graph_engines  # noqa: E402
import graph_snb as snb  # noqa: E402
import humemdb_pin  # noqa: E402
import graph_snb_bi as bi  # noqa: E402
import table_engines  # noqa: E402

VERSIONS = {"humemdb": humemdb_pin.SNB_VERSION, "ladybugdb": "0.24.1"}  # Ladybug pin in build_images.sh
PROFILE = "micro"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def read_plan(params, golden, clients, ids=snb.sd.READS):
    queries = {}
    for qid in ids:
        if not params.get(qid) or len(params[qid]) != len(golden.get(qid, ())):
            raise ValueError(f"missing or unmatched bindings for {qid}")
        for i, pair in enumerate(zip(params[qid], golden[qid], strict=True)):
            queries[qid, i] = pair
    keys = list(queries)
    streams = [[(key, True) for key in keys[i:] + keys[:i]] for i in range(clients)]
    return queries, streams


def source_snapshot(source):
    """Keep concrete labels and directed endpoint pairs, including repeated edges."""
    rows = {name: sorted(r[0] for r in snb.sd.rows(source, name)) for name in snb.sd.NODES}
    for name, *_ in snb.sd.EDGES:
        rows[name] = sorted(tuple(r[:2]) for r in snb.sd.rows(source, name))
    return rows


class Session:
    def __init__(self, engine, queries):
        self.engine = engine
        self.queries = queries

    def read(self, key):
        qid, _ = key
        binding, expected = self.queries[key]
        method = self.engine.form(qid) if qid.startswith("BI") else "cypher"
        actual = getattr(self.engine, method)(qid, binding)
        if not self.engine.equal(actual, expected):
            raise ValueError(f"wrong answer for {key}")
        return True

    def all_rows(self):
        # HumemDB has a table for each type and pair of labels. Ladybug groups relationships by type.
        for name in snb.sd.NODES:
            if self.engine.name == "humemdb":
                rows = self.engine.query(f"SELECT id FROM {name}")
            else:
                rows = self.engine._rows(f"MATCH (n:{name}) RETURN n.id")
            yield name, sorted(r[0] for r in rows)
        for name, rel, src, dst, _ in snb.sd.EDGES:
            if self.engine.name == "humemdb":
                rows = self.engine.query(f"SELECT src, dst FROM {snb.HUMEM_TABLE[name]}")
            else:
                rows = self.engine._rows(f"MATCH (a:{src})-[:{rel}]->(b:{dst}) RETURN a.id,b.id")
            yield name, sorted(tuple(r) for r in rows)


def engine_options():
    cpus = ",".join(map(str, sorted(os.sched_getaffinity(0))))
    return dict(cpus=cpus, mem_gb=1, durability="bounded")


@contextmanager
def connections(directory, backend, queries, engine):
    options = engine_options()
    path = str(directory / engine.FILE)

    @contextmanager
    def connect():
        client = engine(**options)
        try:
            if backend == "ladybugdb":
                client.cx = shared.lb.Connection(shared.db)
            else:
                client.path = path
                client.client_connect(False)
                settings = client.settings()
                if settings["journal_mode"] != "WAL" or settings["synchronous"] != "NORMAL":
                    raise ValueError(f"unexpected HumemDB settings {settings}")
            yield Session(client, queries), client.cx
        finally:
            if backend == "ladybugdb" and client.cx is not None:
                client.cx.close()
            client.close()

    if backend == "humemdb":
        yield connect
        return

    shared = engine(**options)
    shared._db(path, read_only=True)
    try:
        shared.cx.close()
        shared.cx = None
        yield connect
    finally:
        shared.db.close()
        shared.close()


def snapshot_summary(rows):
    return {"counts": {name: len(values) for name, values in rows.items()}, "sha256": digest(rows)}


def positive_plan(source, root, backend):
    reference = bi.ENGINES["sqlite"](**engine_options())
    try:
        store = root / "reference"
        reference.load(str(source), str(store))
        reference.open(str(store), str(root / "verify"), False)
        cases = bi.positive_bindings(reference, include_bi20=True)
        answers = {q: reference.sql(q, p) for q, p in cases.items()}
        for q, rows in answers.items():
            if not rows:
                raise ValueError(f"empty positive reference for {q}")
        return {q: [p] for q, p in cases.items()}, {q: [rows] for q, rows in answers.items()}
    finally:
        reference.close()


def trial(root, backend, clients, suite="interactive"):
    cores = driver.hostjob.cell_cores()
    root.mkdir()
    source = root / "source"
    source.mkdir()
    directory = root / "store"
    directory.mkdir()
    snb.add_reference(graph_engines.GraphSQLite)
    lane = {"interactive": snb, "bi": bi, "bi-positive": bi}[suite]
    if lane is bi:
        bi.add_reference(graph_engines.GraphSQLite)
    lane.generate(source, PROFILE)
    engine = lane.ENGINES[backend]
    if suite == "bi-positive":
        params, golden = positive_plan(source, root, backend)
        ids = list(params)
        forms = {q: engine.form(q) for q in ids}
        excluded = []
        cell = "Nonempty BI controls: " + ", ".join(ids)
    elif lane is bi:
        params, golden = lane.draw_params(source, root)
        excluded = list(driver.BI_EXCLUDED[backend])
        ids = [q for q in bi.IDS if q not in excluded]
        for q in ids:
            if len(params.get(q, ())) != bi.PER_STANDIN:
                raise ValueError(f"incomplete micro bindings for {q}")
        forms = {q: engine.form(q) for q in ids}
        cell = "BI1-BI20 except " + ", ".join(excluded)
    else:
        params, golden = lane.draw_params(source, root)
        excluded = []
        ids = snb.sd.READS
        forms = {q: "sql" if backend == "humemdb" and q == "IC14" else "cypher" for q in ids}
        cell = "IC1-IC14, IS1-IS7"
    queries, streams = read_plan(params, golden, clients, ids)
    initial = source_snapshot(source)
    loader = engine(**engine_options())
    try:
        package = "ladybug" if backend == "ladybugdb" else backend
        if loader.version() != f"{package} {VERSIONS[backend]}":
            raise ValueError(f"unexpected version {loader.version()}")
        loader.load(source, directory)
    finally:
        loader.close()

    trace = []
    with connections(directory, backend, queries, engine) as connect:
        result = driver.run_trial(connect, "read", initial, streams, initial, trace=trace)
    observed = None
    try:
        with connections(directory, backend, queries, engine) as connect, connect() as (session, _):
            observed = driver.snapshot(session)
    except Exception as exc:
        result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
    else:
        if observed != initial:
            result["errors"].append("reopened snapshot mismatch")
    reopened = observed == initial
    result["ok"] = result["ok"] and reopened and result["final_snapshots_verified"] == clients
    snapshot = snapshot_summary(initial)
    return {
        "backend": backend,
        "version": VERSIONS[backend],
        "lane": "graph_snb_bi" if lane is bi else "graph_snb",
        "cell": cell,
        "suite": suite,
        "excluded_queries": excluded,
        "profile": PROFILE,
        "generator_kind": "standin",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "worker_pool_threads": cores if backend == "ladybugdb" else None,
        "forms": forms,
        "binding_counts": {q: len(params[q]) for q in ids},
        "reference_rows": {q: [len(answer) for answer in golden[q]] for q in ids},
        "bindings_sha256": digest({q: params[q] for q in ids}),
        "answers_sha256": digest({q: golden[q] for q in ids}),
        "snapshot_scope": "concrete node IDs and directed edge endpoints by source file, with multiplicity",
        "initial": snapshot,
        "expected": snapshot,
        "observed": snapshot_summary(observed) if observed is not None else None,
        "reopened_verified": reopened,
        "trace": trace,
        **result,
    }


def pilot(clients, backend="humemdb", suite="interactive"):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in VERSIONS:
        raise ValueError(f"unknown SNB backend {backend}")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        result = trial(Path(temp) / "data", backend, clients, suite)
    yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=VERSIONS, default="humemdb")
    parser.add_argument("--suite", choices=("interactive", "bi", "bi-positive"), default="interactive")
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.backend, args.suite):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
