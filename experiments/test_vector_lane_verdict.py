"""vector_lane: the figure and the A/A control of PREREG sections 6 and 12 (humemai/mmdbbench#265, #195, #331)."""

import math
import random

import pytest

from vector_lane import verdict


def row(p50=2.0, qps=500.0, ingest=10.0, index=20.0, outcome="reached", **kw):
    return {"p50_ms": p50, "qps": qps, "ingest_s": ingest, "index_s": index, "outcome": outcome, **kw}


def noisy(n, scale, sigma, seed):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        f = scale * math.exp(rng.gauss(0, sigma))
        out.append(row(p50=2.0 * f, qps=500.0 / f, ingest=10.0 * f, index=20.0 * f))
    return out


def test_t_quantiles_match_the_tables():
    assert verdict.t_ppf(0.975, 10) == pytest.approx(2.2281, abs=1e-3)
    assert verdict.t_ppf(0.95, 4) == pytest.approx(2.1318, abs=1e-3)
    assert verdict.t_ppf(0.975, 1000) == pytest.approx(1.9623, abs=1e-3)


def test_welch_interval_contains_the_difference_and_collapses_when_equal():
    d, lo, hi = verdict.welch_ci([1.0, 1.1, 0.9, 1.0, 1.05], [0.9, 1.0, 0.95], 0.95)
    assert lo < d < hi
    assert verdict.welch_ci([1.0, 1.0], [1.0, 1.0, 1.0], 0.95) == (0.0, 0.0, 0.0)


def test_index_turns_the_sign_of_the_throughput_and_sums_the_load():
    r = row()
    want = (math.log(2.0) - math.log(500.0) + math.log(30.0)) / 3
    assert verdict.run_index(r) == pytest.approx(want)
    assert verdict.run_index(row(qps=None)) is None


def test_bound_is_three_percent_floor_or_the_step_from_the_deviation():
    assert verdict.bound(0.0, 0.0) == 0.03
    assert verdict.bound(0.02, 0.0) == pytest.approx(math.exp(3.2 * 0.02) - 1)
    assert verdict.bound(0.01, 0.03) == pytest.approx(math.exp(3.2 * 0.03) - 1)


def test_aa_of_two_identical_copies_passes():
    v = verdict.aa_control(noisy(5, 1.0, 0.003, 1), noisy(5, 1.0, 0.003, 2))
    assert v["verdict"] == "PASS" and v["ratio"] == pytest.approx(1.0, abs=0.02) and v["n_a"] == v["n_b"] == 5


def test_aa_with_a_twenty_percent_gap_fails():
    v = verdict.aa_control(noisy(5, 1.2, 0.005, 1), noisy(5, 1.0, 0.005, 2))
    assert v["verdict"] == "FAIL" and v["ratio"] == pytest.approx(1.2, abs=0.03)


def test_aa_with_noisy_copies_is_not_decidable_and_with_few_runs_undecided():
    assert verdict.aa_control(noisy(5, 1.0, 0.1, 5), noisy(5, 1.0, 0.1, 6))["verdict"] == "NOT-DECIDABLE"
    assert verdict.aa_control(noisy(3, 1.0, 0.003, 1), noisy(5, 1.0, 0.003, 2))["verdict"] == "UNDECIDED"


def test_cell_figure_is_the_mixed_load_figure_without_a_reference():
    f = verdict.cell_figure([row(p50=2.0), row(p50=2.0), row(p50=8.0)])
    assert (
        f["n"] == 3
        and f["p50_ms"]["geomean"] == pytest.approx(32 ** (1 / 3))
        and f["qps"]["geomean"] == pytest.approx(500.0)
    )
    assert verdict.cell_figure([]) == {"n": 0, "index_mean": None, "index_sd": None}


def test_a_run_that_did_not_finish_is_a_finished_run_with_no_figure():
    """#878: the run cap is a limit like the others: the run counts, the cell shows `did not finish`."""
    ok = dict(row(), cpus_ok=True)
    assert verdict.run_valid(ok, {"busy_fraction": 1.0, "timeout": True})[0]


def test_busy_share_is_recorded_and_never_a_validity_rule():
    ok = dict(row(), started_at=10, ended_at=20, cpus_ok=True)
    assert verdict.run_valid(ok, {"busy_fraction": 1.0})[0]
    assert verdict.run_valid(ok, {"busy_fraction": 0.1})[0]
    assert verdict.run_valid(ok, None)[0]
    assert not verdict.run_valid(dict(ok, cpus_ok=False), None)[0]
    assert not verdict.run_valid(dict(ok, error="boom", outcome="error"), None)[0]
    assert not verdict.run_valid(ok, None, foreign_busy_cores=1.5)[0]
    assert not verdict.run_valid(ok, {"start": 0.0, "end": 100.0, "throttle_ms": 3001})[
        0
    ]  # #596: over 3 percent of the run
    assert verdict.run_valid(ok, {"start": 0.0, "end": 100.0, "throttle_ms": 3000})[0]


def test_aa_min_runs_is_3_under_the_spread_rule_and_4_without_it():
    import shared_queue as sq

    assert sq.aa_min_runs({"needed_spread": 5}) == 3 and sq.aa_min_runs({"needed": 5}) == 4
    a, b = noisy(3, 1.0, 0.003, 1), noisy(3, 1.0, 0.003, 2)
    assert "ratio" in verdict.aa_control(a, b, min_runs=3)
    assert verdict.aa_control(a, b)["verdict"] == "UNDECIDED"


def test_needed_1_or_2_never_gives_an_aa_pass_on_one_identical_run():
    import shared_queue as sq

    for n in (1, 2):
        assert sq.aa_min_runs({"needed": {"c": n}, "needed_spread": n}) == 3  # never below 3
    one = verdict.aa_control(
        noisy(1, 1.0, 0.0, 1), noisy(1, 1.0, 0.0, 2), min_runs=sq.aa_min_runs({"needed": {"c": 1}})
    )
    assert one["verdict"] == "UNDECIDED" and "ratio" not in one
