"""vector_lane: the schedule of the parallel whole-host study (PREREG section 12; humemai/mmdbbench#265, #195, #378, #331)."""

import pytest

from vector_lane import engines, schedule


def cells(n):
    return [f"a{i // 4}/d{i % 4}" for i in range(n)] + [schedule.CONTROL_CELL]


@pytest.mark.parametrize("n", [6, 18, 27])
def test_schedule_has_the_control_and_the_registered_counts(n):
    s = schedule.build_schedule(cells(n))
    assert schedule.check_schedule(s)
    assert (
        s["needed"] == 3
        and s["needed_spread"] == 5
        and s["spread_limit"] == 0.05
        and s["run_cap_s"] == 3730
        and "solo" not in s
        and "anchors" not in s
        and "pairs" not in s
    )
    assert schedule.queue_cells(s) == sorted(s["cells"] + [schedule.CONTROL_CELL + "@aa"])


def test_schedule_is_deterministic_and_seeded():
    a = schedule.build_schedule(cells(19))
    assert a == schedule.build_schedule(cells(19))
    assert schedule.build_schedule(cells(19), seed=1)["seed"] == 1 and a["seed"] == 20261203


def test_the_control_copy_runs_the_same_arm_and_dataset():
    assert (
        schedule.split_cell("sqlite_vec1/sift1m@aa")
        == ("sqlite_vec1", "sift1m")
        == schedule.split_cell("sqlite_vec1/sift1m")
    )
    assert schedule.real_cell("pgvector/wiki768") == "pgvector/wiki768"


def test_a_schedule_without_the_control_cell_is_refused():
    with pytest.raises(AssertionError):
        schedule.build_schedule(["a/x", "b/y"])


def test_the_small_size_cells_leave_out_what_the_engine_cannot_express_and_the_large_comparison():
    c = schedule.small_cells(engines.support_table())
    assert not any(
        x.endswith("/wiki768") for x in c
    )  # retired from the timed design (#800): inner product is not offered by every database
    assert "sqlite_vec1/caselaw1536" in c and "sqlite_vec1/sift1m" in c
    assert not any(x.endswith("/deep96") for x in c) and not any(x.startswith("tiervec") for x in c)
    assert "pgvector/sift1m" in c and "arcadedb_native/caselaw1536" in c and "arcadedb_jvm/caselaw1536" in c
    assert (
        len(c) == 11 * 4
    )  # eleven arms by two datasets and the two searches within a scope of #899 (sqlite_vec, duckdb_vss, redis, mongodb and ladybugdb left the next pass, #803; the five arms of #788 joined); every arm offers L2 and cosine
    assert not any(x.split("/")[0] in {"sqlite_vec", "duckdb_vss", "redis", "mongodb", "ladybugdb"} for x in c)
    s = schedule.build_schedule(c)
    assert schedule.check_schedule(s) and len(schedule.queue_cells(s)) == 45


def test_the_schedule_carries_the_run_rule_and_needed_5_has_none():
    s = schedule.build_schedule(cells(6))
    assert (s["needed"], s["needed_spread"], s["spread_limit"]) == (3, 5, 0.05)
    old = schedule.build_schedule(cells(6), needed=5)  # a kit that keeps 5 runs
    assert old["needed"] == 5 and "needed_spread" not in old and schedule.check_schedule(old)


def test_the_vector_lane_queue_honours_the_rule():
    import shared_queue as sq
    from test_shared_queue import Clock, FakeProc, cfg

    s = schedule.build_schedule(cells(6))
    q = sq.build_queue(
        schedule.queue_cells(s),
        3,
        needed=s["needed"],
        needed_spread=s["needed_spread"],
        spread_limit=s["spread_limit"],
        seed=1,
        tries=5,
    )
    spread_cell = schedule.CONTROL_CELL + "@aa"
    clk = Clock()

    def finish(job, proc, rec):
        rec["figure"] = 1.2 if (job["cell"], job["rep"]) == (spread_cell, 1) else 1.0
        return None

    out = sq.run_queue(
        cfg(3),
        q,
        {c: 100 for c in q["needed"]},
        lambda job, cpus, need: FakeProc(clk, 1.0),
        finish,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
    )
    assert out["needed"][spread_cell] == 5 and sum(1 for n in out["needed"].values() if n == 5) == 1
    assert out["short"] == {}
