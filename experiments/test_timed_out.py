"""A query the server killed at its budget is a timeout, not a latency (humemai/humem.ai#232)."""

import timed_out as T

KILLED = "killed by the server in the cold pass at its 300 s budget (maxTimeMS)"


def _row(p50, killed=True):
    return {
        "q_p50_ms": str(p50),
        "q_server_limit_s": "300.0",
        "q_budget_s": "300.0",
        "q_server_killed": KILLED if killed else "",
    }


def test_all_killed_is_a_timeout_without_a_number():
    got = T.timed_out_cell([_row(300000.7), _row(299999.8), _row(300010.3)], "q_p50_ms")
    assert got == {"timed_out": True, "budget_s": 300.0, "n": 3}
    assert "median" not in got


def test_one_killed_of_three_keeps_the_completed_median():
    assert T.timed_out_cell([_row(300000.2), _row(41000, False), _row(42000, False)], "q_p50_ms") is None


def test_abandoned_after_a_completed_cold_pass_is_a_latency():
    rows = [dict(_row(94451.29, False), q_abandoned="abandoned after the cold pass")] * 3
    assert T.timed_out_cell(rows, "q_p50_ms") is None


def test_cold_first_query_follows_the_query_it_names():
    row = {
        "cold_first_query_ms": "60001.38",
        "cold_first_query_censored": "True",
        "cold_first_query_name": "top_degree",
        "top_degree_budget_s": "60.0",
    }
    assert T.timed_out_cell([row] * 3, "cold_first_query_ms") == {"timed_out": True, "budget_s": 60.0, "n": 3}


def test_fields_without_a_budget_are_untouched():
    assert T.timed_out_cell([_row(5)], "ingest_s") is None
