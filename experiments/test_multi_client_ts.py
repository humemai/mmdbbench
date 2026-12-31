"""Exercise the stand-in queries and verify that bad answers and writes fail."""

from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_ts as ts  # noqa: E402


@pytest.mark.parametrize("backend", ts.VERSIONS)
@pytest.mark.parametrize("clients", ts.driver.COUNTS)
def test_clients(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else backend)
    read, append = ts.pilot(clients, backend)
    for row in (read, append):
        assert row["ok"], row
        assert row["backend"] == backend and row["generator_kind"] == "standin"
        assert row["connections"] == row["final_snapshots_verified"] == clients
        assert row["planned"] == row["attempted"] == row["successful"]
        assert row["observed"] == row["expected"] and row["reopened_verified"]
        assert 1 <= row["peak_in_flight"] <= clients
        json.dumps(row)

    assert read["mode"] == "read" and read["profile"] == "smoke"
    assert read["initial"] == read["expected"] and read["answers_sha256"]
    keys = [(q, i) for q in ts.data.QUERY_IDS for i in range(1 if q == "lastpoint" else 2)]
    assert read["planned"] == clients * len(keys)
    assert append["mode"] == "append" and append["profile"] == "micro"
    assert append["planned"] == 12 and append["answers_sha256"] is None
    for name, table in append["initial"].items():
        assert append["expected"][name]["rows"] == table["rows"] + 12 * 8

    for client in range(clients):
        assert [r["key"] for r in read["trace"] if r["client"] == client] == keys[client:] + keys[:client]
        assert [r["key"] for r in append["trace"] if r["client"] == client] == list(range(client, 12, clients))


@pytest.mark.parametrize("backend", ts.VERSIONS)
@pytest.mark.parametrize("clients", ts.driver.COUNTS)
def test_ordered_visibility(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else backend)
    (row,) = ts.pilot(clients, backend, ordered=True)
    assert row["ok"] and row["mode"] == "ordered", row
    assert row["connections"] == row["final_snapshots_verified"] == clients
    assert row["reopened_verified"] and row["observed"] == row["expected"]
    assert row["planned"] == row["successful"] == 12 * clients
    trace = row["trace"]
    for step in range(12):
        requests = [r for r in trace if r["key"] == step]
        assert sorted(r["client"] for r in requests) == list(range(clients))
        for r in requests:
            assert r["checkpoint_verified"]
            if r["client"] == step % clients:
                assert r["action"] == "append"
            else:
                assert r["action"] in ("before", "after")
        if step:
            assert min(r["start"] for r in requests) > max(r["end"] for r in trace if r["key"] == step - 1)


@pytest.mark.parametrize("backend", ts.VERSIONS)
@pytest.mark.parametrize("clients", ts.driver.COUNTS)
def test_moving_windows(backend, clients):
    pytest.importorskip("sqlean" if backend == "sqlite" else backend)
    (row,) = ts.pilot(clients, backend, windows=True)
    assert row["ok"] and row["mode"] == "windows" and row["reopened_verified"], row
    assert row["connections"] == row["final_snapshots_verified"] == clients
    assert row["planned"] == row["successful"] == 2 * 12 * clients
    assert row["answers_sha256"]
    for client in range(clients):
        requests = [r for r in row["trace"] if r["client"] == client]
        for i, request in enumerate(requests):
            step, committed = divmod(i, 2)
            assert request["checkpoint_verified"] and request["key"] == step
            action = request["action"]
            if not committed and client == step % clients:
                assert action == "append"
            else:
                assert action["committed"] == bool(committed)
                assert list(action["answers"]) == ts.data.QUERY_IDS
                assert action["answers"]["lastpoint"] != "same"
                if committed:
                    assert "before" not in action["answers"].values()


def test_duckdb_closes_shared_database_before_reopening(monkeypatch, tmp_path):
    duckdb = pytest.importorskip("duckdb")
    monkeypatch.setenv("MMDB_CELL_CORES", "1")
    original = duckdb.connect
    handles = []

    def checked(*args, **kwargs):
        if handles:
            with pytest.raises(duckdb.ConnectionException):
                handles[-1].execute("SELECT 1")
        handles.append(original(*args, **kwargs))
        return handles[-1]

    monkeypatch.setattr(duckdb, "connect", checked)
    row = ts.trial(tmp_path / "appends", "duckdb", "append", 2)
    assert row["ok"] and row["reopened_verified"] and row["connections"] == 2
    assert row["settings"]["threads"] == 1
    assert len(handles) == 3  # loader, shared database, fresh verification
    with pytest.raises(duckdb.ConnectionException):
        handles[-1].execute("SELECT 1")


