"""SurrealDB document operations through concurrent clients, with every failure kept."""

from contextlib import contextmanager, nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_surreal_document as surreal  # noqa: E402

document = surreal.document
CONFLICT = "Transaction conflict: Operation failed. Try again."


def fake_cell(checks=None):
    return SimpleNamespace(
        cpu_window=nullcontext,
        check=(checks if checks is not None else []).append,
        memory_mib=2048,
        store_dir=None,
    )


@pytest.fixture
def embedded():
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    return document.ENGINES[surreal.EMBEDDED]


def plan_of(root, workload, mode, clients):
    works, absent = document.fixture(root / "data")
    return works, next(p for p in document.plans(works, absent, clients) if p[:2] == (workload, mode))


@pytest.mark.parametrize("count", surreal.driver.COUNTS)
def test_embedded_document_clients(embedded, count):
    checks = []
    rows = list(surreal.pilot(surreal.EMBEDDED, count, cell=fake_cell(checks)))
    assert tuple((r["cell"], r["mode"]) for r in rows) == surreal.driver.DOCUMENT_CASES
    assert checks == [None] * len(rows)
    for row in rows:
        assert row["connections"] == 1 and row["settings"]["sync"] == "1s"
        assert row["observer_matches_acknowledged"] and row["reopened_matches_acknowledged"], row["errors"]
        assert (
            row["attempted"] + row["unfinished"]
            == row["planned"]
            == 16 * count
            == len(row["trace"]) + row["unfinished"]
        )
        if row["mode"] == "hot" and not row["ok"]:
            # Whether two hot writes collide depends on timing. Nothing else may fail.
            assert count > 1 and row["conflicts"] == row["failed"] == len(row["errors"])
            continue
        assert row["ok"], row["errors"]
        assert row["successful"] == 16 * count and row["final_snapshots_verified"] == count
        final = 256 + 8 * count if row["cell"] == "D06" else 256
        assert row["scanned_rows"] == [256] * count + [final] * (count + 2)


@pytest.mark.parametrize("kept", [True, False])
@pytest.mark.parametrize("workload", ["D04b", "D05"])
def test_conflict_keeps_the_acknowledged_prefix(embedded, tmp_path, monkeypatch, workload, kept):
    works, plan = plan_of(tmp_path, workload, "hot", 2)
    form = workload.lower()
    send = getattr(embedded, form)
    calls = []

    def write(engine, values):
        calls.append(1)
        if len(calls) == 5:
            raise RuntimeError(CONFLICT)
        if kept or len(calls) != 4:
            send(engine, values)

    monkeypatch.setattr(embedded, form, write)
    row = surreal.trial(tmp_path, surreal.EMBEDDED, plan, works, fake_cell())
    assert not row["ok"] and not row["reopened_verified"]
    assert row["conflicts"] == row["failed"] == 1 and row["final_snapshots_verified"] == 0
    # The other client continues. The one that failed sends nothing more.
    assert row["successful"] == len(calls) - 1 and row["successful"] + 1 + row["unfinished"] == 32
    if kept:
        assert row["observer_matches_acknowledged"] and row["reopened_matches_acknowledged"]
    elif workload == "D05":
        # A lost append can never be overwritten by a later one.
        assert row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is False
        assert "state differs from acknowledged operations" in row["errors"]


@pytest.mark.parametrize("written", [True, False])
def test_lost_reply_is_indeterminate(embedded, tmp_path, monkeypatch, written):
    works, plan = plan_of(tmp_path, "D05", "hot", 1)
    send = embedded.d05

    def write(engine, values):
        if written:
            send(engine, values)
        raise TimeoutError("no response")

    monkeypatch.setattr(embedded, "d05", write)
    row = surreal.trial(tmp_path, surreal.EMBEDDED, plan, works, fake_cell())
    assert not row["ok"] and row["timeouts"] == 1 and row["conflicts"] == 0
    assert row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is None


