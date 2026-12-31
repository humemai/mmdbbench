"""Untimed embedded document checks with independent clients on one shared store."""

import argparse
from contextlib import contextmanager
from functools import partial
import gzip
import json
from pathlib import Path
import random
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


def fixture(root):
    data.write_synthetic(root, 256, 32, seed=data.SEED, parts=1)
    load = data.files_of(root, "load")
    works = {key: doc for key, doc, _ in data.iter_docs(load)}
    # The generator creates at most three authors per work. Give the first
    # work four distinct authors so each hot writer owns one array position.
    first = next(iter(works.values()))
    first["authorships"] = [doc["authorships"][0].copy() for doc in works.values() if doc["authorships"]][:4]
    for author in first["authorships"][1:]:
        author["author_position"] = "middle"
    with gzip.open(load[0], "wt", encoding="utf-8") as out:
        for doc in works.values():
            out.write(json.dumps(doc) + "\n")
    data.write_manifest(root)
    absent = [key for key, _, _ in data.iter_docs(data.files_of(root, "insert"))]
    return works, absent


def canonical(doc, prefix=None):
    # Concurrent appends can interleave. The original keywords must stay in order.
    if prefix is not None:
        keywords = doc["keywords"]
        # Stable grouping preserves the order of each client's own requests.
        appended = sorted(keywords[prefix:], key=lambda k: k["id"].split("-")[1])
        doc = {**doc, "keywords": keywords[:prefix] + appended}
    return json.dumps(doc, sort_keys=True)


def lane_canonical(doc, prefix=None):
    """`canonical` under the lane's own comparison rule, for a database that does not keep the text it was given: absent equals
    null, an integer and a float of one value are equal, and floats agree to 1e-9 relative (`document_data.same`), here as
    ten significant digits."""

    def whole(value):
        if isinstance(value, dict):
            return {k: whole(v) for k, v in value.items()}
        if isinstance(value, list):
            return [whole(v) for v in value]
        if not isinstance(value, float):
            return value
        return int(value) if value.is_integer() else float(f"{value:.10g}")

    return canonical(whole(data.norm(doc)), prefix)