def test_window_reader_cannot_go_back_or_return_a_partial_answer(monkeypatch):
    answers = {q: ({}, [(0,)], [(1,)]) for q in ts.data.QUERY_IDS[:3]}
    monkeypatch.setattr(ts.cells, "forms_of", lambda *_: ["sql"])
    monkeypatch.setattr(ts.cells, "call", lambda *_: [(next(values),)])
    check = ts.WindowCheck(answers, False)
    values = iter([0, 1, 1])
    assert list(check.run(None)["answers"].values()) == ["before", "after", "after"]
    for values in (iter([1, 0, 1]), iter([0, 2, 1])):
        with pytest.raises(ValueError, match="stale answer"):
            check.run(None)
    values = iter([0, 0, 0])
    with pytest.raises(ValueError, match="stale answer"):
        ts.WindowCheck(answers, True).run(None)


def test_count_check_requires_one_consistent_snapshot():
    check = ts.CountCheck("one statement", (1, 2), (3, 4))

    class Reader:
        def fetch(self, sql):
            assert sql == check.sql
            return [self.values]

    engine = Reader()
    engine.values = (1, 2)
    assert check.run(engine) == "before"
    engine.values = (3, 4)
    assert check.run(engine) == "after"
    for engine.values in ((1, 4), (0, 0), (5, 6)):
        with pytest.raises(ValueError, match="unexpected counts"):
            check.run(engine)


@pytest.mark.parametrize("fault", ["skip", "fail"])
def test_ordered_failure_stops_before_next_round(monkeypatch, fault):
    pytest.importorskip("sqlean")
    update = ts.Session.update

    def broken(self, key, step):
        if key == 1 and not isinstance(step, ts.CountCheck):
            if fault == "fail":
                raise TimeoutError("writer stopped")
            return "append"
        return update(self, key, step)

    monkeypatch.setattr(ts.Session, "update", broken)
    (row,) = ts.pilot(2, ordered=True)
    assert not row["ok"] and row["unfinished"] > 0
    assert row["reopened_verified"] is None and not row["final_snapshots_verified"]
    assert {r["key"] for r in row["trace"]} == {0, 1}
    error = "writer stopped" if fault == "fail" else "snapshot mismatch after round 1"
    assert any(error in e for e in row["errors"])
    diffs = [r for r in row["trace"] if "checkpoint_mismatch" in r]
    if fault == "fail":
        assert not diffs
    else:
        assert diffs
        for request in diffs:
            assert request["key"] == 1 and not request.get("checkpoint_verified")
            tables = request["checkpoint_mismatch"]
            assert tables.keys() == row["initial"].keys()
            for name, pair in tables.items():
                assert pair["observed"]["rows"] == row["initial"][name]["rows"] + 8
                assert pair["expected"]["rows"] == pair["observed"]["rows"] + 8
                assert pair["expected"]["row_hash"] != pair["observed"]["row_hash"]
    json.dumps(row)


def test_last_checkpoint_failure_survives_successful_reopen(monkeypatch, tmp_path):
    pytest.importorskip("sqlean")
    original = ts.driver.snapshot
    calls = 0

    def stale_once(session):
        nonlocal calls
        state = original(session)
        calls += 1
        # One initial scan, then one per append. The final reopen reads the real state.
        settings = ts.data.PROFILES[ts.PROFILES["append"]]
        if calls == 1 + settings["append_warm"] + settings["append_steps"]:
            state["cpu"]["row_hash"] = "stale"
        return state

    monkeypatch.setattr(ts.driver, "snapshot", stale_once)
    row = ts.trial(tmp_path / "changing", "sqlite", "ordered", 1)
    assert row["reopened_verified"] and row["successful"] == row["planned"]
    assert not row["ok"] and not row["final_snapshots_verified"]
    assert row["trace"][-1]["checkpoint_mismatch"]["cpu"]["observed"]["row_hash"] == "stale"


