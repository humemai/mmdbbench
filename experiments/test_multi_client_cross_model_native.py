"""The cross-model checks on the other deployments: what `shared_pilot` expects of them, and the parts that need no database."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_cross_model_native as native  # noqa: E402
import shared_pilot  # noqa: E402


def test_every_deployment_of_the_lane_has_a_check():
    assert set(native.BACKENDS) | {"humemdb"} == set(native.driver.CROSS_MODEL_PILOT)
    assert set(native.BACKENDS) == set(native.OPENERS)
    assert set(native.BACKENDS) <= set(native.ENGINES)
    assert shared_pilot.COMPOSED == native.COMPOSED in shared_pilot.SERVED
    assert set(native.SERVERS) <= shared_pilot.SERVED


def test_row_modes():
    assert native.modes("changes", 1) == ("disjoint",)
    assert native.modes("changes", 4) == ("disjoint", "rotate")
    assert native.modes("CM07", 4) == ("CM07",)


def test_conflicts_are_told_apart():
    for message in (
        "com.arcadedb.exception.ConcurrentModificationException: Record #1:1",
        "[HTTP 409][ERR 1200] AQL: write-write conflict",
        "Cannot COMMIT: Transaction conflict: Transaction write conflict",
    ):
        assert native.is_conflict(RuntimeError(message)), message
    assert not native.is_conflict(ValueError("CM10: 40 torn writes"))


class Client:
    FORMS = {"CM07": ["cm07", "cm07_update_only"]}
    effort = None

    def cm07(self, binding):
        raise RuntimeError("refused")

    def cm07_update_only(self, binding):
        return {"seeds": [1]}


class Oracle:
    applied = None

    def apply_cm07(self, seeds):
        self.applied = seeds


def test_cm07_sends_one_form_and_does_not_fall_back_on_a_failure():
    fixture = type("F", (), {"params": {"CM07": [{}]}})
    oracle = Oracle()
    with pytest.raises(RuntimeError, match="refused"):
        native.cm07_form(Client(), {}, fixture, oracle)
    assert oracle.applied is None
    client = Client()
    client.cm07_one_request = lambda binding: {"seeds": [2]}
    assert native.cm07_form(client, {}, fixture, oracle) == "cm07_one_request" and oracle.applied == [2]


@pytest.mark.parametrize("op", ["read", "CM10"])
def test_a_database_that_cannot_start_gives_a_failed_row(monkeypatch, tmp_path, op):
    def refuse(*args):
        raise RuntimeError("no server")

    monkeypatch.setitem(native.OPENERS, "postgresql", refuse)
    cell = type("Cell", (), {"store_dir": str(tmp_path)})
    (row,) = native.cell_pilot("postgresql", 2, cell=cell, mode=op)
    assert not row["ok"] and row["planned"] == 0 and row["mode"] == op
    assert "no server" in row["errors"][0] and not list(tmp_path.iterdir())
