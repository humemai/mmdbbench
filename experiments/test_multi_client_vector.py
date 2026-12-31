"""Exercise the shared HumemDB vector index and distinguish misses from invalid results."""

from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_vector as vector  # noqa: E402


@pytest.fixture
def database():
    pytest.importorskip("humemdb")


@pytest.mark.parametrize("miss", [False, True])
def test_flat_index_requires_every_neighbor(monkeypatch, miss):
    # Keep unit tests offline. Exercise the connection pool and exact gate without building the extension.
    from types import SimpleNamespace

    opened = []
    closed = []
    monkeypatch.setitem(sys.modules, "apsw", SimpleNamespace(apswversion=lambda: vector.vec1_ext.APSW_VERSION))

    class Flat:
        def __init__(self, cfg):
            self.cx = self

        def open(self, existing=False):
            assert existing
            opened.append(self)

        def set_busy_timeout(self, ms):
            assert ms == vector.driver.DEADLINE * 1000

        def execute(self, sql):
            assert len(opened) == 4
            return self

        def fetchall(self):
            return [(i, row.tobytes()) for i, row in enumerate(base)]

        def search(self, query, k):
            key = np.flatnonzero(np.all(queries == query, axis=1)).item()
            ids = sorted(truth[key])
            if miss and key == 0:
                ids[-1] = min(set(range(len(base))) - truth[key])
            return ids

        def close(self):
            closed.append(self)

    base, queries, truth, _ = vector.plans(4)
    monkeypatch.setattr(vector, "build", lambda *args: None)
    monkeypatch.setattr(vector.engines, "SqliteVec1", Flat)
    row = vector.pilot(4, "sqlite_vec1")
    assert row["connections"] == row["final_snapshots_verified"] == 4
    assert row["recall_target"] == 1
    assert row["ok"] is not miss
    assert closed == opened[::-1]


@pytest.mark.parametrize("count", vector.driver.COUNTS)
def test_shared_snapshot(count, database):
    row = vector.pilot(count)
    assert row["ok"], row
    assert row["connections"] == row["final_snapshots_verified"] == count
    assert row["planned"] == row["attempted"] == row["successful"] == count * vector.REQUESTS
    assert 1 <= row["peak_in_flight"] <= count
    assert vector.scoring.TARGET <= row["recall10"] <= 1


def test_disjoint_bindings_and_exact_truth():
    base, queries, truth, streams = vector.plans(4)
    keys = [key for stream in streams for key, _ in stream]
    assert sorted(keys) == list(range(64))
    assert len(np.unique(queries, axis=0)) == len(keys)
    for key in keys:
        distances = np.sum((base.astype(np.float64) - queries[key]) ** 2, axis=1)
        assert truth[key] == set(np.argsort(distances)[:10])


@pytest.mark.parametrize("ids", [list(range(9)), [0] * 10, [*range(9), -1], [*range(9), 128]])
def test_invalid_results_stop_each_client(monkeypatch, ids, database):
    monkeypatch.setattr(vector.engines.HumemDB, "search", lambda self, query, k: ids)
    row = vector.pilot(2)
    assert not row["ok"]
    assert row["failed"] == row["attempted"] == 2
    assert row["unfinished"] == 30
    assert row["recall10"] is None
    assert all("invalid top-10" in error for error in row["errors"])


@pytest.mark.parametrize("approximate", [False, True])
def test_one_swapped_answer_cannot_hide_behind_mean_recall(monkeypatch, database, approximate):
    base, queries, truth, streams = vector.plans(4)
    first = streams[0][0][0]
    other = streams[1][0][0]

    def swapped(self, query, k):
        key = np.flatnonzero(np.all(queries == query, axis=1)).item()
        ids = sorted(truth[other if key == first else key])
        if key == first and approximate:
            ids[-1] = min(set(range(len(base))) - truth[other])
        return ids

    monkeypatch.setattr(vector.engines.HumemDB, "search", swapped)
    row = vector.pilot(4)
    assert not row["ok"] and row["failed"] == 1
    assert any("different query" in error for error in row["errors"])


def test_wrong_neighbors_lower_recall(monkeypatch, database):
    base, queries, truth, _ = vector.plans(1)

    def wrong(self, query, k):
        key = np.flatnonzero(np.all(queries == query, axis=1)).item()
        return sorted(truth[key])[: k - 1] + [min(set(range(len(base))) - truth[key])]

    monkeypatch.setattr(vector.engines.HumemDB, "search", wrong)
    row = vector.pilot(1)
    assert not row["ok"]
    assert row["successful"] == row["planned"]
    assert row["recall10"] == 0.9


@pytest.mark.parametrize("count", vector.driver.COUNTS)
@pytest.mark.parametrize("op", vector.OPERATIONS)
def test_every_connection_checks_all_changes(count, op, database):
    row = vector.visibility(count, "humemdb", op)
    assert row["ok"], row
    assert row["final_snapshots_verified"] == row["successful"] == row["connections"] == count
    assert row["probes_per_snapshot"] == vector.REQUESTS
    assert len(row["final_recall10"]) == count
    assert row["reopened_verified"] and row["reopened_recall10"] >= row["recall_target"]


@pytest.mark.parametrize("op", vector.OPERATIONS)
def test_missing_index_write_fails_even_with_correct_table(monkeypatch, op, database):
    base, _, _, _ = vector.plans(1)

    def stale(self, query, k):
        return np.argsort(vector.scoring.exact_scores_matrix("l2", base, query))[:k].tolist()

    monkeypatch.setattr(vector.engines.HumemDB, "search", stale)
    row = vector.visibility(1, "humemdb", op)
    assert row["successful"] == 1
    assert not row["ok"] and row["reopened_verified"] is False
    assert row["final_snapshots_verified"] == 0


def test_incomplete_plan_skips_reopen(monkeypatch, database):
    def fail(self, key, value):
        raise TimeoutError("no acknowledgment")

    monkeypatch.setattr(vector.Writer, "update", fail)
    row = vector.visibility(1, "humemdb", "add")
    assert not row["ok"] and row["timeouts"] == 1
    assert row["reopened_verified"] is None


def test_reopen_checks_the_index_again(monkeypatch, database):
    search = vector.engines.HumemDB.search
    readers = set()

    def lost(self, query, k):
        readers.add(self)
        return search(self, query, k) if len(readers) == 1 else []

    monkeypatch.setattr(vector.engines.HumemDB, "search", lost)
    row = vector.visibility(1, "humemdb", "add")
    assert row["final_snapshots_verified"] == 1
    assert not row["ok"] and not row["reopened_verified"]
    assert "reopen:" in row["errors"][0]
