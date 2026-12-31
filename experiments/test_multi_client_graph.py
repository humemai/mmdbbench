"""Check the real graph lane and ensure incorrect answers cannot pass the pilot."""

from contextlib import contextmanager, nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace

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


def fake_cell(checks=None):
    checks = [] if checks is None else checks
    return SimpleNamespace(cpu_window=nullcontext, check=checks.append, memory_mib=2048, store_dir=None)


@pytest.fixture
def surrealdb():
    pytest.importorskip("surrealdb")
    pytest.importorskip("surrealdb_embedded")
    return graph.ENGINES["surrealdb_embedded"]


@pytest.mark.parametrize("count", graph.driver.COUNTS)
def test_embedded_surrealdb_clients(surrealdb, count):
    checks = []
    rows = list(graph.container_pilot("surrealdb_embedded", count, cell=fake_cell(checks)))
    assert [row["cell"] for row in rows] == [*graph.CELLS, graph.ANALYTICS]
    assert checks == [None] * 6
    for row in rows:
        assert row["ok"], row["errors"]
        assert row["connections"] == 1 and row["final_snapshots_verified"] == count
        assert row["observer_matches_acknowledged"] and row["reopened_matches_acknowledged"]
        assert row["reopened_verified"] and "restart_verified" not in row
        each = 4 if row["cell"] == graph.ANALYTICS else 1
        assert row["planned"] == row["successful"] == each * count
    assert rows[2]["form"] == {"G03": "native"}
    assert rows[5]["form"] == {q: "sql" for q in ("G06", "G07", "G08", "G09")}


@pytest.mark.parametrize("fault", ["wrong answer", "conflict", "lost reply"])
def test_surrealdb_failures_are_kept_and_sent_once(surrealdb, tmp_path, monkeypatch, fault):
    calls = []

    def read(engine, qid, binding):
        calls.append(qid)
        if fault == "conflict":
            raise RuntimeError("Transaction conflict: Operation failed. Try again.")
        if fault == "lost reply":
            raise TimeoutError("no response")
        return []

    monkeypatch.setattr(surrealdb, "sql", read)
    row = graph.container_trial(tmp_path, "surrealdb_embedded", "G01", 2, fake_cell())
    assert not row["ok"] and not row["reopened_verified"]
    assert calls == ["G01", "G01"] and row["failed"] == 2 and row["final_snapshots_verified"] == 0
    assert row["timeouts"] == (2 if fault == "lost reply" else 0)
    assert row["conflicts"] == (2 if fault == "conflict" else 0)
    assert row["observer_matches_acknowledged"] and row["reopened_matches_acknowledged"]


def test_surrealdb_changed_edge_fails(surrealdb, tmp_path, monkeypatch):
    read = surrealdb.sql

    def change(engine, qid, binding):
        answer = read(engine, qid, binding)
        engine.cx.query("UPDATE knows SET since += 1 RETURN NONE").execute()
        return answer

    monkeypatch.setattr(surrealdb, "sql", change)
    row = graph.container_trial(tmp_path, "surrealdb_embedded", "G01", 1, fake_cell())
    assert row["successful"] == 1 and not row["ok"] and row["final_snapshots_verified"] == 0
    assert row["observer_matches_acknowledged"] is row["reopened_matches_acknowledged"] is False
    assert "state differs from the fixture" in row["errors"]


@pytest.mark.parametrize(
    "fault", [None, "wrong answer", "lost reply", "lost on restart", "server exit", "observer error"]
)
def test_neo4j_trial_with_a_substitute_store(tmp_path, monkeypatch, fault):
    """Neo4j needs its container. This covers the trial's verdicts, not the server."""
    monkeypatch.setattr(graph, "version", lambda package: graph.PINS[package])
    _, oracle = graph.fixture(tmp_path / "expected")
    connections = []

    @contextmanager
    def store(root, backend, name, cell, *, create):
        rows, _ = graph.fixture(root / "data")
        if fault == "lost on restart" and not create:
            rows.popitem()

        def read(binding):
            if fault == "lost reply":
                raise TimeoutError("no response")
            return (
                [] if fault == "wrong answer" else getattr(oracle, graph.graph_cells.BY_ID["G01"]["oracle"])(*binding)
            )

        @contextmanager
        def connect():
            connections.append(create)
            # Two clients connect first. The third connection is the live observer.
            if fault == "observer error" and create and len(connections) == 3:
                raise ConnectionError("no route")
            yield SimpleNamespace(all_rows=lambda: rows.items(), read=read), object()

        yield connect, {}
        if fault == "server exit" and create:
            raise RuntimeError("server exit 1")

    monkeypatch.setattr(graph, "container_store", store)
    row = graph.container_trial(tmp_path, "neo4j", "G01", 2, fake_cell())
    assert row["form"] == {"G01": "cypher"}
    assert row["ok"] is row["restart_verified"] is (fault is None), row["errors"]
    if fault == "lost on restart":
        assert row["observer_matches_acknowledged"] and row["reopened_matches_acknowledged"] is False
    if fault == "server exit":
        assert row["errors"] == ["RuntimeError: server exit 1"] and row["reopened_matches_acknowledged"] is None
    if fault == "observer error":
        assert row["errors"] == ["observer: ConnectionError: no route"]
        assert row["observer_matches_acknowledged"] is None and row["reopened_matches_acknowledged"] is True


