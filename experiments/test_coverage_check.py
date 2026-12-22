"""The list of what is tested (#900): the committed list is right, and each kind of mistake is found."""

import copy

import coverage_check as cc
import pytest

KIT = cc.KIT.read_text(encoding="utf-8")


def test_the_committed_list_and_page_are_right():
    rows = cc.read()
    assert cc.problems(rows, KIT) == []
    assert cc.PAGE.read_text(encoding="utf-8") == cc.page(rows)


@pytest.mark.parametrize(
    "state, change, said",
    [
        ("yes", {"where": "no/such_file.py"}, "does not exist"),
        ("yes", {"where": ""}, "does not exist"),
        ("no", {"where": "later"}, "neither an issue nor"),
        ("na", {"note": ""}, "has a note"),
        ("yes", {"state": "maybe"}, "is not one of"),
        ("yes", {"models": ["vector", "vector"]}, "said twice"),
        ("yes", {"models": ["sparse"]}, "no part is named"),
    ],
)
def test_a_mistake_is_found(state, change, said):
    rows = copy.deepcopy(cc.read())
    next(r for r in rows if r["state"] == state).update(change)
    assert any(said in p for p in cc.problems(rows, KIT))


def test_a_missing_part_a_closed_issue_and_a_lane_left_out_are_found():
    rows = cc.read()
    assert cc.problems([], KIT) == ["the list has no rows"]
    assert any("nothing is said about" in p for p in cc.problems(rows[1:], KIT))
    assert any("is closed" in p for p in cc.problems(rows, KIT, lambda n: False))
    assert any("differ: vector" in p for p in cc.problems(rows, KIT.replace("cross_model vector", "cross_model")))


def test_a_text_type_that_the_kit_does_not_schedule_is_found():
    """humemai/mmdbbench#916: NQ had no phrase, filter, or prefix cell while the list named them."""
    rows = cc.read()
    assert cc.unscheduled(rows, KIT) == []
    bad = cc.unscheduled(rows, KIT.replace("TX_CONFIGS=aligned,vendor", "TX_CONFIGS=vendor"))
    assert any("T01" in p and "T07" in p for p in bad) and any("T06" in p for p in bad)
