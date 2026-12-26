"""p95 and p99 of a cell's timed operations: every lane that times single operations records both."""

import os

import pytest

import client_runner

HERE = os.path.dirname(os.path.abspath(__file__))


def test_the_tail_is_read_from_the_sorted_times_and_has_no_p99_of_few():
    assert client_runner.tail_fields([]) == {"p95_ms": None, "p99_ms": None}
    assert client_runner.tail_fields([3.0, 1.0, 2.0]) == {"p95_ms": 3.0, "p99_ms": None}
    times = [float(i) for i in range(999, -1, -1)]
    assert client_runner.tail_fields(times) == {"p95_ms": 950.0, "p99_ms": 990.0}
    assert client_runner.tail_fields(times[1:])["p99_ms"] is None  # 999 operations


@pytest.mark.parametrize(
    "lane, places",
    [
        ("table_lanes/table_cells.py", 2),
        ("table_lanes/table_tpcc.py", 2),
        ("document_lanes/document_cells.py", 2),
        ("graph_lanes/graph_cells.py", 2),
        ("graph_lanes/graph_snb.py", 1),
        ("graph_lanes/graph_writes.py", 1),
        ("time_series_lane/time_series_cells.py", 2),
        ("cross_model_lane/cross_model_cells.py", 2),
    ],
)
def test_the_lanes_record_the_tail(lane, places):
    with open(os.path.join(HERE, lane), encoding="utf-8") as fh:
        assert fh.read().count("**client_runner.tail_fields(") == places
