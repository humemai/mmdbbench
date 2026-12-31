"""Untimed time-series stand-in checks on a shared embedded store."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402
import sqlite_pin  # noqa: E402

ENGINES = driver.small_pass.registry("time_series")
import table_engines  # noqa: E402
import time_series_cells as cells  # noqa: E402
import time_series_data as data  # noqa: E402

VERSIONS = {"sqlite": sqlite_pin.VERSION, "humemdb": humemdb_pin.VERSION}
PROFILES = {"read": "smoke", "append": "micro"}


@dataclass(frozen=True)
class CountCheck:
    sql: str
    before: tuple
    after: tuple

    def run(self, engine):
        (row,) = engine.fetch(self.sql)
        if tuple(row) == self.before:
            return "before"
        if tuple(row) == self.after:
            return "after"
        raise ValueError(f"unexpected counts during append: {tuple(row)}")


class Session:
    def __init__(self, engine, queries):
        self.engine = engine
        self.queries = queries

    def all_rows(self):
        return self.engine.state_digests().items()

    def read(self, key):
        qid, binding, expected = self.queries[key]
        spec = data.QUERIES[qid]
        form = cells.forms_of(self.engine, qid)[0]
        actual = cells.call(self.engine, form, qid, binding)
        if not data.equal(actual, expected, spec["compare"], spec["key"]):
            raise ValueError(f"wrong answer for {key}")
        return True

    def update(self, key, step):
        if isinstance(step, CountCheck):
            return step.run(self.engine)
        self.engine.append_step(step)
        return "append"


def read_plan(files, profile, clients):
    settings = data.PROFILES[profile]
    params, answers = data.draw_params(files, profile, settings["interval"], log=lambda _: None)
    if data.answers_sha256(answers) != params["answers_sha256"]:
        raise ValueError("answer digest mismatch")
    queries = {}
    for qid in data.QUERY_IDS:
        count = 1 if data.QUERIES[qid]["kind"] == "last" else settings["K"]
        if len(params[qid]) != count:
            raise ValueError(f"wrong binding count for {qid}")
        for i, (binding, answer) in enumerate(zip(params[qid], answers[qid], strict=True)):
            queries[qid, i] = (qid, binding, answer)
    keys = list(queries)
    streams = [[(key, True) for key in keys[i:] + keys[:i]] for i in range(clients)]
    return queries, streams, params["answers_sha256"]


def append_plan(root, manifest, schema, profile, clients):
    settings = data.PROFILES[profile]
    # The untimed check includes the warm steps in the verified plan.
    n = settings["append_warm"] + settings["append_steps"]
    data.make_append(root, manifest, n)
    files = data.files_of(root, "append")
    append_schema, steps = data.read_steps(files)
    if append_schema.to_json() != schema.to_json() or len(steps) != n:
        raise ValueError("append schema or step count mismatch")
    start = data.parse_iso(manifest["generator"]["timestamp_end"])
    interval = data.parse_interval(settings["interval"])
    for i, step in enumerate(steps):
        if step.keys() != schema.m.keys():
            raise ValueError(f"missing measurement in step {i}")
        for name, rows in step.items():
            time_column = schema.columns(name).index("time")
            if len(rows) != settings["scale"] or any(row[time_column] != start + i * interval for row in rows):
                raise ValueError(f"partial or misplaced step {i} for {name}")
    # Disjoint whole steps, with no constraint on the commit order across clients.
    streams = [[(j, steps[j]) for j in range(i, n, clients)] for i in range(clients)]
    return streams, data.table_digests(data.files_of(root) + files)


def ordered_plan(files, streams, expected):
    # One SQL statement gives a single snapshot even when the writer commits between table scans.
    names = sorted(expected)
    sql = "SELECT " + ", ".join(f'(SELECT COUNT(*) FROM "{m}")' for m in names)
    digests = {name: data.TableDigest() for name in names}
    for name, row in data.read_points(files):
        digests[name].add(row)
    ordered = [[] for _ in streams]
    checkpoints = []
    for key, step in sorted(item for stream in streams for item in stream):
        before = tuple(digests[name].n for name in names)
        for name, rows in step.items():
            for row in rows:
                digests[name].add(row)
        counts = CountCheck(sql, before, tuple(digests[name].n for name in names))
        for client, stream in enumerate(ordered):
            stream.append((key, step if client == key % len(ordered) else counts))
        checkpoints.append({name: digest.to_json() for name, digest in digests.items()})
    if checkpoints[-1] != expected:
        raise ValueError("ordered append plan does not match the input files")
    return ordered, checkpoints


def store(root, backend, mode, schema, initial, queries):
    engine = ENGINES[backend]
    directory = root / "store"
    directory.mkdir()
    loader = engine(durability="bounded")
    try:
        loaded = loader.load(root, directory)
    finally:
        loader.close()
    if loaded["rows"] != {name: table["rows"] for name, table in initial.items()}:
        raise ValueError("wrong load counts")

    @contextmanager
    def connect():
        client = engine(durability="bounded")
        client.schema = schema
        client.path = str(directory / client.FILE)
        client.BUSY_TIMEOUT_S = driver.DEADLINE
        try:
            client.client_connect(mode in ("append", "ordered"))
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


def trial(root, backend, mode, clients):
    root.mkdir()
    profile = PROFILES["append" if mode == "ordered" else mode]
    settings = data.PROFILES[profile]
    manifest = data.generate(root, settings["scale"], interval=settings["interval"], standin=True)
    files = data.files_of(root)
    schema, _, _ = data.prepare_batches(files, settings["batch_points"])
    initial = manifest["tables"]
    if initial != data.table_digests(files):
        raise ValueError("load digest mismatch")
    checkpoints = None
    if mode == "read":
        queries, streams, answer_hash = read_plan(files, profile, clients)
        expected = initial
    else:
        streams, expected = append_plan(root, manifest, schema, profile, clients)
        if mode == "ordered":
            streams, checkpoints = ordered_plan(files, streams, expected)
        queries = answer_hash = None

    connect = store(root, backend, mode, schema, initial, queries)
    trace = []
    result = driver.run_trial(connect, mode, initial, streams, expected, trace=trace, checkpoints=checkpoints)
    observed = reopened = None
    # A stopped client may have committed only part of its stream. The full plan no longer predicts the state.
    if result["successful"] == result["planned"]:
        reopened = False
        try:
            with connect() as (session, _):
                observed = driver.snapshot(session)
        except Exception as exc:
            result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
        else:
            reopened = observed == expected
            if not reopened:
                result["errors"].append("reopened snapshot mismatch")
    result["ok"] = result["ok"] and reopened is True and result["final_snapshots_verified"] == clients
    return {
        "backend": backend,
        "version": VERSIONS[backend],
        "lane": "time_series",
        "cell": mode,
        "profile": profile,
        "generator_kind": manifest["generator"]["kind"],
        "client_model": "one thread per connection",
        "deadline_s": driver.DEADLINE,
        "answers_sha256": answer_hash,
        "initial": initial,
        "expected": expected,
        "observed": observed,
        "reopened_verified": reopened,
        "trace": trace,
        **result,
    }


def pilot(clients, backend="sqlite", *, ordered=False):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    if backend not in VERSIONS:
        raise ValueError(f"unknown time-series pilot backend {backend}")
    for mode in ("ordered",) if ordered else PROFILES:
        with tempfile.TemporaryDirectory(dir="/tmp") as temp:
            result = trial(Path(temp) / "data", backend, mode, clients)
        yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=VERSIONS, default="sqlite")
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    parser.add_argument("--ordered", action="store_true", help="Run only the ordered append and visibility check.")
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        for result in pilot(count, args.backend, ordered=args.ordered):
            print(json.dumps(result), flush=True)
            ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