def test_unrelated_change_fails(embedded, tmp_path, monkeypatch):
    works, plan = plan_of(tmp_path, "D04a", "disjoint", 2)
    send = embedded.d04a

    def corrupt(engine, values):
        send(engine, values)
        engine.cx.query("UPDATE $rid UNSET title RETURN NONE", {"rid": values["rid"]}).execute()

    monkeypatch.setattr(embedded, "d04a", corrupt)
    row = surreal.trial(tmp_path, surreal.EMBEDDED, plan, works, fake_cell())
    assert row["successful"] == 32 and not row["ok"] and row["final_snapshots_verified"] == 0
    assert row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is False


def test_served_failure_after_the_trial_keeps_the_row(tmp_path, monkeypatch):
    works, plan = plan_of(tmp_path, "D05", "disjoint", 1)
    _, _, initial, _, expected, _ = plan

    @contextmanager
    def store(*args, create):
        state = iter([initial, expected, expected])
        session = SimpleNamespace(update=lambda key, op: None, all_rows=lambda: next(state).items())

        @contextmanager
        def connect():
            yield session, 1

        yield connect, {}
        raise RuntimeError("server exit 1")

    monkeypatch.setattr(surreal, "store", store)
    row = surreal.trial(tmp_path, surreal.SERVED, plan, works, fake_cell())
    assert row["successful"] == 16 and row["observer_matches_acknowledged"]
    assert not row["ok"] and not row["restart_verified"] and row["reopened_matches_acknowledged"] is None
    assert row["errors"] == ["RuntimeError: server exit 1"]


def test_failed_observer_scan_still_checks_the_reopened_store(embedded, tmp_path, monkeypatch):
    works, plan = plan_of(tmp_path, "D04a", "disjoint", 1)
    scan = document.EngineSession.all_rows
    scans = []

    def all_rows(session):
        scans.append(1)
        # The client scans before and after its writes. The third scan is the live observer.
        if len(scans) == 3:
            raise TimeoutError("no response")
        return scan(session)

    monkeypatch.setattr(document.EngineSession, "all_rows", all_rows)
    row = surreal.trial(tmp_path, surreal.EMBEDDED, plan, works, fake_cell())
    assert len(scans) == 4 and row["successful"] == 16
    assert row["observer_matches_acknowledged"] is None and row["reopened_matches_acknowledged"] is True
    assert not row["ok"] and row["errors"] == ["observer: TimeoutError: no response"]


@pytest.mark.parametrize("fails", [True, False])
def test_setup_keeps_stdout_for_json_and_restores_the_poll(capsys, fails):
    lane = sys.modules[document.ENGINES[surreal.SERVED].__module__]
    poll = lane.INDEX_POLL_S
    assert poll == 5.0

    class Engine:
        INDEXES = [("ix", "type")]

        def _load_statement(self, batch):
            print("transient conflict, retrying")

        def count(self):
            return 0 if fails else 1

        def _define_index(self, name, fields):
            assert lane.INDEX_POLL_S < 1

    with pytest.raises(RuntimeError, match="lost documents") if fails else nullcontext():
        surreal.load(Engine(), {"k": {}})
    assert lane.INDEX_POLL_S == poll
    out, err = capsys.readouterr()
    assert out == "" and "transient conflict" in err


def test_wrong_release_fails_before_requests(embedded, monkeypatch):
    monkeypatch.setitem(surreal.SERVER, surreal.EMBEDDED, "wrong")
    with pytest.raises(ValueError, match="unexpected surrealdb_embedded version"):
        next(surreal.pilot(surreal.EMBEDDED, 1, cell=fake_cell()))
    monkeypatch.setattr(surreal, "SDK", "wrong")
    with pytest.raises(ValueError, match="unexpected SurrealDB packages"):
        next(surreal.pilot(surreal.EMBEDDED, 1, cell=fake_cell()))


def test_the_container_runs_the_lane_image():
    _, engines = surreal.driver.kv_modules()
    module = sys.modules[document.ENGINES[surreal.SERVED].__module__]
    assert engines.SURREAL_IMAGE == module.IMAGE


@pytest.mark.parametrize("backend, count", [("sqlite", 1), (surreal.SERVED, 3)])
def test_unsupported_trial(backend, count):
    with pytest.raises(ValueError, match="unsupported"):
        next(surreal.pilot(backend, count, cell=fake_cell()))
