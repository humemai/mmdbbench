"""Verify SNB shared reads and the pilot's failure checks."""

import json
import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_snb_reads as reads  # noqa: E402


@pytest.fixture(autouse=True)
def cell_share(monkeypatch):
    # A host-wide affinity mask can be much wider than the CPU budget of a test runner.
    monkeypatch.setenv("MMDB_CELL_CORES", str(min(2, len(os.sched_getaffinity(0)))))


@pytest.mark.parametrize("backend", reads.VERSIONS)
@pytest.mark.parametrize("clients", reads.driver.COUNTS)
def test_clients(backend, clients):
    pytest.importorskip("sqlean")
    pytest.importorskip("ladybug" if backend == "ladybugdb" else backend)
    (row,) = reads.pilot(clients, backend)
    assert row["ok"], row
    assert row["backend"] == backend and row["version"] == reads.VERSIONS[backend]
    assert row["lane"] == "graph_snb" and row["profile"] == "micro" and row["mode"] == "read"
    assert row["connections"] == row["final_snapshots_verified"] == clients
    assert row["observed"] == row["expected"] == row["initial"] and row["reopened_verified"]
    counts = row["initial"]["counts"]
    assert set(counts) == set(reads.snb.sd.FILES)
    assert sum(counts[n] for n in reads.snb.sd.NODES) == 381
    assert sum(counts[f] for f, *_ in reads.snb.sd.EDGES) == 1740
    assert 1 <= row["peak_in_flight"] <= clients
    bindings = {f"IC{i}": 6 for i in range(1, 13)}
    bindings.update(IC13=5, IC14=5, IS1=5, IS2=6, IS3=5, IS4=4, IS5=4, IS6=4, IS7=4)
    assert row["binding_counts"] == bindings
    forms = dict.fromkeys(bindings, "cypher")
    if backend == "humemdb":
        forms["IC14"] = "sql"
    assert row["forms"] == forms
    keys = [(qid, i) for qid, count in bindings.items() for i in range(count)]
    assert row["planned"] == row["attempted"] == row["successful"] == clients * len(keys)
    for client in range(clients):
        assert [r["key"] for r in row["trace"] if r["client"] == client] == keys[client:] + keys[:client]
    json.dumps(row)


@pytest.mark.parametrize("qid", ("IC14", "IS7"))
def test_wrong_answer_fails(monkeypatch, qid):
    pytest.importorskip("sqlean")
    pytest.importorskip("humemdb")
    engine = reads.snb.ENGINES["humemdb"]
    cypher = engine.cypher

    def corrupt(self, query, binding):
        answer = cypher(self, query, binding)
        return answer + [("unexpected",)] if query == qid else answer

    monkeypatch.setattr(engine, "cypher", corrupt)
    (row,) = reads.pilot(2)
    assert not row["ok"] and row["failed"] == 2 and row["unfinished"] > 0
    assert all(f"wrong answer for ('{qid}'," in error for error in row["errors"])


@pytest.mark.parametrize("missing", ("binding", "answer"))
def test_incomplete_plan_fails(missing):
    params = {qid: [{}] for qid in reads.snb.sd.READS}
    golden = {qid: [[]] for qid in reads.snb.sd.READS}
    (params if missing == "binding" else golden)["IC3"] = []
    with pytest.raises(ValueError, match="IC3"):
        reads.read_plan(params, golden, 1)


@pytest.mark.parametrize("checkpoint", ("final", "reopen"))
def test_changed_edge_fails_even_with_same_count(monkeypatch, checkpoint):
    pytest.importorskip("sqlean")
    pytest.importorskip("humemdb")
    snapshot = reads.driver.snapshot
    calls = 0

    def changed(session):
        nonlocal calls
        rows = snapshot(session)
        calls += 1
        if calls == (2 if checkpoint == "final" else 3):
            edges = rows["Person_knows_Person"]
            edges[0] = edges[1]
        return rows

    monkeypatch.setattr(reads.driver, "snapshot", changed)
    (row,) = reads.pilot(1)
    assert row["successful"] == row["planned"] and not row["ok"]
    if checkpoint == "final":
        assert row["final_snapshots_verified"] == 0 and row["reopened_verified"]
        assert any("final snapshot mismatch" in error for error in row["errors"])
    else:
        assert row["final_snapshots_verified"] == 1 and not row["reopened_verified"]
        assert row["observed"]["counts"] == row["initial"]["counts"]
        assert row["observed"]["sha256"] != row["initial"]["sha256"]
        assert "reopened snapshot mismatch" in row["errors"]


