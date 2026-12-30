"""Untimed document analytics on one shared embedded store of synthetic works."""

import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402
import sqlite_pin  # noqa: E402

ENGINES = driver.small_pass.registry("document")
import document_cells as cells  # noqa: E402
import document_data as data  # noqa: E402
import table_engines  # noqa: E402

VERSIONS = {"sqlite": sqlite_pin.VERSION, "humemdb": humemdb_pin.VERSION}
PROFILE = "smoke"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class Session:
    def __init__(self, engine, queries):
        self.engine = engine
        self.queries = queries

    def all_rows(self):
        # Both loaders store the original JSON text. Check every key and byte, including nulls.
        return self.engine.query("SELECT id, doc FROM works")

    def read(self, key):
        qid, binding, expected = self.queries[key]
        form = cells.forms_of(self.engine, qid)[0]
        actual = cells.call(self.engine, form, qid, binding)
        if not data.equal(actual, expected):
            raise ValueError(f"wrong answer for {key}")
        return True


def read_plan(params, clients):
    queries = {}
    for qid in cells.OLAP:
        count = 1 if qid in ("D12", "D14", "D17") else data.PROFILES[PROFILE]["K"]
        if len(params[qid]) != count or len(params["expected"][qid]) != count:
            raise ValueError(f"wrong binding or answer count for {qid}")
        for i, (binding, answer) in enumerate(zip(params[qid], params["expected"][qid], strict=True)):
            queries[qid, i] = (qid, binding, answer)
    keys = list(queries)
    streams = [[(key, True) for key in keys[i:] + keys[:i]] for i in range(clients)]
    return queries, streams


def store(root, backend, initial, queries):
    engine = ENGINES[backend]
    directory = root / "store"
    directory.mkdir()
    loader = engine(durability="bounded")
    try:
        loaded = loader.load(root, directory)
    finally:
        loader.close()
    if loaded["rows"] != {"works": len(initial)}:
        raise ValueError("wrong load count")

    @contextmanager
    def connect():
        client = engine(durability="bounded")
        client.path = str(directory / client.FILE)
        client.BUSY_TIMEOUT_S = driver.DEADLINE
        try:
            client.client_connect(False)
            settings = client.settings()
            timeout = client.query("PRAGMA busy_timeout")[0][0]
            if (
                settings["journal_mode"] != "WAL"
                or settings["synchronous"] != "NORMAL"
                or timeout != driver.DEADLINE * 1000
                or client.version() != f"{backend} {VERSIONS[backend]}"
            ):
                raise ValueError(f"unexpected {client.version()} settings: {settings}, timeout={timeout}")
            yield Session(client, queries), client.cx
        finally:
            client.close()

    return connect


def trial(root, backend, clients):
    root.mkdir()
    # Use the same synthetic load and insert pools as test_document_lanes.
    data.write_synthetic(root, 300, 100, seed=1)
    files = data.files_of(root, "load")
    params, _ = data.draw_params(files, data.files_of(root, "insert"), PROFILE, log=lambda _: None)
    initial = {key: raw.decode() for key, _, raw in data.iter_docs(files)}
    if len(initial) != params["works"]:
        raise ValueError("duplicate document ID")
    queries, streams = read_plan(params, clients)
    connect = store(root, backend, initial, queries)
    trace = []
    result = driver.run_trial(connect, "read", initial, streams, initial, trace=trace)
    observed = None
    try:
        with connect() as (session, _):
            observed = driver.snapshot(session)
    except Exception as exc:
        result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
    else:
        if observed != initial:
            result["errors"].append("reopened snapshot mismatch")
    reopened = observed == initial
    result["ok"] = result["ok"] and reopened and result["final_snapshots_verified"] == clients
    snapshot = {"works": len(initial), "sha256": digest(initial)}
    return {
        "backend": backend,
        "version": VERSIONS[backend],
        "lane": "document",
        "cell": "analytics",
        "profile": PROFILE,
        "generator_kind": "standin",
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "binding_counts": {qid: len(params[qid]) for qid in cells.OLAP},
        "answers_sha256": digest({qid: params["expected"][qid] for qid in cells.OLAP}),
        "initial": snapshot,
        "expected": snapshot,
        "observed": {"works": len(observed), "sha256": digest(observed)} if observed is not None else None,
        "reopened_verified": reopened,
        "trace": trace,
        **result,
    }


def pilot(clients, backend="sqlite"):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in VERSIONS:
        raise ValueError(f"unknown document analytics backend {backend}")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        result = trial(Path(temp) / "data", backend, clients)
    yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=VERSIONS, default="sqlite")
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
