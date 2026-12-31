"""PostgreSQL and MongoDB document trials: injected failures without a server, and a gated run with the pinned images."""

from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_server_document as server  # noqa: E402

document = server.document
BACKENDS = tuple(server.STORES)


def fake_cell():
    return SimpleNamespace(cpu_window=nullcontext, check=lambda pid: None, memory_mib=2048, store_dir=None)


class Memory:
    """A store in memory with the lane's write forms. `fault(write)` stands in for one of them."""

    def __init__(self, rows, lock, fault):
        self.rows = rows
        self.lock = lock  # shared by all sessions, so that only an injected fault loses a write
        self.fault = fault

    def read(self, key):
        return self.rows[key]

    def _write(self, cell, op):
        def write():
            with self.lock:
                apply()

        def apply():
            key = op["key"]
            old = self.rows.get(key)
            self.rows[key] = (
                document.data.new_work_for_d06(op) if old is None else document.data.apply_op(cell, op, old)
            )

        self.fault(write)

    def d05(self, key, keyword):
        self._write("D05", {"key": key, "keyword": keyword})


def run(monkeypatch, tmp_path, backend, mode, clients, fault=lambda write: write()):
    works, absent = document.fixture(tmp_path / "data")
    plan = next(p for p in document.plans(works, absent, clients) if p[:2] == ("D05", mode))
    rows = json.loads(json.dumps(works))
    lock = threading.Lock()

    @contextmanager
    def store(root, session, works, cell, *, create):
        opened = []

        @contextmanager
        def connect():
            opened.append(1)
            yield session(Memory(rows, lock, fault)), len(opened)

        yield connect, {}

    monkeypatch.setitem(server.STORES, backend, (store, lambda engine: (len(engine.rows), list(engine.rows.items()))))
    return server.trial(tmp_path, backend, plan, works, fake_cell())


def need_client(backend):
    return pytest.importorskip("pymongo" if backend == "mongodb" else "psycopg")


@pytest.mark.parametrize("backend", BACKENDS)
def test_clean_writes_pass(monkeypatch, tmp_path, backend):
    need_client(backend)
    row = run(monkeypatch, tmp_path, backend, "hot", 4)
    assert row["ok"] and row["restart_verified"] and row["successful"] == 64, row["errors"]
    assert row["scanned_rows"] == [256] * 10


@pytest.mark.parametrize("backend", BACKENDS)
def test_lost_write_fails(monkeypatch, tmp_path, backend):
    need_client(backend)
    calls = []

    def fault(write):
        calls.append(1)
        if len(calls) != 3:
            write()

    row = run(monkeypatch, tmp_path, backend, "disjoint", 2, fault)
    assert row["successful"] == 32 and not row["ok"] and row["final_snapshots_verified"] == 0
    assert row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is False


@pytest.mark.parametrize("backend", BACKENDS)
def test_conflict_stops_the_client_and_is_not_sent_again(monkeypatch, tmp_path, backend):
    client = need_client(backend)
    calls = []

    def fault(write):
        calls.append(1)
        if len(calls) == 5:
            if backend == "mongodb":
                raise client.errors.OperationFailure("WriteConflict", code=112)
            raise client.errors.SerializationFailure("could not serialize access")
        write()

    row = run(monkeypatch, tmp_path, backend, "hot", 2, fault)
    assert not row["ok"] and row["conflicts"] == row["failed"] == 1 and row["final_snapshots_verified"] == 0
    assert row["successful"] == len(calls) - 1
    assert row["observer_matches_acknowledged"] and row["reopened_matches_acknowledged"]


@pytest.mark.parametrize("backend", BACKENDS)
def test_lost_reply_is_indeterminate(monkeypatch, tmp_path, backend):
    client = need_client(backend)

    def fault(write):
        write()
        if backend == "mongodb":
            raise client.errors.NetworkTimeout("no response")
        raise client.OperationalError("server closed the connection unexpectedly")

    row = run(monkeypatch, tmp_path, backend, "hot", 1, fault)
    assert not row["ok"] and row["failed"] == 1 and row["conflicts"] == 0
    assert row["timeouts"] == (1 if backend == "mongodb" else 0)
    assert row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is None


def test_a_node_that_never_turns_primary_ends_the_wait(monkeypatch):
    pymongo = pytest.importorskip("pymongo")
    hello = SimpleNamespace(command=lambda *args: {"isWritablePrimary": False})
    monkeypatch.setattr(pymongo, "MongoClient", lambda *args, **kwargs: SimpleNamespace(admin=hello))
    engine = server.lane_engine("mongodb", fake_cell())
    engine.port, engine.cname = server.MONGO_PORT, None
    with pytest.raises(RuntimeError, match="did not become primary"):
        engine._connect(wait_s=0)


def test_client_release_is_pinned(monkeypatch):
    monkeypatch.setattr(server, "version", lambda name: "0")
    with pytest.raises(ValueError, match="unexpected pymongo version"):
        server.client_package("mongodb")


@pytest.mark.parametrize("backend, count", [("sqlite", 1), ("mongodb", 3)])
def test_unsupported_trial(backend, count):
    with pytest.raises(ValueError, match="unsupported"):
        next(server.pilot(backend, count, cell=fake_cell()))


@pytest.mark.skipif(
    os.environ.get("MMDB_TEST_DOCUMENT_SERVERS") != "1", reason="needs Docker and the pinned server images"
)
@pytest.mark.parametrize("backend", BACKENDS)
def test_server_document_clients(backend):
    need_client(backend)
    pilot = Path(__file__).resolve().parent / "shared_pilot.py"
    done = subprocess.run(
        [sys.executable, "-I", "-B", str(pilot), backend, "--document", "--clients", "1", "2", "4"],
        env={**os.environ, "MMDB_CELL_CORES": "2"},
        stdout=subprocess.PIPE,
        text=True,
        timeout=600,
    )
    rows = [json.loads(line) for line in done.stdout.splitlines()]
    cases = list(server.driver.DOCUMENT_CASES) * 3
    assert done.returncode == 0 and [(r["cell"], r["mode"]) for r in rows] == cases
    assert all(r["ok"] and r["restart_verified"] and len(r["budget_checks"]) == 2 for r in rows)