@pytest.mark.parametrize("backend", reads.VERSIONS)
@pytest.mark.parametrize("clients", reads.driver.COUNTS)
def test_bi_clients(backend, clients):
    pytest.importorskip("sqlean")
    pytest.importorskip("ladybug" if backend == "ladybugdb" else backend)
    (row,) = reads.pilot(clients, backend, "bi")
    excluded = ["BI15", "BI19", "BI20"] if backend == "humemdb" else ["BI15"]
    ids = [f"BI{i}" for i in range(1, 21) if f"BI{i}" not in excluded]
    sql = {"BI1", "BI4", "BI13", "BI16"} if backend == "humemdb" else set()
    assert row["ok"] and row["lane"] == "graph_snb_bi", row
    assert row["excluded_queries"] == excluded
    threads = min(2, len(os.sched_getaffinity(0))) if backend == "ladybugdb" else None
    assert row["worker_pool_threads"] == threads
    empty = {q for q, sizes in row["reference_rows"].items() if not any(sizes)}
    assert empty == {"BI16", "BI17", "BI20"} - set(excluded)
    assert row["forms"] == {q: "sql" if q in sql else "cypher" for q in ids}
    assert row["binding_counts"] == dict.fromkeys(ids, 3)
    assert row["connections"] == row["final_snapshots_verified"] == clients
    assert row["reopened_verified"] and row["initial"] == row["observed"]
    keys = [(q, i) for q in ids for i in range(3)]
    assert row["planned"] == row["attempted"] == row["successful"] == clients * len(keys)
    for client in range(clients):
        assert [r["key"] for r in row["trace"] if r["client"] == client] == keys[client:] + keys[:client]


@pytest.mark.parametrize("backend", reads.VERSIONS)
@pytest.mark.parametrize("clients", reads.driver.COUNTS)
def test_nonempty_controls(backend, clients):
    pytest.importorskip("sqlean")
    pytest.importorskip("ladybug" if backend == "ladybugdb" else backend)
    (row,) = reads.pilot(clients, backend, "bi-positive")
    assert row["ok"] and row["suite"] == "bi-positive", row
    expected = {"BI16": [2], "BI17": [1]}
    if backend == "ladybugdb":
        expected["BI20"] = [1]
    assert row["reference_rows"] == expected
    assert row["excluded_queries"] == (["BI20"] if backend == "humemdb" else [])
    assert row["planned"] == row["successful"] == clients * len(expected)
    assert row["reopened_verified"] and row["final_snapshots_verified"] == clients
    for client in range(clients):
        assert {r["key"] for r in row["trace"] if r["client"] == client} == {(q, 0) for q in expected}


def test_missing_positive_answer_fails(monkeypatch):
    pytest.importorskip("sqlean")
    pytest.importorskip("humemdb")
    monkeypatch.setattr(reads.bi.ENGINES["humemdb"], "sql", lambda self, q, p: [])
    (row,) = reads.pilot(1, "humemdb", "bi-positive")
    assert not row["ok"] and row["failed"] == 1
    assert "wrong answer for ('BI16', 0)" in row["errors"][0]


def test_empty_positive_reference_stops_setup(monkeypatch, tmp_path):
    pytest.importorskip("sqlean")
    reads.snb.add_reference(reads.graph_engines.GraphSQLite)
    source = tmp_path / "source"
    source.mkdir()
    reads.bi.generate(source, "micro")
    reads.bi.add_reference(reads.graph_engines.GraphSQLite)
    monkeypatch.setattr(reads.bi, "positive_bindings", lambda *a, **kw: {"BI16": {}})
    monkeypatch.setattr(reads.bi.ENGINES["sqlite"], "sql", lambda self, q, p: [])
    with pytest.raises(ValueError, match="empty positive reference for BI16"):
        reads.positive_plan(source, tmp_path, "humemdb")


def test_bi_unexpected_refusal_fails(monkeypatch):
    pytest.importorskip("sqlean")
    pytest.importorskip("humemdb")

    def refuse(self, query, binding):
        raise NotImplementedError(f"refused {query}")

    monkeypatch.setattr(reads.bi.ENGINES["humemdb"], "sql", refuse)
    (row,) = reads.pilot(1, "humemdb", "bi")
    assert not row["ok"] and row["failed"] == 1
    assert "refused BI1" in row["errors"][0]
    assert "BI1" not in row["excluded_queries"]


def test_invalid_share_stops_before_load(tmp_path, monkeypatch):
    monkeypatch.setenv("MMDB_CELL_CORES", "0")
    with pytest.raises(SystemExit, match="MMDB_CELL_CORES"):
        reads.trial(tmp_path / "trial", "humemdb", 1)
    assert not (tmp_path / "trial").exists()


def test_preexisting_path_is_preserved(tmp_path):
    marker = tmp_path / "existing"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        reads.trial(tmp_path, "humemdb", 1)
    assert marker.read_text() == "keep"