def writes(cell, mode, works, absent, clients):
    keys = list(works)
    if cell == "D04b":
        keys = [k for k in keys if works[k]["authorships"]]
        if mode == "hot":
            keys = [k for k in keys if len(works[k]["authorships"]) >= clients]
    if cell == "D05":
        keys = [k for k in keys if works[k]["keywords"]]
    expected = works.copy()
    streams = []
    for i in range(clients):
        rng = random.Random(f"{data.SEED}/{cell}/{i}")
        stream = []
        for j in range(16):
            version = 16 * i + j
            key = keys[0] if mode == "hot" else keys[version]
            if cell == "D04a":
                op = {"status": rng.choice(data.OA_STATUS), "cited_by_count": version}
            elif cell == "D04b":
                index = i if mode == "hot" else 0
                original = works[key]["authorships"][index]["is_corresponding"]
                op = {"i": index, "value": original if mode == "hot" and j % 2 == 0 else not original}
            elif cell == "D05":
                op = {"keyword": {"id": f"bench-{i}-{j}", "display_name": f"keyword {version}", "score": 0.5}}
            else:
                if j % 2:
                    key = absent[version // 2]
                op = {"type": "preprint", "cited_by_count": version}
            op["key"] = key
            stream.append((key, op))
            expected[key] = data.apply_op(cell, op, expected[key]) if key in expected else data.new_work_for_d06(op)
        streams.append(stream)
    return streams, expected


def plans(works, absent, clients, form=canonical):
    initial = {key: form(doc) for key, doc in works.items()}
    reads = [
        [(key, initial[key]) for key in random.Random(data.SEED + i).sample(list(works), 16)] for i in range(clients)
    ]
    yield "D01", "read", initial, reads, initial, {}
    for cell in ("D04a", "D04b", "D05", "D06"):
        for mode in ("disjoint", "hot") if cell in ("D04b", "D05") else ("disjoint",):
            streams, expected = writes(cell, mode, works, absent, clients)
            prefixes = {}
            if cell == "D05" and mode == "hot":
                key = streams[0][0][0]
                prefixes[key] = len(works[key]["keywords"])
            final = {key: form(doc, prefixes.get(key)) for key, doc in expected.items()}
            yield cell, mode, initial, streams, final, prefixes


class Session:
    def __init__(self, eng, cell, prefixes):
        self.eng = eng
        self.cell = cell
        self.prefixes = prefixes

    def all_rows(self):
        for (key,) in self.eng.query("SELECT id FROM works"):
            yield key, canonical(self.eng.read(key), self.prefixes.get(key))

    def read(self, key):
        return canonical(self.eng.read(key))

    def update(self, key, op):
        cells.call(self.eng, self.cell.lower(), self.cell, op)


class EngineSession:
    """A lane engine's operations on one handle. They send each statement once."""

    def __init__(self, engine, workload, prefixes, scans, scan, form=canonical, write_forms=None):
        self.form = form
        self.write_forms = write_forms or {}
        self.engine = engine
        self.workload = workload
        self.prefixes = prefixes
        self.scans = scans
        self.scan = scan

    def all_rows(self):
        count, rows = self.scan(self.engine)
        # A short reply and a wrong document both fail the comparison. The count tells them apart, so it is kept
        # before any document is decoded.
        self.scans.append(count)
        for key, doc in rows:
            yield key, self.form(doc, self.prefixes.get(key))

    def read(self, key):
        return self.form(self.engine.read(key))

    def update(self, key, op):
        name = self.write_forms.get(self.workload, self.workload.lower())
        cells.call(self.engine, name, self.workload, op)


def acknowledged(workload, mode, works, streams, trace, prefixes, form=canonical):
    def apply(rows, key, op):
        rows[key] = data.apply_op(workload, op, rows[key]) if key in rows else data.new_work_for_d06(op)

    rows = driver.acknowledged(mode, works, streams, trace, apply)
    if rows is None:
        return None
    return {key: form(doc, prefixes.get(key)) for key, doc in rows.items()}


def engine_trial(plan, works, cell, *, open_store, scan, conflict, shared_handle=False, form=canonical):
    """One case on a lane engine's store, then the same comparison after a clean reopen or restart.

    `open_store(session, create=...)` yields a connection factory and the verified settings. `scan(engine)` returns the
    number of stored records and their `(key, document)` pairs.
    """
    workload, mode, initial, streams, expected, prefixes = plan
    trace = []
    scans = []
    result = None
    write_forms = {}  # a store whose database refuses a lane's first write form names the one to use

    def session(engine):
        return EngineSession(engine, workload, prefixes, scans, scan, form, write_forms)

    try:
        with open_store(session, create=True) as (connect, settings):
            write_forms.update(settings.get("write_forms", {}))
            with cell.cpu_window() as cpu:
                result = driver.run_trial(
                    connect,
                    mode,
                    initial,
                    streams,
                    expected,
                    shared_handle=shared_handle,
                    trace=trace,
                    conflict=conflict,
                )
            result.update(shared_cpu=cpu, settings=settings)
            target = acknowledged(workload, mode, works, streams, trace, prefixes, form)
            matches = partial(driver.matches, target=target)
            result["observer_matches_acknowledged"] = driver.observe(connect, matches, result["errors"])
        with open_store(session, create=False) as (reopen, _):
            result["reopened_matches_acknowledged"] = driver.observe(reopen, matches, result["errors"])
        if False in (result["observer_matches_acknowledged"], result["reopened_matches_acknowledged"]):
            result["errors"].append("state differs from acknowledged operations")
        result["ok"] = result["ok"] and not result["errors"]
    except Exception as exc:
        if result is None:
            raise
        result.setdefault("observer_matches_acknowledged", None)
        result.setdefault("reopened_matches_acknowledged", None)
        result["errors"].extend([f"{type(exc).__name__}: {exc}", *getattr(exc, "__notes__", ())])
        result["ok"] = False
    return dict(
        result,
        lane="document",
        cell=workload,
        trace=trace,
        scanned_rows=scans,
        conflicts=sum(t["outcome"] == "conflict" for t in trace),
        deadline_s=driver.DEADLINE,
        **({} if shared_handle else {"restart_verified": result["ok"]}),
        reopened_verified=result["ok"],
    )


def engine_pilot(clients, cell, trial, form=canonical):
    """Every case of the document fixture on its own fresh store. `trial(root, plan, works)` gives one result."""
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        works, absent = fixture(Path(temp) / "data")
        for plan in plans(works, absent, clients, form):
            with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
                result = trial(Path(work), plan, works)
            yield result


def store(root, directory, cell, prefixes, backend="sqlite"):
    if backend == "sqlite":
        import sqlean as binding
    elif backend == "humemdb":
        import humemdb as binding
    else:
        raise ValueError(f"unknown document backend {backend}")
    if binding.sqlite_version != sqlite_pin.VERSION:
        raise RuntimeError(f"expected SQLite {sqlite_pin.VERSION}, got {binding.sqlite_version}")
    engine = ENGINES[backend]
    loader = engine(durability="bounded")
    try:
        loader.load(root, directory)
    finally:
        loader.close()

    @contextmanager
    def connect():
        eng = engine(durability="bounded")
        eng.path = str(directory / eng.FILE)
        if backend == "sqlite":
            eng.BUSY_TIMEOUT_S = driver.DEADLINE
        try:
            eng.client_connect(cell != "D01")
            settings = eng.settings()
            timeout = eng.query("PRAGMA busy_timeout")[0][0]
            if (
                settings["journal_mode"] != "WAL"
                or settings["synchronous"] != "NORMAL"
                or timeout != driver.DEADLINE * 1000
                or eng.version() != f"{backend} {VERSIONS[backend]}"
            ):
                raise RuntimeError(f"unexpected {eng.version()} settings {settings}, busy_timeout={timeout}")
            yield Session(eng, cell, prefixes), eng.cx
        finally:
            eng.close()

    return connect


def pilot(clients, backend="sqlite"):
    if clients not in driver.COUNTS:
        raise ValueError(f"client count must be one of {driver.COUNTS}")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        root = Path(temp) / "data"
        works, absent = fixture(root)
        for cell, mode, initial, streams, expected, prefixes in plans(works, absent, clients):
            connect = store(root, Path(temp) / f"{cell}-{mode}", cell, prefixes, backend)
            result = driver.run_trial(connect, mode, initial, streams, expected)
            yield {
                "backend": backend,
                "version": VERSIONS[backend],
                "sqlite_version": sqlite_pin.VERSION,
                "lane": "document",
                "cell": cell,
                "client_model": "one thread per connection",
                "deadline_s": driver.DEADLINE,
                **result,
            }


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
