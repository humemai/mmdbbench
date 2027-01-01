"""Verify trial evidence and reject plausible aggregate counts with wrong outcomes."""

import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_client_tpcc as pilot  # noqa: E402


def test_fresh_copies_and_reopened_checks():
    pytest.importorskip("sqlean")
    rows = list(pilot.pilot("sqlite", pilot.driver.COUNTS))
    assert [r["clients"] for r in rows] == [1, 2, 4]
    assert len({r["tpcc_stream_sha256"] for r in rows}) == 1
    for r in rows:
        assert r["ok"] and r["answer_ok"] and r["stream_verified"]
        assert r["max_tries"] == 1 and r["conflicts"] == r["retries"] == 0
        assert r["durability"]["durability_class"] == "bounded" and r["settings"]["journal_mode"] == "WAL"
        assert r["client_mode"] == "processes"
        assert (r["client_windows_overlap"] is None) == (r["clients"] == 1)
        assert (r["ops"], r["warm_ops"]) == pilot.SHORT
        assert r["per_client"] == [r["ops"] // r["clients"]] * r["clients"]
        assert {k: v["count"] for k, v in r["transactions"].items()} == {
            k: r["ops"] * pct // 100 for k, pct in pilot.tpcc.MIX.items()
        }
        assert r["rolled_back"] == r["rollbacks_due"] and r["failed_transactions"] == 0
        json.dumps(r)


def test_check_transaction_positions_and_outcomes():
    planned = [("new_order", {}), ("new_order", {"rollback": True})]
    answers = [(0, ("new_order", "committed")), (1, ("new_order", "rolled back"))]
    got = {"runs": [1, 1], "per_client": [1, 1], "answers": answers[::-1], "warm_answers": answers}

    def verified(**overrides):
        return pilot.tpcc._verified_stream({**got, **overrides}, planned, planned, 2)

    assert verified()
    assert not verified(runs=[0, 2])
    assert not verified(per_client=[2, 0])
    assert not verified(answers=answers[:1] * 2)
    assert not verified(warm_answers=[(0, answers[1][1]), (1, answers[0][1])])
    assert not verified(answers=[answers[0], (1, ("new_order", "failed"))])


@pytest.mark.parametrize("lane_retries", [False, True])
@pytest.mark.parametrize("mode", ["threads", "processes"])
def test_pilot_policy_reaches_both_client_factories(monkeypatch, lane_retries, mode):
    class Refused:
        name = "sqlite"
        cpus, mem_gb, durability = "0", 2, "bounded"

        def client_mode(self, writes):
            return mode

        def client_thread_copy(self):
            return self

        def client_state(self):
            return {}

        def client_connect(self, writes):
            pass

        def begin(self):
            raise RuntimeError("conflict")

        def rollback(self):
            pass

        def is_conflict(self, exc):
            return str(exc) == "conflict"

    def run(opener, warm, timed, *args, **kwargs):
        factory, params = opener
        client = factory(**params)
        return {
            "runs": [1],
            "per_client": [1],
            "client_windows_overlap": None,
            "wall_s": 1,
            "ops_after_window": 0,
            "answers": [(0, client.op(timed[0]))],
            "warm_answers": [(0, client.op(warm[0]))],
            "warm_ops": 1,
        }

    t = pilot.tpcc
    monkeypatch.setitem(pilot.table_engines.ENGINES, "sqlite", lambda **kwargs: Refused())
    monkeypatch.setattr(t, "warehouses_of", lambda eng: 1)
    monkeypatch.setattr(t, "stream", lambda *args: [("new_order", {"rollback": True})])
    monkeypatch.setattr(t.time, "sleep", lambda _: None)
    monkeypatch.setattr(t.client_runner, "run", run)
    limit = t.MAX_TRIES if lane_retries else 1
    row = t.run_cell(Refused(), {"workload": "tpcc"}, {}, transactions=1, warm=1, pilot=True, lane_retries=lane_retries)
    assert row["max_tries"] == limit and row["retries"] == 2 * (limit - 1)
    assert row["failed_transactions"] == 2 and row["warm_failed"] == 1 and row["warm_retries"] == limit - 1
    assert row["planned_rollbacks"] == row["failed_before_rollback"] == 2
    assert row["pending_check"]["rollbacks_due"] == 0 and not row["stream_verified"]
    legacy = t.run_cell(Refused(), {"workload": "tpcc"}, {}, transactions=1, warm=1)
    assert legacy["retries"] == 2 * (t.MAX_TRIES - 1) and "max_tries" not in legacy
