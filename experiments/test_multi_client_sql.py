"""Exercise the SQLite table pilot with real contention and a failed second write."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_sql as sql  # noqa: E402


@pytest.mark.parametrize("count", sql.driver.COUNTS)
def test_shared_table(count):
    results = list(sql.pilot(count))
    assert [row["mode"] for row in results] == ["read", "disjoint", "hot"]
    for row in results:
        assert row["ok"], row
        assert row["connections"] == row["final_snapshots_verified"] == count
        assert row["planned"] == row["attempted"] == row["successful"] == 16 * count
        assert 1 <= row["peak_in_flight"] <= count


@pytest.mark.parametrize("index", [0, 1])
def test_clients_open_the_same_literal_path(tmp_path, index):
    mode, initial, streams, expected = list(sql.plans(2))[index]
    connect = sql.store(tmp_path / "table#1?key%23.sqlite", mode, initial)
    result = sql.driver.run_trial(connect, mode, initial, streams, expected)
    assert result["ok"], result


def test_hot_order_and_balance(tmp_path):
    mode, initial, streams, expected = list(sql.plans(4))[-1]
    connect = sql.store(tmp_path / "table.sqlite", mode, initial)
    result = sql.driver.run_trial(connect, mode, initial, streams, expected)
    assert result["ok"], result
    with connect() as (session, _):
        state = sql.driver.snapshot(session)
        assert state["orders", 0] == (0, 0, 164)
        assert state["customer", 0] == (0, 936)
        assert {k for k in initial if state[k] != initial[k]} == {("orders", 0), ("customer", 0)}


def test_blocked_writers_stop_on_first_busy(tmp_path, monkeypatch):
    monkeypatch.setattr(sql.driver, "DEADLINE", 1)
    mode, initial, streams, expected = list(sql.plans(2))[-1]
    connect = sql.store(tmp_path / "table.sqlite", mode, initial)
    with connect() as (blocker, _):
        blocker.eng.begin()
        result = sql.driver.run_trial(connect, mode, initial, streams, expected)
        assert not result["ok"]
        assert result["busy"] == result["failed"] == result["attempted"] == 2
        assert result["unfinished"] == 30
        assert result["final_snapshots_verified"] == 0
        blocker.eng.rollback()
        assert sql.driver.snapshot(blocker) == initial


def test_second_write_rolls_back_first(tmp_path):
    mode, initial, streams, expected = list(sql.plans(1))[-1]
    connect = sql.store(tmp_path / "table.sqlite", mode, initial)
    with connect() as (session, _):
        session.eng.exec(
            "CREATE TRIGGER reject_balance BEFORE UPDATE ON customer BEGIN SELECT RAISE(FAIL, 'reject balance'); END"
        )
    result = sql.driver.run_trial(connect, mode, initial, streams, expected)
    assert not result["ok"]
    assert result["failed"] == result["attempted"] == 1
    assert "reject balance" in result["errors"][0]
    with connect() as (session, _):
        assert sql.driver.snapshot(session) == initial
