"""Check the real graph lane and ensure incorrect answers cannot pass the pilot."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_graph as graph  # noqa: E402


@pytest.fixture
def humemdb():
    pytest.importorskip("humemdb")


@pytest.mark.parametrize("count", graph.driver.COUNTS)
@pytest.mark.parametrize("backend", ["humemdb", "ladybugdb"])
def test_graph_clients(count, backend, monkeypatch):
    pytest.importorskip("ladybug" if backend == "ladybugdb" else "humemdb")
    if backend == "ladybugdb":
        monkeypatch.setattr(graph.os, "sched_getaffinity", lambda pid: {4, 6, 8})
        monkeypatch.setenv("MMDB_CELL_CORES", "2")
    results = list(graph.pilot(count, backend))
    assert [row["cell"] for row in results] == ["G01", "G02", "G03", "G04", "G05", "G06-G09"]
    for row in results:
        assert row["ok"], row
        assert row["backend"] == backend
        assert row["connections"] == row["final_snapshots_verified"] == count
        if row["cell"] == "G06-G09":
            queries = ["G06", "G07", "G08", "G09"]
            assert row["query_order"] == [queries[i:] + queries[:i] for i in range(count)]
            assert row["planned"] == row["attempted"] == row["successful"] == 4 * count
        else:
            assert row["planned"] == row["attempted"] == row["successful"] == count
            assert len({binding[0] for binding in row["bindings"]}) == count
        assert 1 <= row["peak_in_flight"] <= count


@pytest.mark.parametrize("count", graph.driver.COUNTS)
@pytest.mark.parametrize("backend", ["humemdb", "ladybugdb"])
def test_lsqb_clients(backend, count, monkeypatch):
    pytest.importorskip("ladybug" if backend == "ladybugdb" else "humemdb")
    monkeypatch.setattr(graph.os, "sched_getaffinity", lambda pid: {4, 6, 8})
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    (row,) = graph.pilot(count, backend, suite="lsqb")
    assert row["ok"], row
    assert row["form"] == ("cypher_per_pair" if backend == "humemdb" else "cypher")
    assert row["lane"] == "graph_lsqb" and row["profile"] == "smoke"
    queries = [f"LSQB{i}" for i in range(1, 10)]
    assert row["query_order"] == [queries[i:] + queries[:i] for i in range(count)]
    assert row["connections"] == row["final_snapshots_verified"] == count
    assert row["planned"] == row["attempted"] == row["successful"] == 9 * count


def test_lsqb_duplicate_edge_fails_snapshot(tmp_path, monkeypatch, humemdb):
    connect, initial, oracle = graph.store(tmp_path, graph.LSQB)
    rows = graph.LsqbSession.all_rows

    def duplicate(self):
        for name, records in rows(self):
            yield name, records + records[:1] if name == "KNOWS" else records

    monkeypatch.setattr(graph.LsqbSession, "all_rows", duplicate)
    plans = graph.streams(oracle, graph.LSQB, 1)
    result = graph.driver.run_trial(connect, "read", initial, plans, initial)
    assert not result["ok"] and result["attempted"] == 0
    assert "initial snapshot mismatch" in result["errors"][0]


def test_missing_aggregate_row_fails(tmp_path, monkeypatch, humemdb):
    connect, initial, oracle = graph.store(tmp_path, graph.ANALYTICS)
    plans = graph.streams(oracle, graph.ANALYTICS, 2)
    read = graph.Session.read

    def truncate(self, query):
        rows = read(self, query)
        return rows[:-1] if query == "G09" else rows

    monkeypatch.setattr(graph.Session, "read", truncate)
    result = graph.driver.run_trial(connect, "read", initial, plans, initial)
    assert not result["ok"]
    assert result["failed"] == 2
    assert all("wrong read of G09" in error for error in result["errors"])


def test_swapped_answers_fail(tmp_path, monkeypatch, humemdb):
    connect, initial, oracle = graph.store(tmp_path, "G01")
    plans = graph.streams(oracle, "G01", 2)
    first, second = (stream[0][0] for stream in plans)
    read = graph.Session.read

    def swap(self, binding):
        return read(self, second if binding == first else first)

    monkeypatch.setattr(graph.Session, "read", swap)
    result = graph.driver.run_trial(connect, "read", initial, plans, initial)
    assert not result["ok"]
    assert result["failed"] == result["attempted"] == 2
    assert result["final_snapshots_verified"] == 0
    assert all("wrong read" in error for error in result["errors"])


def test_changed_edge_fails_snapshot(tmp_path, humemdb):
    connect, initial, oracle = graph.store(tmp_path, "G04")
    with connect() as (session, _):
        session.eng.exec("UPDATE KNOWS SET since = since + 1")
    result = graph.driver.run_trial(connect, "read", initial, graph.streams(oracle, "G04", 1), initial)
    assert not result["ok"]
    assert result["attempted"] == 0
    assert "initial snapshot mismatch" in result["errors"][0]


def test_changed_creator_fails_final_snapshot(tmp_path, monkeypatch, humemdb):
    connect, initial, oracle = graph.store(tmp_path, "G01")
    read = graph.Session.read

    def remove_creator(self, binding):
        answer = read(self, binding)
        self.eng.exec("DELETE FROM HAS_CREATOR WHERE src = 1")
        return answer

    monkeypatch.setattr(graph.Session, "read", remove_creator)
    result = graph.driver.run_trial(connect, "read", initial, graph.streams(oracle, "G01", 1), initial)
    assert not result["ok"]
    assert result["successful"] == 1
    assert result["final_snapshots_verified"] == 0
    assert "final snapshot mismatch" in result["errors"][0]
