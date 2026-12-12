"""The first-repetition ratio (#273): repetition 1 over the median of repetitions 2 and 3, per cell and metric.

Run with `python -m pytest test_first_rep_check.py -q` from this directory.
"""

import pandas as pd

import first_rep_check as F


def _rows(backend, p50s, rc=0):
    return [
        {
            "lane": "l1tpc",
            "backend": backend,
            "workload": "olap",
            "scale": "tpch1",
            "durability_class": "relaxed",
            "engine_version": "1",
            "instrument": "x",
            "rep": i + 1,
            "rc": rc,
            "q1_p50_ms": v,
        }
        for i, v in enumerate(p50s)
    ]


def test_ratio_is_repetition_1_over_the_median_of_the_others_and_the_threshold_marks_it():
    df = pd.DataFrame(_rows("slow_first", [30.0, 10.0, 11.0]) + _rows("steady", [10.0, 10.0, 10.0]))
    r = F.first_rep_ratios(df).set_index("backend")["ratio"]
    assert r["slow_first"] == 30.0 / 10.5 and r["steady"] == 1.0
    total, per_backend = F.summary(F.first_rep_ratios(df), 2.0)
    assert total == {"cell_metrics": 2, "marked": 1, "share": 0.5, "backends_with_a_mark": 1, "backends": 2}
    assert list(per_backend.index) == ["slow_first", "steady"]


def test_a_cell_without_three_clean_repetitions_is_skipped():
    df = pd.DataFrame(_rows("a", [30.0, 10.0, 10.0], rc=1) + _rows("b", [30.0, 10.0]))
    assert F.first_rep_ratios(df).empty
