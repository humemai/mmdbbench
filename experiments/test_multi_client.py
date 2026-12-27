"""Untimed checks for #1065, including a real SQLite file and a deliberately broken store."""

from contextlib import contextmanager
from pathlib import Path
import sys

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
