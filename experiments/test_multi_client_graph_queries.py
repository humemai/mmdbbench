"""The LSQB and SNB read trials on embedded SurrealDB, and that a failing or wrong query cannot pass."""

from argparse import Namespace
from contextlib import contextmanager, nullcontext
from datetime import date
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_graph_queries as queries  # noqa: E402
import shared_pilot  # noqa: E402

BACKEND = "surrealdb_embedded"
COUNTS = {"lsqb": 9, "snb": 114, "snb-bi": 60}


def fake_cell(checks=None):
    checks = [] if checks is None else checks
    return SimpleNamespace(cpu_window=nullcontext, check=checks.append, memory_mib=2048, store_dir=None)


@pytest.fixture
def surrealdb():
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    pytest.importorskip("sqlean")


def test_views_off_arms_have_no_snb_interactive():
    off = set(queries.driver.ARCADE_NOGAV)
    assert len(off) == 4 and off <= set(queries.backends("lsqb")) and off <= set(queries.backends("snb-bi"))
    assert set(queries.backends("snb")) == set(queries.BACKENDS) - off
    assert set(queries.BACKENDS) == set(queries.driver.GRAPH_QUERIES)


def test_a_stored_date_differs_from_its_spelling():
    assert queries.digest([{"birthday": date(2000, 1, 2)}]) != queries.digest([{"birthday": "2000-01-02"}])


@pytest.mark.parametrize("ok, planned", [(False, 0), (True, 0), (False, 60)])
def test_only_a_trial_that_sent_nothing_may_lack_a_budget_receipt(capsys, ok, planned):
    row = {"backend": "neo4j", "clients": 1, "cell": "BI1-BI20", "mode": "read", "ok": ok, "planned": planned}
    child = Namespace(stdout=[json.dumps(row)], stdin=io.StringIO(), wait=lambda: 1)
    args = Namespace(backend="neo4j", clients=[1], graph=True, graph_suite="snb-bi")
    expected = (SystemExit, None) if not ok and not planned else (ValueError, "budget checks")
    with pytest.raises(expected[0], match=expected[1]):
        shared_pilot.relay(child, "0" * 64, args, "0-1")
    if expected[0] is SystemExit:
        assert json.loads(capsys.readouterr().out)["budget_checks"] == []


@pytest.mark.parametrize("suite", [s for s in queries.SUITES if s != "base"])  # no SurrealDB base here
def test_clients(surrealdb, suite):
    checks = []
    (row,) = queries.container_pilot(BACKEND, 2, cell=fake_cell(checks), suite=suite)
    assert row["ok"], row["errors"]
    assert checks == [None]
    assert row["single_client_failures"] == {}
    assert row["planned"] == row["successful"] == 2 * COUNTS[suite] == 2 * sum(row["binding_counts"].values())
    assert row["connections"] == 1 and row["final_snapshots_verified"] == 2
    assert row["observer_matches_acknowledged"] and row["reopened_matches_acknowledged"]
    # Each client starts at another binding.
    assert row["first_requests"][0] != row["first_requests"][1]


@pytest.mark.parametrize("fault", ["wrong answer", "error", "lost reply"])
def test_a_query_that_fails_alone_is_recorded_and_not_sent_again(surrealdb, monkeypatch, fault):
    cls = queries.lsqb.ENGINES[BACKEND]
    sql = cls.sql
    calls = []

    def read(engine, qid, binding):
        if qid != "LSQB3":
            return sql(engine, qid, binding)
        calls.append(qid)
        if fault == "error":
            raise RuntimeError("cannot express")
        if fault == "lost reply":
            raise TimeoutError("no response")
        return [(-1,)]

    monkeypatch.setattr(cls, "sql", read)
    (row,) = queries.container_pilot(BACKEND, 2, cell=fake_cell(), suite="lsqb")
    assert not row["ok"]
    assert calls == ["LSQB3"]
    assert list(row["single_client_failures"]) == ["LSQB3"]
    # The other queries still run concurrently.
    assert row["planned"] == row["successful"] == 16
    assert all(request["key"][0] != "LSQB3" for request in row["trace"])


def test_every_query_failing_cannot_pass(surrealdb, monkeypatch):
    def read(engine, qid, binding):
        raise RuntimeError("no")

    monkeypatch.setattr(queries.lsqb.ENGINES[BACKEND], "sql", read)
    (row,) = queries.container_pilot(BACKEND, 1, cell=fake_cell(), suite="lsqb")
    assert not row["ok"] and row["planned"] == 0 and len(row["single_client_failures"]) == 9


