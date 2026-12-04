"""vector_lane: the verdict of PREREG section 6 (humemai/mmdbbench#265, #195)."""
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


def test_no_shift_with_a_quiet_solo_passes():
    solo, par = noisy(3, 1.0, 0.003, 1), noisy(5, 1.0, 0.003, 2)
    v = verdict.cell_verdict(solo, par)
    assert v["verdict"] == "PASS" and v["ratio"] == pytest.approx(1.0, abs=0.02)


def test_a_twenty_percent_slowdown_fails():
    v = verdict.cell_verdict(noisy(3, 1.0, 0.005, 1), noisy(5, 1.2, 0.005, 2))
    assert v["verdict"] == "FAIL" and v["ratio"] == pytest.approx(1.2, abs=0.03)


def test_a_cell_with_a_noisy_solo_is_not_decidable():
    v = verdict.cell_verdict(noisy(3, 1.0, 0.1, 5), noisy(5, 1.0, 0.1, 6))
    assert v["verdict"] == "NOT-DECIDABLE" and v["bound"] > 0.10


def test_too_few_runs_is_undecided_and_a_missed_target_is_not_timed():
    assert verdict.cell_verdict(noisy(3, 1.0, 0.003, 1), noisy(3, 1.0, 0.003, 2))["verdict"] == "UNDECIDED"
    assert verdict.cell_verdict(noisy(2, 1.0, 0.003, 1), noisy(5, 1.0, 0.003, 2))["verdict"] == "UNDECIDED"
    nr = [row(outcome="not reached") for _ in range(3)]
    assert verdict.cell_verdict(nr, nr)["verdict"] == "NOT-TIMED"


def test_one_metric_wholly_outside_its_bound_fails_the_cell():
    solo = [row(p50=2.0 * f, qps=500.0 / f, ingest=10.0 * f, index=20.0 * f) for f in (0.999, 1.0, 1.001)]
    par = [row(p50=2.0 * 1.3 * f, qps=500.0 / f, ingest=10.0 * f, index=20.0 * f) for f in (0.999, 1.0, 1.001, 1.0005, 0.9995)]
    assert verdict.cell_verdict(solo, par)["verdict"] == "FAIL"


def test_arm_class_rules():
    assert verdict.arm_class(["PASS"] * 4 + ["UNDECIDED"]) == "PASS"
    assert verdict.arm_class(["PASS"] * 3 + ["UNDECIDED"] * 2) == "UNDECIDED"
    assert verdict.arm_class(["PASS"] * 4 + ["FAIL"]) == "FAIL"
    assert verdict.arm_class(["NOT-TIMED", "NOT-DECIDABLE"]) == "UNDECIDED"


def test_neighbour_coverage_and_validity():
    assert verdict.neighbour_coverage((10, 20), [(0, 15), (14, 30)]) == 1.0
    assert verdict.neighbour_coverage((10, 20), [(12, 18)]) == pytest.approx(0.6)
    ok = dict(row(), started_at=10, ended_at=20, cpus_ok=True)
    assert verdict.run_valid(ok, {"start_skew_s": 1.0}, [(0, 30)])[0]
    assert not verdict.run_valid(ok, {"start_skew_s": 6.0}, [(0, 30)])[0]
    assert not verdict.run_valid(ok, {"start_skew_s": 1.0}, [(12, 18)])[0]
    assert not verdict.run_valid(dict(ok, cpus_ok=False), None, None)[0]
    assert not verdict.run_valid(dict(ok, error="boom", outcome="error"), None, None)[0]
    assert not verdict.run_valid(ok, None, None, foreign_busy_cores=1.5)[0]
