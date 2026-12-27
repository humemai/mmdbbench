"""Untimed checks for #1065, including a real SQLite file and a deliberately broken store."""

from contextlib import contextmanager
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client as pilot  # noqa: E402
import test_small_pass_kit as kit  # noqa: E402


def test_matrix_matches_kit_deployments():
    config = kit.config()
    rows = list(pilot.matrix())
    assert len(rows) == len({(r["lane"], r["suite"], r["backend"]) for r in rows})
    assert {r["lane"] for r in rows} == set(config["LANES"].split())
    for lane, roster in pilot.LANES.items():
        var = "SNB_BACKENDS" if lane.startswith("graph_snb") else kit.LANE_VAR[roster]
        assert {r["backend"] for r in rows if r["lane"] == lane} == set(config[var].split(","))
    assert {r["deployment"] for r in rows} == {"embedded", "server", "stack"}
    assert {r["backend"] for r in rows if r["pilot"] != "unverified"} == {"sqlite", "redis"}
    assert all(r["adapter"] == "missing" for r in rows if r["suite"] == "OLAP")
    assert all("threads" in r["client_model"] for r in rows if r["lane"] == "kv" and r["backend"] == "arcadedb")
    assert all("processes" in r["client_model"] for r in rows if r["lane"] == "kv" and r["backend"] == "redis")
    writers = [r for r in rows if r["backend"] == "humemdb" and r["concurrent_writes"]]
    assert {r["lane"] for r in writers} == {"table", "document", "kv"}
    assert all(r["restriction"] == "one writer at a time" for r in writers)


def test_sqlite_shared_store(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for count in pilot.COUNTS:
        rows = list(pilot.pilot("sqlite", count))
        assert [row["mode"] for row in rows] == ["read", "disjoint", "hot"]
        for row in rows:
            assert row["ok"], row
            assert row["connections"] == count
            assert row["planned"] == row["attempted"] == row["successful"] == 16 * count
            assert 1 <= row["peak_in_flight"] <= count
    assert not list(tmp_path.iterdir())


def test_independent_but_private_stores_fail_checkpoint():
    class PrivateStore:
        def __init__(self):
            self.rows = {"a": {"v": 0}, "b": {"v": 0}}

        def all_rows(self):
            return self.rows.items()

        def update(self, key, fields):
            self.rows[key].update(fields)

    @contextmanager
    def connect():
        session = PrivateStore()
        yield session, id(session)

    initial = {"a": {"v": 0}, "b": {"v": 0}}
    expected = {"a": {"v": 1}, "b": {"v": 1}}
    streams = [[("a", {"v": 1})], [("b", {"v": 1})]]
    result = pilot.run_trial(connect, "disjoint", initial, streams, expected)
    assert result["connections"] == result["successful"] == 2
    assert not result["ok"]
    assert any("final snapshot mismatch" in error for error in result["errors"])


def test_failed_operation_is_not_retried():
    class BusyStore:
        def all_rows(self):
            return [("a", {"v": 0})]

        def update(self, key, fields):
            raise RuntimeError("database is locked")

    @contextmanager
    def connect():
        yield BusyStore(), 1

    initial = {"a": {"v": 0}}
    result = pilot.run_trial(connect, "hot", initial, [[("a", {"v": 1}), ("a", {"v": 2})]], {"a": {"v": 2}})
    assert not result["ok"]
    assert result["attempted"] == result["busy"] == result["failed"] == result["unfinished"] == 1
    assert result["successful"] == 0


def test_drain_barrier_allows_a_whole_stream_of_on_time_requests(monkeypatch):
    waits = []

    class Barrier:
        def __init__(self, clients, timeout):
            self.timeout = timeout

        def wait(self, timeout=None):
            waits.append(timeout or self.timeout)

    monkeypatch.setattr(pilot.threading, "Barrier", Barrier)
    initial = {"a": {"v": 0}}

    @contextmanager
    def connect():
        yield SimpleNamespace(all_rows=initial.items, read=initial.get), 1

    result = pilot.run_trial(connect, "read", initial, [[("a", initial["a"])] * 16], initial)
    assert result["ok"]
    assert waits[0] == pilot.DEADLINE
    assert waits[1] >= 16 * pilot.DEADLINE


def test_redis_starts_only_after_ping_and_preserves_a_trial_on_server_exit(tmp_path, monkeypatch):
    redis = pytest.importorskip("redis")
    home = tmp_path / ("long," + "y" * 100)
    home.mkdir()
    cwd = tmp_path / ("long," + "x" * 100)
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    monkeypatch.setenv("HOME", str(home))
    flags = ("--label", "humemops.job=trial", "--cpu-period", "10000", "--cpu-quota", "10000")
    monkeypatch.setattr(pilot.hostjob, "JOB_LABEL", flags)
    calls = []

    def start(args, **kw):
        assert "--cpus=1" not in args
        assert all(arg in args for arg in flags + pilot.hostjob.memory_flags("256m"))
        mount = args[args.index("--mount") + 1]
        assert "src=/tmp/" in mount
        calls.append("start")
        return "trial-id"

    def stop(args, **kw):
        assert args == ["docker", "stop", "trial-id"]
        return SimpleNamespace(returncode=1, stderr="No such container")

    class Client:
        def __init__(self, unix_socket_path, **kw):
            assert len(unix_socket_path.encode()) <= 107

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def ping(self):
            calls.append("ping")
            if len(calls) == 2:
                raise redis.ConnectionError("starting")
            return True

        def client_id(self):
            assert calls == ["start", "ping", "ping"]
            return 1

        def config_get(self, *args):
            return {"appendonly": "yes", "appendfsync": "everysec"}

    _, engines = pilot.kv_modules()
    monkeypatch.setattr(engines, "wait_persistence_idle", lambda client: None)
    monkeypatch.setattr(pilot.subprocess, "check_output", start)
    monkeypatch.setattr(pilot.subprocess, "run", stop)
    monkeypatch.setattr(redis, "Redis", Client)
    monkeypatch.setattr(pilot, "plans", lambda clients: [("read", {}, [[]], {})])
    monkeypatch.setattr(pilot, "run_trial", lambda *args: {"errors": ["server exited"], "ok": False})
    row = next(pilot.pilot("redis", 1))
    assert row["errors"] == ["server exited", "docker stop: No such container"]
    assert not row["ok"]
    assert not list(home.iterdir())