@pytest.mark.parametrize("table, row", [("person", (1, "a", True)), ("knows", (1, 2, 3.0)), ("tag", ("1",))])
def test_a_value_of_another_type_is_another_state(table, row):
    with pytest.raises(ValueError, match="unexpected value types"):
        list(graph.snapshot({table: [row]}))


def test_neo4j_keeps_the_lane_memory_in_the_shared_budget():
    assert graph.engine("neo4j", fake_cell()).memory()[:2] == ("1g", "512m")


def test_the_container_runs_the_lane_images():
    _, engines = graph.driver.kv_modules()
    served = sys.modules[graph.ENGINES["surrealdb_server"].__module__]._doc_surreal
    assert engines.SURREAL_IMAGE == served.IMAGE


@pytest.mark.parametrize("backend, count", [("sqlite", 1), ("neo4j", 3)])
def test_unsupported_container_trial(backend, count):
    with pytest.raises(ValueError, match="unsupported"):
        next(graph.container_pilot(backend, count, cell=fake_cell()))


@pytest.mark.parametrize("change", ["string id", "other table"])
def test_surrealdb_endpoint_identity_is_part_of_the_snapshot(surrealdb, change):
    from surrealdb import RecordID

    other = RecordID("person", "2") if change == "string id" else RecordID("tag", 2)
    one = RecordID("person", 1)
    answers = {
        "person": [{"id": one, "pid": 1, "first_name": "a", "city": 1}],
        "knows": [{"id": RecordID("knows", "x"), "in": one, "out": other, "src": 1, "dst": 2, "since": 0}],
        "message": [],
        "tag": [],
        "has_tag": [],
    }
    engine = SimpleNamespace(_last=lambda text: answers[text.split()[-1]])
    with pytest.raises(ValueError, match="expected an integer person record"):
        list(graph.SurrealSession(engine, "G01").all_rows())


@pytest.mark.parametrize(
    "extra",
    [None, ("KNOWS", ["Person"], ["Tag"], 1, 7, {"since": 0}), ("LIKES", ["Person"], ["Tag"], 1, 7, {}), "node"],
)
def test_neo4j_snapshot_reads_every_node_and_relationship(extra):
    nodes = [(["Person"], {"id": 1, "first_name": "a", "city": 1}), (["Tag"], {"id": 7})]
    edges = []
    if extra == "node":
        nodes.append((["Other"], {"id": 1}))
    elif extra:
        edges.append(extra)
    engine = SimpleNamespace(run=lambda text, params: edges if "-[r]->" in text else nodes)
    session = graph.Neo4jSession(engine, "G01")
    if extra is None:
        assert dict(session.all_rows()) == {("person", 1): (1, "a", 1), ("tag", 7): (7,)}
    else:
        with pytest.raises(ValueError, match="unexpected"):
            list(session.all_rows())


@pytest.mark.parametrize("applied", [("1.00GiB", "512.00MiB"), ("1.00GiB", "1.00GiB"), ("1.00GiB",)])
def test_neo4j_memory_settings_must_be_applied(applied):
    names = ("server.memory.heap.max_size", "server.memory.pagecache.size")
    client = SimpleNamespace(run=lambda text, params: list(zip(names, applied)))
    if applied == ("1.00GiB", "512.00MiB"):
        assert graph.neo4j_applied(client, "1g", "512m") == dict(zip(names, applied))
    else:
        with pytest.raises(ValueError, match="neo4j applied"):
            graph.neo4j_applied(client, "1g", "512m")


def test_surrealdb_extra_property_fails_the_snapshot(surrealdb, tmp_path, monkeypatch):
    read = surrealdb.sql

    def add(engine, qid, binding):
        answer = read(engine, qid, binding)
        engine.cx.query("UPDATE person SET extra = 42 RETURN NONE").execute()
        return answer

    monkeypatch.setattr(surrealdb, "sql", add)
    row = graph.container_trial(tmp_path, "surrealdb_embedded", "G01", 1, fake_cell())
    assert not row["ok"] and row["final_snapshots_verified"] == 0
    assert any("unexpected fields in person" in error for error in row["errors"])


@pytest.mark.parametrize("cause, raised", [(TimeoutError("timed out"), TimeoutError), (OSError("reset"), RuntimeError)])
def test_neo4j_wrapped_timeout_is_a_timeout(cause, raised):
    def fail(qid, binding):
        raise RuntimeError("service unavailable") from cause

    engine = SimpleNamespace(FORMS={"G01": ["cypher"]}, cypher=fail)
    with pytest.raises(raised, match="service unavailable"):
        graph.Neo4jSession(engine, "G01").read((1,))
