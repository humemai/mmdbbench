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
