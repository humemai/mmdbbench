"""Untimed indexed L2 reads and write visibility on synthetic snapshots."""

import argparse
from contextlib import ExitStack, contextmanager
import json
from pathlib import Path
from queue import SimpleQueue
import random
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402
from vector_lane import changes, containers, engines, scoring, vec1_ext  # noqa: E402

REQUESTS = 16
SEED = 3


def plans(clients):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    rng = np.random.default_rng(SEED)
    base = rng.standard_normal((128, 128), dtype=np.float32)
    queries = rng.standard_normal((max(driver.COUNTS) * REQUESTS, base.shape[1]), dtype=np.float32)
    # Score the original rows exhaustively before any client opens the index.
    truth = []
    for query in queries:
        scores = scoring.exact_scores_matrix("l2", base, query)
        cutoff = np.partition(scores, scoring.K - 1)[scoring.K - 1]
        truth.append(set(np.flatnonzero(scores <= cutoff)))
    streams = []
    for client in range(clients):
        keys = list(range(client * REQUESTS, (client + 1) * REQUESTS))
        random.Random(SEED + client).shuffle(keys)
        streams.append([(key, True) for key in keys])
    return base, queries, truth, streams


class Session:
    def __init__(self, engine, rows, queries, truth, hits):
        self.rows = rows
        self.engine = engine
        self.queries = queries
        self.truth = truth
        self.hits = hits

    def all_rows(self):
        yield from self.engine.cx.execute("SELECT id, embedding FROM vec").fetchall()

    def read(self, key):
        ids = self.engine.search(self.queries[key], scoring.K)
        if len(ids) != scoring.K or len(set(ids)) != scoring.K or any(not 0 <= i < self.rows for i in ids):
            raise ValueError(f"invalid top-{scoring.K} for query {key}: {ids}")
        answer = set(ids)
        hits = len(self.truth[key] & answer)
        # A single swapped response can leave the trial's mean recall above target.
        if any(len(other & answer) > hits for other in self.truth):
            raise ValueError(f"query {key} matched a different query better")
        self.hits[key] = hits
        return True


def build(engine, cfg, base):
    builder = engine(cfg)
    builder.open()
    try:
        builder.load(base)
        builder.build_index()
    finally:
        builder.close()


def store(cfg, base):
    import humemdb

    if humemdb.__version__ != humemdb_pin.VERSION:
        raise RuntimeError(f"expected {humemdb_pin.REQUIREMENT}, got {humemdb.__version__}")
    build(engines.HumemDB, cfg, base)

    @contextmanager
    def connect():
        engine = engines.HumemDB(cfg)
        engine.open(existing=True)
        try:
            engine.cx.execute(f"PRAGMA busy_timeout={driver.DEADLINE * 1000}")
            if engine.cx.execute("PRAGMA busy_timeout").fetchone()[0] != driver.DEADLINE * 1000:
                raise RuntimeError("unexpected busy timeout")
            yield engine
        finally:
            # The lane's close checkpoints the WAL, which requires exclusive access.
            engine.cx.close()

    return connect


def vec1_store(stack, cfg, clients, base):
    import apsw

    if apsw.apswversion() != vec1_ext.APSW_VERSION:
        raise RuntimeError(f"expected apsw {vec1_ext.APSW_VERSION}, got {apsw.apswversion()}")
    build(engines.SqliteVec1, cfg, base)
    # open() sets WAL mode. Concurrent journal setup can fail before the first search.
    # Give each thread its own prepared connection, without locking the queries.
    pool = SimpleQueue()
    for _ in range(clients):
        engine = engines.SqliteVec1(cfg)
        engine.open(existing=True)
        stack.callback(engine.cx.close)
        engine.cx.set_busy_timeout(driver.DEADLINE * 1000)
        pool.put(engine)

    @contextmanager
    def connect():
        yield pool.get_nowait()

    return connect


def setup(backend, stack, cfg, clients, base):
    if backend == "sqlite_vec1":
        return vec1_store(stack, cfg, clients, base), vec1_ext.SQLITE_VERSION, 1.0
    if backend == "humemdb":
        return store(cfg, base), humemdb_pin.VERSION, scoring.TARGET
    raise ValueError(f"unknown vector pilot backend {backend}")


def pilot(clients, backend="humemdb", cache=None):
    base, queries, truth, streams = plans(clients)
    initial = {i: row.tobytes() for i, row in enumerate(base)}
    truth = truth[: clients * REQUESTS]
    hits = [0] * len(truth)
    with tempfile.TemporaryDirectory(dir="/tmp") as temp, ExitStack() as stack:
        cfg = engines.Config(base.shape[1], "l2", 1, mem_gib=1, workdir=cache or temp, path=str(Path(temp) / "vec.db"))
        factory, version, target = setup(backend, stack, cfg, clients, base)

        @contextmanager
        def connect():
            with factory() as engine:
                yield Session(engine, len(base), queries, truth, hits), engine.cx

        result = driver.run_trial(connect, "read", initial, streams, initial)
    recall = sum(hits) / (result["planned"] * scoring.K) if result["ok"] else None
    return {
        "backend": backend,
        "version": version,
        "lane": "vector",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "metric": "l2",
        "seed": SEED,
        "rows": len(base),
        "dimensions": base.shape[1],
        "recall10": recall,
        "recall_target": target,
        **result,
        "ok": result["ok"] and recall >= target,
    }


