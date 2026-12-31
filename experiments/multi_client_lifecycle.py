"""Untimed checks of lifecycle point reads and competing writers during the second step of the smoke schedule."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import humemdb_pin  # noqa: E402
import multi_client as driver  # noqa: E402
import sqlite_pin  # noqa: E402

ENGINES = driver.small_pass.registry("lifecycle")
import lifecycle_data as data  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent / "table_lanes"))
import table_engines  # noqa: E402

VERSIONS = {"sqlite": sqlite_pin.VERSION, "humemdb": humemdb_pin.VERSION}
DURABILITY = "bounded"


def expected(model, count):
    a = model.ledger_a(count)
    state = {"a": a, "b": data.LEDGER_TOTAL - a}
    for i, ver in model.after(count).items():
        state[i] = data.derive(model.p.seed, i, ver, 0)
    return state


def plan(schedule, clients):
    """One writer per round keeps every prefix comparable to the single-client model."""
    model = data.Model(schedule)
    initial = expected(model, len(schedule.step_ops(1)))
    streams = [[] for _ in range(clients)]
    checkpoints = []
    before = initial
    for pos, op in enumerate(schedule.step_ops(2)):
        after = expected(model, op["n"] + 1)
        for client, stream in enumerate(streams):
            if client == pos % clients:
                stream.append((op["n"], op))
            else:
                i = op["lo"] + client % (op["hi"] - op["lo"]) if op["k"] == "insert" else op["id"]
                stream.append((op["n"], (i, before.get(i), after.get(i))))
        checkpoints.append(after)
        before = after
    return initial, streams, checkpoints


def writer_plan(schedule, clients):
    """The writes in one round commute on cases and increment the same ledger."""
    model = data.Model(schedule)
    initial = expected(model, len(schedule.step_ops(1)))
    ops = schedule.step_ops(2)
    if not ops or len(ops) % clients:
        raise ValueError("expected complete writer rounds")
    streams = [[] for _ in range(clients)]
    checkpoints = []
    for pos in range(0, len(ops), clients):
        touched = set()
        group = ops[pos : pos + clients]
        for stream, op in zip(streams, group, strict=True):
            if op["k"] not in ("insert", "update", "delete"):
                raise ValueError("unexpected step in writer round")
            ids = model.effect(op["n"])
            if not ids or not touched.isdisjoint(ids):
                raise ValueError("expected distinct case IDs within a writer round")
            touched.update(ids)
            stream.append((op["n"], op))
        checkpoints.append(expected(model, group[-1]["n"] + 1))
    return initial, streams, checkpoints


class Session:
    def __init__(self, engine):
        self.engine = engine

    def all_rows(self):
        for row in self.engine.rows():
            yield row[0], row
        yield from self.engine.cx.execute("SELECT k, v FROM ledger").fetchall()

    def update(self, number, request):
        if isinstance(request, dict):
            self.engine.apply(request, self.engine.prepare(request))
            return request["k"]
        i, before, after = request
        if self.engine.point_get(i) not in (before, after):
            raise ValueError(f"unexpected point read of {i} during operation {number}")
        return "read"


def pilot(backend, clients, *, writers=False):
    if clients not in driver.COUNTS or backend not in VERSIONS:
        raise ValueError("unsupported deployment or client count")
    p = data.params_of("smoke")
    with tempfile.TemporaryDirectory(dir="/tmp") as root:

        @contextmanager
        def connect(create=False):
            engine = ENGINES[backend](root, DURABILITY, p.seed, p.dim)
            try:
                info = engine.open(create=create)
                wait_ms = driver.DEADLINE * 1000
                engine.cx.execute(f"PRAGMA busy_timeout={wait_ms}").fetchall()
                if engine.cx.execute("PRAGMA busy_timeout").fetchone()[0] != wait_ms:
                    raise ValueError("unexpected busy timeout")
                if info["version"] != f"{backend} {VERSIONS[backend]}" or info["settings"] != engine.expected_settings(
                    DURABILITY
                ):
                    raise ValueError(f"unexpected lifecycle deployment: {info}")
                yield Session(engine), engine.cx
            finally:
                engine.close()

        result = trial(connect, p, clients, writers=writers)
    return dict(result, backend=backend, version=VERSIONS[backend])


def trial(connect, p, clients, *, writers):
    schedule = data.generate(p)
    make_plan = writer_plan if writers else plan
    initial, streams, checkpoints = make_plan(schedule, clients)
    trace = []
    with connect(create=True) as (session, _):
        for op in schedule.step_ops(1):
            session.update(op["n"], op)
    result = driver.run_trial(
        connect,
        "writers" if writers else "steady",
        initial,
        streams,
        checkpoints[-1],
        trace=trace,
        checkpoints=checkpoints,
    )
    reopened = False
    if result["ok"]:
        try:
            with connect() as (session, _):
                if driver.snapshot(session) != checkpoints[-1]:
                    raise ValueError("reopened snapshot mismatch")
            reopened = True
        except Exception as exc:
            result["errors"].append(f"reopen check: {type(exc).__name__}: {exc}")
            result["ok"] = False
    return dict(
        result,
        durability=DURABILITY,
        profile="smoke",
        seed=p.seed,
        rounds=len(checkpoints),
        trace=trace,
        reopened_verified=reopened,
    )


def postgres_pilot(backend, clients, *, cell, mode):
    """One local postmaster and one independently checked backend for each session."""
    from tpch_streams import checked_postgres

    if backend != "postgresql" or clients not in driver.COUNTS or mode not in ("steady", "writers"):
        raise ValueError("unsupported PostgreSQL lifecycle trial")
    cls = ENGINES[backend]
    if cls.IMAGE != table_engines.PG_IMAGE:
        raise ValueError("the lifecycle and table PostgreSQL images must match")
    p = data.params_of("smoke")
    loader = table_engines.PostgresEngine(mem_gb=cell.memory_mib / 1024, durability=DURABILITY)
    result = None
    try:
        with (
            tempfile.TemporaryDirectory(dir="/tmp") as work,
            checked_postgres(Path(work), cell, loader) as open_pg,
        ):
            setup = {}

            @contextmanager
            def connect(create=False):
                with open_pg() as (cx, pid):
                    # The shared pilot has already approved this backend on the private socket.
                    engine = cls(work, DURABILITY, p.seed, p.dim)
                    engine._connect = lambda: cx
                    if create:
                        cx.execute("SET statement_timeout = 0")
                    info = engine.open(create=create)
                    settings = info["settings"]
                    if any(settings.get(k) != v for k, v in cls.expected_settings(DURABILITY).items()):
                        raise ValueError("unexpected PostgreSQL lifecycle durability")
                    if create:
                        setup.update(info)
                    elif info != setup:
                        raise ValueError("PostgreSQL lifecycle settings changed")
                    yield Session(engine), pid

            result = trial(connect, p, clients, writers=mode == "writers")
    except Exception as exc:
        if result is None:
            raise
        result["errors"].append(f"cleanup: {exc}")
        result["errors"].extend(getattr(exc, "__notes__", ()))
        result["ok"] = False
    yield dict(
        result,
        backend=backend,
        **setup,
        statement_timeout_s=driver.DEADLINE,
        snapshot="new connection on the same postmaster",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=VERSIONS, required=True)
    parser.add_argument("--clients", type=int, choices=driver.COUNTS, nargs="+", default=driver.COUNTS)
    parser.add_argument("--writers", action="store_true", help="give each client one write per round")
    args = parser.parse_args()
    table_engines.install_term_handlers()
    ok = True
    for count in args.clients:
        result = pilot(args.backend, count, writers=args.writers)
        print(json.dumps(result), flush=True)
        ok &= result["ok"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