def test_checkpoint_retains_same_count_hash_mismatch_and_absent_tables():
    a, b = {"rows": 1, "row_hash": "aa"}, {"rows": 1, "row_hash": "bb"}
    assert ts.digest_diff({"cpu": a, "same": b, "missing": b}, {"cpu": b, "same": b, "extra": a}) == {
        "cpu": {"expected": a, "observed": b},
        "missing": {"expected": b, "observed": None},
        "extra": {"expected": None, "observed": a},
    }


def test_incomplete_answer_fails(monkeypatch):
    pytest.importorskip("sqlean")
    call = ts.cells.call

    def truncate(engine, form, qid, binding):
        rows = call(engine, form, qid, binding)
        return rows[:-1] if qid == "lastpoint" else rows

    monkeypatch.setattr(ts.cells, "call", truncate)
    row = next(ts.pilot(2))
    assert not row["ok"] and row["failed"] == 2
    assert all("wrong answer" in error for error in row["errors"])


def test_missing_step_fails_snapshots(monkeypatch):
    pytest.importorskip("sqlean")
    update = ts.Session.update

    def skip(self, key, step):
        if key != 0:
            update(self, key, step)

    monkeypatch.setattr(ts.Session, "update", skip)
    _, row = ts.pilot(2)
    assert row["successful"] == row["planned"]
    assert not row["ok"] and row["final_snapshots_verified"] == 0
    assert not row["reopened_verified"] and "reopened snapshot mismatch" in row["errors"]


def test_preexisting_path_is_preserved(tmp_path):
    marker = tmp_path / "existing"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        ts.trial(tmp_path, "sqlite", "append", 1)
    assert marker.read_text() == "keep"


@pytest.mark.parametrize("backend", ts.driver.ARCADE_TS)
@pytest.mark.parametrize("flag", ["ordered", "windows"])
def test_arcade_rejects_atomic_checks(backend, flag):
    with pytest.raises(ValueError, match="not atomic"):
        next(ts.pilot(2, backend, **{flag: True}))


@pytest.mark.parametrize(
    "args,flush",
    [
        ("-Xmx1g -Xms1g", 0),
        ("-Xmx2g", 0),
        ("", 0),
        ("-Xmx1g", 1),
        ("-Xmx1g -XX:MaxHeapSize=768m", 0),
        ("-Xmx1g -XX:InitialHeapSize=1g", 0),
        ("-Xmx1g -XX:MinHeapSize=1g", 0),
    ],
)
def test_arcade_rejects_unexpected_settings(args, flush):
    owner = SimpleNamespace(
        ARCADEDB_BUILD="native",
        ai=SimpleNamespace(effective_native_args=lambda: args),
        settings=lambda: {"heap": "1g", "txWalFlush": flush},
    )
    with pytest.raises(ValueError, match="unexpected ArcadeDB"):
        ts.arcade_settings(owner)


def test_cli_separates_late_native_logs():
    code = """
import atexit, os, sys
sys.path.insert(0, sys.argv[1])
import multi_client_ts as ts
def emit(args, output):
    print("{}", file=output)
    atexit.register(os.write, 1, b"cache log")
ts.run = emit
ts.jvm_cli(None)
"""
    run = subprocess.run([sys.executable, "-c", code, str(Path(ts.__file__).parent)], capture_output=True, check=True)
    assert run.stdout == b"{}\n"
    assert b"cache log" in run.stderr


@pytest.mark.parametrize("backend", ts.ARCADE_SERVED)
@pytest.mark.parametrize("mode", ["ordered", "windows"])
def test_arcade_server_refuses_atomic_steps(tmp_path, backend, mode):
    with pytest.raises(ValueError, match="not atomic"):
        next(ts.served_pilot(backend, 2, cell=SimpleNamespace(store_dir=tmp_path), mode=mode))