OPERATIONS = ("add", "replace", "delete")


def verify_index(engine, rows, probes, target):
    """Probe every changed ID from the same committed snapshot, including its old location."""
    keys = np.array(list(rows))
    base = np.stack([np.frombuffer(blob, dtype=np.float32) for blob in rows.values()])
    hits = 0
    for key, query in probes:
        scores = scoring.exact_scores_matrix("l2", base, query)
        cutoff = np.partition(scores, scoring.K - 1)[scoring.K - 1]
        truth = set(keys[scores <= cutoff])
        ids = engine.search(query, scoring.K)
        if len(ids) != scoring.K or len(set(ids)) != scoring.K or not set(ids) <= rows.keys():
            raise ValueError(f"invalid live top-{scoring.K} for {key}: {ids}")
        if rows.get(key) == query.tobytes() and ids[0] != key:
            raise ValueError(f"missing self match for {key}: {ids}")
        if key is not None and key not in truth and ids[0] == key:
            raise ValueError(f"unexpected first neighbor at old location for {key}")
        hits += len(truth.intersection(ids))
    recall = hits / (scoring.K * len(probes))
    if recall < target:
        raise ValueError(f"visibility recall {recall} below {target}")
    return recall


class Writer:
    def __init__(self, engine, backend, operation, initial, expected, probes, target, recalls):
        self.engine = engine
        self.writer = changes.FORMS[backend](engine)
        self.writer.prepare()
        self.operation = operation
        self.rows = initial
        self.expected = expected
        self.probes = probes
        self.target = target
        self.recalls = recalls

    def all_rows(self):
        recall = verify_index(self.engine, self.rows, self.probes, self.target)
        if self.rows is self.expected:
            self.recalls.append(recall)
        return self.engine.cx.execute("SELECT id, embedding FROM vec").fetchall()

    def update(self, key, value):
        if self.operation == "delete":
            self.writer.delete(key)
        else:
            getattr(self.writer, self.operation)(key, value)
        self.rows = self.expected


def visibility(clients, backend, operation, cache=None):
    if operation not in OPERATIONS:
        raise ValueError(operation)
    base, queries, _, _ = plans(clients)
    initial = {i: row.tobytes() for i, row in enumerate(base)}
    expected = initial.copy()
    probes, streams, recalls = [], [], []
    for i in range(clients):
        key = len(base) + i if operation == "add" else i
        if key in initial:
            probes.append((key, base[key]))
        if operation == "delete":
            del expected[key]
        else:
            probes.append((key, queries[i]))
            expected[key] = queries[i].tobytes()
        streams.append([(key, queries[i])])
    # Keep the recall denominator fixed across client counts and operations.
    probes.extend((None, query) for query in queries[len(probes) : REQUESTS])

    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        cfg = engines.Config(base.shape[1], "l2", 1, mem_gib=1, workdir=cache or temp, path=str(Path(temp) / "vec.db"))
        with ExitStack() as stack:
            factory, version, target = setup(backend, stack, cfg, clients, base)

            @contextmanager
            def connect():
                with factory() as engine:
                    yield Writer(engine, backend, operation, initial, expected, probes, target, recalls), engine.cx

            result = driver.run_trial(connect, operation, initial, streams, expected)

        reopened = verified = None
        if result["successful"] == result["planned"]:
            verified = False
            try:
                engine = (engines.SqliteVec1 if backend == "sqlite_vec1" else engines.HumemDB)(cfg)
                engine.open(existing=True)
                try:
                    reopened = verify_index(engine, expected, probes, target)
                    rows = engine.cx.execute("SELECT id, embedding FROM vec").fetchall()
                    if len(rows) != len(expected) or dict(rows) != expected:
                        raise ValueError("reopened snapshot mismatch")
                finally:
                    engine.cx.close()
                verified = True
            except Exception as exc:
                result["errors"].append(f"reopen: {exc}")
                result["ok"] = False
    return {
        "backend": backend,
        "version": version,
        "lane": "vector",
        "metric": "l2",
        "seed": SEED,
        "deadline_s": driver.DEADLINE,
        "probes_per_snapshot": len(probes),
        "final_recall10": sorted(recalls),
        "recall_target": target,
        "reopened_recall10": reopened,
        "reopened_verified": verified,
        **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("humemdb", "sqlite_vec1"), default="humemdb")
    parser.add_argument("--clients", type=int, nargs="+", choices=driver.COUNTS, default=driver.COUNTS)
    parser.add_argument("--changes", action="store_true", help="check disjoint writes instead of static reads")
    args = parser.parse_args()
    containers.install_term_handlers()
    ok = True
    with tempfile.TemporaryDirectory() as cache:
        for count in args.clients:
            for op in OPERATIONS if args.changes else (None,):
                result = visibility(count, args.backend, op, cache) if op else pilot(count, args.backend, cache)
                print(json.dumps(result), flush=True)
                ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
