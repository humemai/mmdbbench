"""First-attempt checks for the ArcadeDB key-value pilot."""

from contextlib import contextmanager, nullcontext
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_arcade_kv as kv  # noqa: E402


def test_replay_preserves_only_acknowledged_values():
    initial = {"k": {"a": 0, "b": 0}}
    streams = [[("k", {"a": 1}), ("k", {"a": 2})], [("k", {"b": 3})]]
    trace = [
        dict(client=0, key="k", outcome="success"),
        dict(client=1, key="k", outcome="deadline"),
        dict(client=0, key="k", outcome="conflict"),
    ]

    def replay(mode, requests):
        return kv.driver.acknowledged(
            mode, initial, streams, requests, lambda rows, key, fields: rows[key].update(fields)
        )

    assert replay("hot", trace) == {"k": {"a": 1, "b": 3}}
    assert replay("read", trace) == initial
    assert initial["k"]["a"] == 0
    with pytest.raises(ValueError, match="after a failure"):
        replay("hot", [*trace, trace[0]])


@pytest.mark.parametrize("mismatch", [True, False])
def test_conflict_checks_prefix_and_keeps_failure(tmp_path, monkeypatch, mismatch):
    rows = {"k": {"v": 0}}
    writes = []

    def update(key, fields):
        writes.append(fields)
        if len(writes) == 2:
            raise RuntimeError("ConcurrentModificationException")
        rows[key].update(fields)

    @contextmanager
    def connect():
        yield SimpleNamespace(update=update, all_rows=rows.items), 1

    @contextmanager
    def store(*args, create):
        if not create and mismatch:
            rows["k"]["v"] = 0
        yield connect, {}

    monkeypatch.setattr(kv, "embedded", store)
    plan = "hot", {"k": {"v": 0}}, [[("k", {"v": i}) for i in [1, 2, 3]]], {"k": {"v": 3}}
    result = kv.trial(tmp_path, "arcadedb", plan, SimpleNamespace(cpu_window=nullcontext))
    assert writes == [{"v": 1}, {"v": 2}]
    assert not result["ok"] and not result["reopened_verified"]
    assert result["unfinished"] == result["conflicts"] == result["successful"] == 1
    assert result["observer_matches_acknowledged"]
    assert result["reopened_matches_acknowledged"] is not mismatch


@pytest.mark.parametrize("retry", [True, False])
@pytest.mark.parametrize("http", [True, False])
def test_no_hidden_conflict_retries(retry, http):
    _, engines = kv.driver.kv_modules()
    calls = []

    def write(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            if http:
                return SimpleNamespace(status_code=503, text="ConcurrentModificationException")
            raise RuntimeError("ConcurrentModificationException")
        return SimpleNamespace(status_code=200, json=dict)

    if http:
        session = engines.ArcadeServerSession("test", "db", None, retry=retry, http=SimpleNamespace(post=write))
    else:
        db = SimpleNamespace(transaction=nullcontext, command=write)
        session = engines.ArcadeEmbeddedSession(db, retry=retry)
    with nullcontext() if retry else pytest.raises(RuntimeError, match="ConcurrentModificationException"):
        session.update("k", {"v": "new"})
    assert len(calls) == (2 if retry else 1)


@pytest.mark.parametrize("written", [True, False])
def test_lost_reply_is_indeterminate(tmp_path, monkeypatch, written):
    rows = {"k": {"v": 0}}

    def update(key, fields):
        if written:
            rows[key].update(fields)
        raise TimeoutError("no response")

    @contextmanager
    def connect():
        yield SimpleNamespace(update=update, all_rows=rows.items), 1

    @contextmanager
    def store(*args, create):
        yield connect, {}

    monkeypatch.setattr(kv, "embedded", store)
    plan = "hot", {"k": {"v": 0}}, [[("k", {"v": 1})]], {"k": {"v": 1}}
    result = kv.trial(tmp_path, "arcadedb", plan, SimpleNamespace(cpu_window=nullcontext))
    assert not result["ok"] and result["timeouts"] == 1
    assert result["conflicts"] == 0
    assert result["observer_matches_acknowledged"] is None
    assert result["reopened_matches_acknowledged"] is None
    assert len(result["errors"]) == 1
    assert "no response" in result["errors"][0]
