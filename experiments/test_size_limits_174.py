"""The limits of the large size (#174): the small figures times 10, one round factor for every lane and engine, set before any large row exists."""

from table_lanes import table_core as core


def test_large_limits_are_the_small_ones_times_ten_and_a_query_keeps_its_cap(monkeypatch):
    monkeypatch.delenv(
        core.CELL_LIMIT_ENV, raising=False
    )  # an override (e.g. a test run at 2 s) would replace the default
    assert core.LOAD_CAP_S_BY_SIZE == {"small": 3600, "large": 36000}
    assert core.CELL_LIMIT_S_BY_SIZE == {"small": 3600, "large": 36000}
    assert core.load_cap_s("tpch_large") == 36000 and core.cell_limit_s("beir_hotpotqa_large") == 36000
    assert core.load_cap_s("tpch_small") == 3600 and core.CAP_S == 300
