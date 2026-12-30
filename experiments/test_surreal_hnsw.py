"""A flat KNN latency does not mean the index is done compacting."""

from pathlib import Path
import sys
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surreal_common as common  # noqa: E402


def catalog(**changes):
    build = dict(
        status="ready", active=False, compacting=False, queued=False, armed_shards=0, initial=0, pending=0, updated=0
    )
    return {"building": {**build, **changes}}


@pytest.mark.parametrize("flag", ["active", "compacting", "queued", "armed_shards", "pending"])
def test_ready_can_still_be_busy(flag):
    value = True if flag in ("active", "compacting", "queued") else 1
    assert not common._hnsw_idle(catalog(**{flag: value}))
    assert not common._hnsw_idle(catalog(status="indexing"))
    assert common._hnsw_idle(catalog())


def test_completed_rows_are_not_backlog():
    assert common._hnsw_idle(catalog(initial=50000, updated=1))
    assert not common._hnsw_idle({"building": {"status": "indexing"}})
    with pytest.raises(RuntimeError, match="build failed"):
        common._hnsw_idle({"building": {"status": "error", "error": "failed"}})


@pytest.mark.parametrize(
    "info",
    [None, {}, {"building": {"status": "ready"}}, catalog(active=0), catalog(pending=False), catalog(status="failed")],
)
def test_bad_catalog_fails_closed(info):
    with pytest.raises(RuntimeError, match="HNSW"):
        common._hnsw_idle(info)


@pytest.mark.parametrize("table,index", [("items", "ix"), ("records", "ix_emb")])
def test_waits_inside_build_for_the_named_index(table, index):
    db = Mock()
    reads = Mock()
    reads.execute.side_effect = [[catalog(compacting=True)], [catalog(queued=True)], [catalog()]]

    def query(sql, params=None):
        if params is not None:
            assert sql.startswith("SELECT id FROM " + table)
            return Mock()
        assert sql == f"INFO FOR INDEX {index} ON {table}"
        return reads

    db.query.side_effect = query
    result = common.await_hnsw_settled(db, table, "embedding", 3, index=index, sleep=lambda t: None)
    assert result["settle_index_checks"] == 3
    assert result["settle_probes"] >= common.SETTLE_WINDOW + 2


def test_busy_index_cannot_bypass_deadline(monkeypatch):
    db = Mock()
    db.query.return_value.execute.return_value = [catalog(active=True)]
    clock = [0.0]
    monkeypatch.setattr("time.perf_counter", lambda: clock[0])

    def sleep(interval):
        clock[0] += interval

    with pytest.raises(RuntimeError, match="did not settle"):
        common.await_hnsw_settled(db, "items", "embedding", 3, index="ix", sleep=sleep, deadline_s=2)
    assert any("INFO FOR INDEX" in call.args[0] for call in db.query.call_args_list)
