"""Exercise embedded document operations through independent clients on the same store."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_document as doc  # noqa: E402


@pytest.mark.parametrize("count", doc.driver.COUNTS)
@pytest.mark.parametrize("backend", doc.VERSIONS)
def test_document_clients(count, backend):
    results = list(doc.pilot(count, backend))
    assert [(r["cell"], r["mode"]) for r in results] == [
        ("D01", "read"),
        ("D04a", "disjoint"),
        ("D04b", "disjoint"),
        ("D04b", "hot"),
        ("D05", "disjoint"),
        ("D05", "hot"),
        ("D06", "disjoint"),
    ]
    for row in results:
        assert row["backend"] == backend
        assert row["ok"], row
        assert row["connections"] == row["final_snapshots_verified"] == count
        assert row["planned"] == row["attempted"] == row["successful"] == 16 * count
        assert 1 <= row["peak_in_flight"] <= count


def test_hot_append_order_and_preservation(tmp_path):
    works, absent = doc.fixture(tmp_path)
    _, _, initial, streams, expected, prefixes = next(p for p in doc.plans(works, absent, 4) if p[:2] == ("D05", "hot"))
    key = streams[0][0][0]
    assert {k for stream in streams for k, _ in stream} == {key}
    assert {k for k in initial if initial[k] != expected[k]} == {key}
    original = works[key]
    appended = [op["keyword"] for stream in streams for _, op in stream]
    assert len({k["id"] for k in appended}) == 64
    modified = {
        **original,
        "keywords": original["keywords"] + appended,
        "cited_by_count": original["cited_by_count"] + 64,
    }
    assert expected[key] == doc.canonical(modified, prefixes[key])
    modified["keywords"][-2:] = reversed(modified["keywords"][-2:])
    assert expected[key] != doc.canonical(modified, prefixes[key])


def test_upsert_inserts_and_updates(tmp_path):
    works, absent = doc.fixture(tmp_path)
    _, _, initial, streams, expected, _ = next(p for p in doc.plans(works, absent, 4) if p[0] == "D06")
    keys = {key for stream in streams for key, _ in stream}
    assert len(keys) == 64
    assert keys - initial.keys() == set(absent)
    assert expected.keys() == initial.keys() | keys
    for stream in streams:
        for key, op in stream:
            want = {**works.get(key, {"id": key}), "type": op["type"], "cited_by_count": op["cited_by_count"]}
            assert expected[key] == doc.canonical(want)


@pytest.mark.parametrize("backend", doc.VERSIONS)
def test_unrelated_change_fails_final_check(tmp_path, monkeypatch, backend):
    works, absent = doc.fixture(tmp_path)
    cell, mode, initial, streams, expected, prefixes = next(p for p in doc.plans(works, absent, 2) if p[0] == "D04a")
    connect = doc.store(tmp_path, tmp_path / "store", cell, prefixes, backend)
    update = doc.ENGINES[backend].d04a

    def corrupt(eng, key, status, count):
        update(eng, key, status, count)
        eng.cx.execute("UPDATE works SET doc = json_remove(doc, '$.title') WHERE id = ?", (key,))

    monkeypatch.setattr(doc.ENGINES[backend], "d04a", corrupt)
    result = doc.driver.run_trial(connect, mode, initial, streams, expected)
    assert not result["ok"]
    assert result["successful"] == 32
    assert result["final_snapshots_verified"] == 0
    assert all("final snapshot mismatch" in error for error in result["errors"])


def test_busy_writer_is_not_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(doc.driver, "DEADLINE", 1)
    works, absent = doc.fixture(tmp_path)
    cell, mode, initial, streams, expected, prefixes = next(p for p in doc.plans(works, absent, 2) if p[0] == "D04a")
    connect = doc.store(tmp_path, tmp_path / "store", cell, prefixes)
    with connect() as (blocker, _):
        blocker.eng.begin()
        result = doc.driver.run_trial(connect, mode, initial, streams, expected)
        assert not result["ok"]
        assert result["busy"] == result["failed"] == result["attempted"] == 2
        assert result["unfinished"] == 30
        assert result["final_snapshots_verified"] == 0
        blocker.eng.rollback()
        assert doc.driver.snapshot(blocker) == initial


@pytest.mark.parametrize("backend", doc.VERSIONS)
def test_wrong_release_fails_before_requests(monkeypatch, backend):
    monkeypatch.setitem(doc.VERSIONS, backend, "wrong")
    row = next(doc.pilot(1, backend))
    assert not row["ok"] and not row["attempted"]
    assert "unexpected" in row["errors"][0]


def test_the_lane_comparison_keeps_the_lanes_float_tolerance():
    same = doc.lane_canonical
    assert same({"score": 0.1}) == same({"score": 0.10000000000000002})
    assert same({"score": 0.1}) != same({"score": 0.100001})
    assert same({"n": 1234567890123.0}) == same({"n": 1234567890123})
