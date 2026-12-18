"""T6 in the vector lane (#804): a restart that loses rows is an error, and a served arm's data is in a named volume."""

import pytest

from vector_lane import engines


class _Cfg:
    path = None


class Lossy(engines.Engine):
    arm = "lossy"
    path = "/nonexistent-store"

    def __init__(self):
        self.cfg = _Cfg()
        self.n = 10
        self.opened = 0

    def row_count(self):
        return self.n

    def close(self):
        pass

    def open(self, existing=False):
        self.opened += 1
        self.n = 7  # the store came back with fewer rows


def test_a_store_that_comes_back_with_other_rows_is_an_error(monkeypatch):
    monkeypatch.setattr(engines.pagecache.DROPS, "evict", lambda *a, **k: None)
    e = Lossy()
    with pytest.raises(RuntimeError, match="7 vectors after the restart, 10 before"):
        e.restart_cold()


def test_an_engine_that_cannot_reopen_fails_clearly(monkeypatch):
    monkeypatch.setattr(engines.pagecache.DROPS, "evict", lambda *a, **k: None)

    class Dead(Lossy):
        def open(self, existing=False):
            raise OSError("no such store")

    with pytest.raises(RuntimeError, match="did not come back after the restart"):
        Dead().restart_cold()


def test_every_scheduled_served_arm_keeps_its_store_in_a_named_volume():
    for arm in ("pgvector", "qdrant", "arangodb", "surrealdb_server", "arcadedb_server", "arcadedb_server_native"):
        cls = engines.ENGINES[arm]
        assert issubclass(cls, engines.ServedEngine) and cls.DATA_DIR and cls.RESTARTABLE, arm


def test_arms_the_next_pass_drops_are_not_wired():
    assert not engines.ENGINES["redis"].RESTARTABLE and not engines.ENGINES["mongodb"].RESTARTABLE


def test_qdrant_waits_one_flush_interval_before_the_stop_and_checks_the_state_after():
    """Qdrant does not flush its log at SIGTERM: a stop within the flush interval of the last write restarts into a replayed, half-indexed collection (humemai/mmdbbench#810)."""
    from vector_lane import engines

    assert "before_stop" in vars(engines.Qdrant) and "settle_after_restart" in vars(engines.Qdrant)
    assert engines.ServedEngine.before_stop is not engines.Qdrant.before_stop
