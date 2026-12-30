"""Untimed HumemDB indexed L2 reads on a fixed synthetic snapshot."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import random
import sys
import tempfile

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402
from vector_lane import containers, engines, scoring  # noqa: E402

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


def store(path, base, queries, truth, hits):
    import humemdb

    if humemdb.__version__ != humemdb_pin.VERSION:
        raise RuntimeError(f"expected {humemdb_pin.REQUIREMENT}, got {humemdb.__version__}")
    cfg = engines.Config(base.shape[1], "l2", 1, mem_gib=1, workdir=str(path.parent), path=str(path))
    builder = engines.HumemDB(cfg)
    builder.open()
    try:
        builder.load(base)
        builder.build_index()
    finally:
        builder.close()

    @contextmanager
    def connect():
        engine = engines.HumemDB(cfg)
        engine.open(existing=True)
        try:
            engine.cx.execute(f"PRAGMA busy_timeout={driver.DEADLINE * 1000}")
            if engine.cx.execute("PRAGMA busy_timeout").fetchone()[0] != driver.DEADLINE * 1000:
                raise RuntimeError("unexpected busy timeout")
            yield Session(engine, len(base), queries, truth, hits), engine.cx
        finally:
            # The lane's close checkpoints the WAL, which requires exclusive access.
            engine.cx.close()

    return connect


def pilot(clients):
    base, queries, truth, streams = plans(clients)
    initial = {i: row.tobytes() for i, row in enumerate(base)}
    truth = truth[: clients * REQUESTS]
    hits = [0] * len(truth)
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        connect = store(Path(temp) / "vec.db", base, queries, truth, hits)
        result = driver.run_trial(connect, "read", initial, streams, initial)
    recall = sum(hits) / (result["planned"] * scoring.K) if result["ok"] else None
    return {
        "backend": "humemdb",
        "version": humemdb_pin.VERSION,
        "lane": "vector",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "metric": "l2",
        "seed": SEED,
        "rows": len(base),
        "dimensions": base.shape[1],
        "recall10": recall,
        "recall_target": scoring.TARGET,
        **result,
        "ok": result["ok"] and recall >= scoring.TARGET,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clients", type=int, nargs="+", choices=driver.COUNTS, default=driver.COUNTS)
    args = parser.parse_args()
    containers.install_term_handlers()
    ok = True
    for count in args.clients:
        result = pilot(count)
        print(json.dumps(result), flush=True)
        ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
