"""ArcadeDB key-value checks with no replay, including the state after a conflict."""

from contextlib import contextmanager
from importlib.metadata import version
import json
from pathlib import Path
import tempfile

import arcade_pilot
import arcadedb_build
import multi_client as driver


@contextmanager
def embedded(root, backend, initial, cell, *, create):
    _, engines = driver.kv_modules()
    owner = engines.ENGINES[backend](durability="bounded", mem_gb=2)
    if version(owner.DIST) != arcadedb_build.WHEEL_RELEASE:
        raise ValueError(f"unexpected {owner.DIST} package")

    @contextmanager
    def connect():
        yield engines.ArcadeEmbeddedSession(owner.db, retry=False), id(owner.db)

    if create:
        (root / "inputs.json").write_text(json.dumps({"recordcount": len(initial)}))
        info = owner.load(str(root), str(root))
        arcade_pilot.restore_hup(owner)
        if info["digest_rows"] != len(initial) or info["load_durability"]["txWalFlush"] != 0:
            raise ValueError("unexpected ArcadeDB load")
        cell.check(None)
    try:
        owner.db = owner.cx = owner._lib().open_database(str(root / "db"), **owner._kw())
        yield connect, arcade_pilot.arcade_settings(owner)
    finally:
        owner.close()


def acknowledged(mode, initial, streams, trace):
    """Clients update disjoint fields even on the hot key. Replay each thread's acknowledged prefix."""
    rows = {key: values.copy() for key, values in initial.items()}
    certain = True
    offsets = [0] * len(streams)
    stopped = set()
    for request in trace:
        client = request["client"]
        if client in stopped:
            raise ValueError("request after a failure")
        key, fields = streams[client][offsets[client]]
        offsets[client] += 1
        if request["key"] != key:
            raise ValueError("request out of order")
        if request["outcome"] not in ("success", "deadline"):
            # A timeout or lost reply can follow a commit. Keep the failed trial without inferring data loss.
            if mode != "read" and request["outcome"] != "conflict":
                certain = False
            stopped.add(client)
        elif mode != "read":
            rows[key].update(fields)
    return rows if certain else None


def matches(observer, target):
    actual = driver.snapshot(observer)
    return actual == target if target is not None else None


def trial(root, backend, plan, cell):
    mode, initial, streams, expected = plan
    _, engines = driver.kv_modules()
    shared = backend in driver.ARCADE_KV
    if shared:
        store = embedded
    else:
        from arcade_kv_server import server as store

    trace = []
    result = None
    try:
        with store(root, backend, initial, cell, create=True) as (connect, settings):
            with cell.cpu_window() as cpu:
                result = driver.run_trial(
                    connect,
                    mode,
                    initial,
                    streams,
                    expected,
                    shared_handle=shared,
                    trace=trace,
                    conflict=lambda exc: engines.is_conflict(str(exc)),
                )
            result.update(shared_cpu=cpu, settings=settings)
            target = acknowledged(mode, initial, streams, trace)
            with connect() as (observer, _):
                result["observer_matches_acknowledged"] = matches(observer, target)
        with store(root, backend, initial, cell, create=False) as (reopen, after), reopen() as (observer, _):
            if after != settings:
                raise RuntimeError("ArcadeDB settings changed on reopen")
            result["reopened_matches_acknowledged"] = matches(observer, target)
        if False in (result["observer_matches_acknowledged"], result["reopened_matches_acknowledged"]):
            result["errors"].append("state differs from acknowledged operations")
            result["ok"] = False
    except Exception as exc:
        if result is None:
            raise
        result.setdefault("observer_matches_acknowledged", None)
        result.setdefault("reopened_matches_acknowledged", None)
        result["errors"].extend([f"{type(exc).__name__}: {exc}", *getattr(exc, "__notes__", ())])
        result["ok"] = False
    return dict(
        result,
        backend=backend,
        client_model="threads sharing one SDK handle" if shared else "one thread per connection",
        trace=trace,
        conflicts=sum(t["outcome"] == "conflict" for t in trace),
        deadline_s=driver.DEADLINE,
        **({} if shared else {"restart_verified": result["ok"]}),
        reopened_verified=result["ok"],
    )


def pilot(backend, clients, *, cell):
    if backend not in (*driver.ARCADE_KV, *driver.ARCADE_TS_SERVER) or clients not in driver.COUNTS:
        raise ValueError("unsupported ArcadeDB key-value trial")
    for plan in driver.plans(clients):
        with tempfile.TemporaryDirectory(dir=cell.store_dir or "/tmp") as work:
            result = trial(Path(work), backend, plan, cell)
        yield result