def test_arcade_server_checks_heap_wal_and_directory(tmp_path):
    settings = dict(txWalFlush=0, heap_max_bytes_read_back=2**30)
    owner = SimpleNamespace(
        settings=lambda: settings, version=lambda: "test", APPEND_ATOMIC=False, ARCADEDB_BUILD="jvm"
    )
    args = ["-Xmx1g"]
    assert ts.verify_arcade_server(owner, tmp_path, args)["retry_reused"] is False
    with pytest.raises(ValueError, match="private store"):
        ts.verify_arcade_server(owner, tmp_path / "missing", args)
    settings["heap_max_bytes_read_back"] = 1037959168
    assert ts.verify_arcade_server(owner, tmp_path, args)["heap_args"] == args
    for invalid in (["-Xmx512m"], ["-Xmx1g", "-Xms1g"], []):
        with pytest.raises(ValueError, match="server settings"):
            ts.verify_arcade_server(owner, tmp_path, invalid)
    owner.ARCADEDB_BUILD = "native"
    with pytest.raises(ValueError, match="server settings"):
        ts.verify_arcade_server(owner, tmp_path, args)
    settings["heap_max_bytes_read_back"] = 2**30
    for key in ("heap_max_bytes_read_back", "txWalFlush"):
        settings[key] += 1
        with pytest.raises(ValueError, match="server settings"):
            ts.verify_arcade_server(owner, tmp_path, args)
        settings[key] -= 1


def test_arcade_failure_retains_exit_status(tmp_path):
    @contextmanager
    def process(root, command, errors, **kwargs):
        try:
            yield None
        finally:
            errors.append("server exit -9")

    with pytest.raises(ConnectionError) as error, ts.arcade_process(SimpleNamespace(process=process), tmp_path, [], {}):
        raise ConnectionError("read failed")
    assert error.value.__notes__ == ["server exit -9"]


def test_arcade_shared_handle_and_reopen(tmp_path, monkeypatch):
    backend = "arcadedb_embedded_native"
    engine = ts.ENGINES[backend]
    handles = []

    def open_db(directory, **kwargs):
        db = SimpleNamespace(close=lambda: setattr(db, "closed", True), closed=False)
        handles.append(db)
        return db

    monkeypatch.setattr(
        ts, "version", {dep.split("==")[0]: dep.split("==")[1] for dep in engine.EXTRA_DEPS}.__getitem__
    )
    monkeypatch.setattr(engine, "_lib", lambda self: SimpleNamespace(create_database=open_db, open_database=open_db))
    monkeypatch.setattr(engine, "create_schema", lambda *a, **kw: None)
    monkeypatch.setattr(engine, "ingest", lambda *a: None)
    monkeypatch.setattr(ts.data, "files_of", lambda root: [])
    monkeypatch.setattr(ts.data, "prepare_batches", lambda *a: [])
    monkeypatch.setattr(ts, "arcade_settings", lambda owner: {"open": len(handles)})
    with ts.arcade_sessions(tmp_path, backend, None, {}) as (connect, reopen, _):
        with connect() as (a, i), connect() as (b, j):
            assert a.engine.db is b.engine.db is handles[0] and i == j
    assert handles[0].closed
    with pytest.raises(ValueError, match="settings changed"), reopen():
        pytest.fail("accepted a different configuration")
    assert len(handles) == 2 and handles[1].closed


def test_surreal_lastpoint_uses_one_statement(tmp_path, monkeypatch):
    pytest.importorskip("surrealdb_embedded")
    original = ts.SurrealStore.q
    calls = []

    def record(self, sql, *args):
        if "FROM cpu" in sql and "LIMIT 1" in sql:
            calls.append(sql)
        return original(self, sql, *args)

    monkeypatch.setattr(ts.SurrealStore, "q", record)
    row = ts.trial(tmp_path / "read", ts.SURREAL, "read", 2)
    assert row["ok"] and row["settings"]["lastpoint"] == "lastpoint_correlated"
    assert len(calls) == row["clients"]
    assert all("$parent.hostname" in sql for sql in calls)


def test_surreal_uses_one_handle_and_checks_generated_ids(tmp_path):
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    row = ts.trial(tmp_path / "changing", ts.SURREAL, "ordered", 2)
    assert row["ok"] and row["connections"] == 1 and row["final_snapshots_verified"] == 2
    assert row["observed"] == row["expected"] != row["initial"] and row["reopened_verified"]
    assert row["settings"]["sync"] == "1s"
    assert all(t["checkpoint_verified"] for t in row["trace"])


def test_reopen_failure_includes_server_exit(monkeypatch, tmp_path):
    pytest.importorskip("sqlean")
    original = ts.store

    def fail():
        exc = ConnectionError("lost connection")
        exc.add_note("server exit -9")
        raise exc

    @contextmanager
    def store(*args):
        with original(*args) as (connect, _, settings):
            yield connect, fail, settings

    monkeypatch.setattr(ts, "store", store)
    row = ts.trial(tmp_path / "changing", "sqlite", "append", 1)
    assert not row["ok"] and row["reopened_verified"] is False
    assert row["errors"] == ["reopen check: ConnectionError: lost connection", "server exit -9"]


