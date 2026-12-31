"""Exercise the shared HumemDB vector index and distinguish misses from invalid results."""

from contextlib import contextmanager, nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace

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


class Server:
    """A stand-in for the pgvector store: exact search over one dict that survives the restart."""

    def __init__(self, fault=None):
        self.fault = fault
        self.rows = {}
        self.opened = 0
        self.first_run = None

    @contextmanager
    def store(self, root, cell, errors, base):
        if base is not None:
            self.rows = {i: row.copy() for i, row in enumerate(base)}
        else:
            self.first_run = self.opened
            if self.fault == "lost_on_restart":
                self.rows.popitem()

        @contextmanager
        def connect():
            self.opened += 1
            yield Client(self), self.opened

        yield connect, {"versions": {}}
        if base is not None and self.fault == "bad_shutdown":
            errors.append("shutdown timed out")


class Client:
    arm = "pgvector"

    def __init__(self, server):
        self.server = server
        self.cx = self

    def execute(self, sql, params=None):
        rows = self.server.rows
        if sql.startswith("SELECT"):
            stored = [(key, SimpleNamespace(to_numpy=lambda row=row: row)) for key, row in list(rows.items())]
            return SimpleNamespace(fetchall=lambda: stored)
        if self.server.fault == "conflict":
            raise RuntimeError("could not serialize access")
        if sql.startswith("INSERT"):
            rows[params[0]] = params[1].copy()
        elif sql.startswith("UPDATE"):
            rows[params[1]] = params[0].copy()
        else:
            del rows[params[0]]
        if self.server.fault == "lost_reply":
            raise TimeoutError("no reply")

    @contextmanager
    def cursor(self):
        yield self

    def search(self, query, k):
        keys = np.array(list(self.server.rows))
        stored = np.stack(list(self.server.rows.values()))
        ids = keys[np.argsort(vector.scoring.exact_scores_matrix("l2", stored, query))].tolist()
        if self.server.fault == "wrong_after_restart" and self.server.first_run is not None:
            _, queries, truth, _ = vector.plans(4)
            key = np.flatnonzero(np.all(queries == query, axis=1)).item()
            # The second client's first query answers with another query's neighbors, near enough for the mean.
            if key == vector.REQUESTS:
                return sorted(truth[0])
        return ids[-k:] if self.server.fault == "wrong_answer" else ids[:k]


CELL = SimpleNamespace(store_dir=None, cpu_window=lambda: nullcontext({}))


def served(monkeypatch, clients, mode, fault=None):
    monkeypatch.setattr(vector, "pgvector_store", Server(fault).store)
    return vector.served_trial(clients, "pgvector", mode, CELL)


@pytest.mark.parametrize("count", vector.driver.COUNTS)
@pytest.mark.parametrize("mode", ["read", *vector.OPERATIONS])
def test_served_trial(monkeypatch, count, mode):
    row = served(monkeypatch, count, mode)
    assert row["ok"], row
    assert row["connections"] == row["final_snapshots_verified"] == count
    assert row["planned"] == row["successful"] == count * (vector.REQUESTS if mode == "read" else 1)
    assert row["restart_verified"] and row["reopened_recall10"] == 1


@pytest.mark.parametrize("mode", ["read", *vector.OPERATIONS])
def test_served_wrong_answer_fails(monkeypatch, mode):
    row = served(monkeypatch, 2, mode, "wrong_answer")
    assert not row["ok"] and row["errors"]
    assert not row["restart_verified"]


@pytest.mark.parametrize("fault", ["conflict", "lost_reply"])
def test_served_failed_write_is_not_replayed(monkeypatch, fault):
    row = served(monkeypatch, 2, "add", fault)
    assert not row["ok"]
    assert row["failed"] == row["attempted"] == 2 and row["successful"] == 0
    assert row["timeouts"] == (2 if fault == "lost_reply" else 0)
    assert row["reopened_verified"] is None and not row["restart_verified"]


def test_served_state_must_survive_the_restart(monkeypatch):
    row = served(monkeypatch, 1, "add", "lost_on_restart")
    assert row["successful"] == 1 and row["final_snapshots_verified"] == 1
    assert not row["ok"] and row["reopened_verified"] is False
    assert any("restart:" in error for error in row["errors"])


def test_served_reads_are_checked_again_after_the_restart(monkeypatch):
    row = served(monkeypatch, 2, "read", "wrong_after_restart")
    assert row["successful"] == row["planned"] and row["final_snapshots_verified"] == 2
    assert not row["ok"] and not row["restart_verified"]
    assert any("different query" in error for error in row["errors"])


def test_served_bad_shutdown_is_not_a_verified_restart(monkeypatch):
    row = served(monkeypatch, 1, "add", "bad_shutdown")
    assert row["reopened_verified"] and not row["restart_verified"] and not row["ok"]


def test_unapplied_write_is_a_timeout():
    session = object.__new__(vector.Writer)
    session.operation = "delete"
    session.writer = SimpleNamespace(delete=lambda key: SimpleNamespace(status="wait_timeout"))
    session.rows = session.expected = {}
    with pytest.raises(TimeoutError, match="not applied"):
        session.update(1, None)


def test_grpc_deadline_counts_as_a_timeout():
    class Deadline(Exception):
        def code(self):
            return SimpleNamespace(name="DEADLINE_EXCEEDED")

    Deadline.__module__ = "grpc._channel"

    class Slow:
        def all_rows(self):
            return []

        def update(self, key, value):
            raise Deadline

    @contextmanager
    def connect():
        yield Slow(), 1

    result = vector.driver.run_trial(connect, "add", {}, [[(1, None)]], {})
    assert result["timeouts"] == 1 and not result["ok"]


def test_served_pilot_needs_the_verified_budget():
    with pytest.raises(ValueError, match="verified budget"):
        next(vector.served_pilot("pgvector", 1))


def test_shared_pilot_modes_and_pinned_images():
    import shared_pilot

    assert shared_pilot.VECTOR_MODES == ("read", *vector.OPERATIONS)
    assert shared_pilot.VECTOR == vector.SERVED
    assert set(vector.SERVED) <= set(shared_pilot.RESTART) & shared_pilot.SERVED
    assert all("@sha256:" in image for image in (vector.engines.PG_IMAGE, vector.engines.QDRANT_IMAGE))


def test_counts_only_established_client_sockets(tmp_path):
    table = tmp_path / "tcp"
    table.write_text(
        "header\n 0: 0100007F:9C40 0100007F:18BE 01\n 1: 0100007F:18BE 0100007F:9C40 01\n"
        " 2: 0100007F:9C41 0100007F:18BE 06\n"
    )
    assert vector.tcp_connections(6334, (str(table), str(table))) == 2
    assert vector.tcp_connections(6334, (str(table), str(tmp_path / "tcp6"))) == 1


def test_reopened_read_recall_covers_the_whole_workload(monkeypatch):
    """Misses in the first client's queries stay under the target there and over it across two clients."""
    _, queries, truth, _ = vector.plans(4)
    search = Client.search

    def missing(self, query, k):
        ids = search(self, query, k)
        key = np.flatnonzero(np.all(queries == query, axis=1)).item()
        if key < 9:
            ids[-1] = min(set(range(128)) - truth[key])
        return ids

    monkeypatch.setattr(Client, "search", missing)
    row = served(monkeypatch, 2, "read")
    assert row["ok"], row
    assert row["recall10"] == row["reopened_recall10"] == 1 - 9 / 320