def test_a_wrong_answer_under_concurrency_fails(surrealdb, monkeypatch):
    cls = queries.lsqb.ENGINES[BACKEND]
    sql = cls.sql
    seen = []

    def read(engine, qid, binding):
        seen.append(qid)
        # Right for the single client, wrong from the second time on.
        return [(-1,)] if seen.count(qid) > 1 else sql(engine, qid, binding)

    monkeypatch.setattr(cls, "sql", read)
    (row,) = queries.container_pilot(BACKEND, 2, cell=fake_cell(), suite="lsqb")
    assert not row["ok"] and row["single_client_failures"] == {}
    assert row["failed"] == 2 and row["successful"] == 0


def test_a_changed_record_fails(surrealdb, monkeypatch):
    cls = queries.lsqb.ENGINES[BACKEND]
    sql = cls.sql
    calls = []

    def read(engine, qid, binding):
        calls.append(qid)
        # After the single client has sent all nine queries.
        if len(calls) == 10:
            engine.cx.query("CREATE tag:999999 RETURN NONE").execute()
        return sql(engine, qid, binding)

    monkeypatch.setattr(cls, "sql", read)
    (row,) = queries.container_pilot(BACKEND, 1, cell=fake_cell(), suite="lsqb")
    assert not row["ok"] and row["successful"] == 9 and row["final_snapshots_verified"] == 0
    assert row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is False
    assert "state differs from the loaded state" in row["errors"]


def test_a_database_that_cannot_load_is_recorded(surrealdb, monkeypatch):
    def load(engine, data_dir):
        raise RuntimeError("cannot load")

    monkeypatch.setattr(queries.lsqb.ENGINES[BACKEND], "_load_data", load)
    (row,) = queries.container_pilot(BACKEND, 1, cell=fake_cell(), suite="lsqb")
    assert not row["ok"] and row["successful"] == 0
    assert "RuntimeError: cannot load" in row["errors"]


def test_open_sessions_hold_different_bi15_names():
    @contextmanager
    def connect():
        yield SimpleNamespace(client=SimpleNamespace()), 0

    named = queries.own_bi15_names(connect, *queries.BI15_NAMES["arangodb"])
    with named() as (first, _), named() as (second, _):
        assert (first.client.WEIGHT15, second.client.WEIGHT15) == ("weight15", "weight15_1")
    # A client that runs alone keeps the lane's name.
    with named() as (alone, _):
        assert alone.client.WEIGHT15 == "weight15"
    assert set(queries.SCRATCH["arangodb", "snb-bi"]) == {"weight15", "weight15_1", "weight15_2", "weight15_3"}


@pytest.mark.parametrize("message, retried", [("ConcurrentModificationException: Please retry", 2), ("no", 0)])
def test_only_a_conflict_is_rerun_and_counted(message, retried):
    calls = []

    def writing_rows(text, params):
        calls.append(text)
        if len(calls) <= 2:
            raise RuntimeError(message)
        return [(1,)]

    client = SimpleNamespace(writing_rows=writing_rows)
    retries = []
    queries.retry_writes(client, retries)
    if retried:
        assert client.writing_rows("q", {}) == [(1,)]
    else:
        with pytest.raises(RuntimeError, match="no"):
            client.writing_rows("q", {})
    assert len(retries) == retried and len(calls) == retried + 1


def test_a_conflict_that_outlasts_the_retries_stays_a_conflict(monkeypatch):
    monkeypatch.setattr(queries.time, "sleep", lambda s: None)

    def writing_rows(text, params):
        raise ValueError("ConcurrentModificationException: Please retry")

    client = SimpleNamespace(writing_rows=writing_rows)
    retries = []
    queries.retry_writes(client, retries)
    with pytest.raises(ValueError) as failure:
        client.writing_rows("q", {})
    assert queries.conflict_of("arcadedb_embedded")(failure.value)
    assert len(retries) == 200  # client_runner.MAX_RETRIES


def test_the_pilot_treats_the_views_off_servers_as_servers():
    import shared_pilot

    for name in shared_pilot.GRAPH_ARCADE_SERVER_NOGAV:
        assert name in shared_pilot.SERVED
        assert name in shared_pilot.RESTART
        assert name in shared_pilot.MUSL_IMAGES


def test_a_study_of_snb_interactive_lists_no_cell_for_a_view_off_arm():
    from graph_lanes import graph_cells

    names = ["arcadedb_server", "arcadedb_server_nogav", "arcadedb_server_native_nogav"]
    assert {c["backend"] for c in graph_cells.cell_list(names, "snbiv1_sf1")} == {"arcadedb_server"}
    assert {c["backend"] for c in graph_cells.cell_list(names, "snbbi_sf1")} == set(names)
