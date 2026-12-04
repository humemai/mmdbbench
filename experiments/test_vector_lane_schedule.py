"""vector_lane: the permuted two-slot schedule of PREREG section 5 (humemai/mmdbbench#265, #195)."""
import pytest

from vector_lane import engines, schedule


def cells(n):
    return [f"a{i // 4}/d{i % 4}" for i in range(n)]


@pytest.mark.parametrize("n", [6, 7, 18, 19, 20])
def test_schedule_properties_hold(n):
    s = schedule.build_schedule(cells(n))
    assert schedule.check_schedule(s)
    assert len(s["solo"]) == 3 * n and len(s["anchors"]) == n
    assert sum(p["standin"] for p in s["pairs"]) == (5 if n % 2 else 0)


def test_schedule_is_deterministic_and_seeded():
    a = schedule.build_schedule(cells(19))
    assert a == schedule.build_schedule(cells(19))
    assert a != schedule.build_schedule(cells(19), seed=1)
    assert a["seed"] == 20261203


def test_too_few_cells_cannot_give_five_distinct_neighbours():
    with pytest.raises(ValueError):
        schedule.build_schedule(cells(5))


def test_anchors_split_the_slots_evenly():
    s = schedule.build_schedule(cells(20))
    assert sorted(a["slot"] for a in s["anchors"]).count("A") == 10


def _row(cell, rep, ok):
    arm, ds = schedule.split_cell(cell)
    return {"backend": arm, "dataset": ds, "rep": rep, "mode": "solo", "outcome": "reached" if ok else "error"}


def test_solo_topups_repeat_an_invalid_run_at_most_twice_in_schedule_order():
    solo = [{"cell": c, "rep": r} for r in (1, 2, 3) for c in ("a/x", "b/x")]
    valid = lambda r: r["outcome"] == "reached"
    assert schedule.solo_topups(solo, [], valid) == solo
    rows = [_row("a/x", 1, True), _row("b/x", 1, False), _row("a/x", 2, True), _row("b/x", 2, False), _row("a/x", 3, True)]
    assert schedule.solo_topups(solo, rows, valid) == [{"cell": "b/x", "rep": 1}, {"cell": "b/x", "rep": 2}, {"cell": "b/x", "rep": 3}]
    rows += [_row("b/x", 1, False), _row("b/x", 1, False)]          # three invalid rows of b/x rep 1: no third repeat
    assert {"cell": "b/x", "rep": 1} not in schedule.solo_topups(solo, rows, valid)
    rows += [_row("b/x", 2, True)]                                   # a valid row ends the repeats
    assert {"cell": "b/x", "rep": 2} not in schedule.solo_topups(solo, rows, valid)
    assert schedule.solo_topups(solo, [dict(r, mode="parallel") for r in rows], valid) == solo   # only solo rows count


def test_circle_method_is_a_round_robin():
    rounds = schedule.circle_rounds(list("abcdef"))
    pairs = [frozenset(p) for r in rounds for p in r]
    assert len(pairs) == len(set(pairs)) == 15 and all(len(r) == 3 for r in rounds)


def test_first_calibration_rep_is_rep_one_and_solo_runs_three_reps():
    s = schedule.build_schedule(cells(8))
    assert sorted({r["rep"] for r in s["solo"]}) == [1, 2, 3]


def test_the_small_size_cells_leave_out_what_the_engine_cannot_express_and_the_large_comparison():
    c = schedule.small_cells(engines.support_table())
    assert "sqlite_vec/wiki768" not in c and "sqlite_vec/caselaw1536" in c
    assert not any(x.endswith("/deep96") for x in c) and not any(x.startswith("tiervec") for x in c)
    assert "pgvector/sift1m" in c and "arcadedb_native/wiki768" in c and "arcadedb_jvm/wiki768" in c
    assert len(c) == 5 * 3 - 1
    schedule.check_schedule(schedule.build_schedule(c))