def test_arango_counts_share_one_statement():
    calls = []

    def query(statement):
        calls.append(statement)
        return [[3, 5]]

    engine = SimpleNamespace(schema=SimpleNamespace(m=["mem", "cpu"]), aql=query)
    client = ts.ArangoSession(engine, None)
    check = ts.CountCheck("unused", (1, 3), (3, 5))
    assert client.update(0, check) == "after"
    assert calls == ["RETURN [LENGTH(FOR d IN `cpu` RETURN 1), LENGTH(FOR d IN `mem` RETURN 1)]"]


@pytest.mark.parametrize("other", [True, None, 0])
def test_arango_requires_explicit_bounded_sync_on_every_collection(other):
    def collection(name):
        return SimpleNamespace(properties=lambda: {"sync": False} if name == "cpu" else {"sync": other})

    engine = SimpleNamespace(schema=SimpleNamespace(m=["cpu", "mem"]), db=SimpleNamespace(collection=collection))
    with pytest.raises(ValueError, match="collection sync"):
        ts.arango_settings(engine)


def test_served_surreal_retains_cleanup_and_does_not_retry(monkeypatch, tmp_path):
    calls = []

    def conflict(sql, params):
        calls.append(sql)
        raise RuntimeError("transaction conflict")

    @contextmanager
    def connect():
        yield SimpleNamespace(version=lambda: "surrealdb-4.1.5", query=conflict)

    @contextmanager
    def server(root, errors, cell, database):
        try:
            yield connect
        finally:
            errors.append("server exit -9")

    monkeypatch.setattr(ts.driver, "surreal_sockets", server)
    monkeypatch.setattr(ts, "version", lambda package: "3.0.0")
    cell = SimpleNamespace(memory_mib=2048, store_dir=tmp_path)
    with pytest.raises(RuntimeError, match="transaction conflict") as exc:
        next(ts.served_pilot("surrealdb_server", 1, cell=cell, mode="append"))
    assert exc.value.__notes__ == ["server exit -9"]
    assert len(calls) == 1


def test_timescale_retains_server_exit_on_load_error(monkeypatch):
    @contextmanager
    def server(root, errors, cell, **options):
        assert options["check_connections"]
        try:
            yield None
        finally:
            errors.append("server exit -9")

    def fail(*args, **kwargs):
        raise ConnectionError("lost connection")

    monkeypatch.setattr(ts.driver, "postgres_server", server)
    monkeypatch.setattr(ts, "trial", fail)
    with pytest.raises(ConnectionError, match="lost connection") as exc:
        next(ts.timescale_pilot("timescaledb", 1, cell=SimpleNamespace(memory_mib=2048), mode="read"))
    assert exc.value.__notes__ == ["server exit -9"]


def test_stopped_append_skips_full_plan_check(tmp_path, monkeypatch):
    pytest.importorskip("sqlean")

    def fail(self, key, step):
        raise TimeoutError("busy writer")

    monkeypatch.setattr(ts.Session, "update", fail)
    row = ts.trial(tmp_path / "appends", "sqlite", "append", 1)
    assert not row["ok"] and row["unfinished"] > 0
    assert row["observed"] is None and row["reopened_verified"] is None
    assert len(row["errors"]) == 1 and "busy writer" in row["errors"][0]


def test_reopen_error_preserves_finished_trace(tmp_path, monkeypatch):
    pytest.importorskip("sqlean")
    run = ts.driver.run_trial

    def broken(session):
        raise OSError("unreadable store")

    def trial(*args, **kwargs):
        result = run(*args, **kwargs)
        monkeypatch.setattr(ts.driver, "snapshot", broken)
        return result

    monkeypatch.setattr(ts.driver, "run_trial", trial)
    row = ts.trial(tmp_path / "appends", "sqlite", "append", 1)
    assert not row["ok"] and row["reopened_verified"] is False
    assert len(row["trace"]) == row["successful"] == row["planned"]
    assert row["errors"] == ["reopen check: OSError: unreadable store"]
