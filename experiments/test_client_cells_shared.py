"""What every timed client cell shares (mmdbbench#1065): operations that finish after the window, throughput as the only figure, latency in the payload, and
one memory limit for every client count of a test."""

import os
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import client_runner  # noqa: E402
import run_payload as rp  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
from vector_lane import schedule, verdict  # noqa: E402


class _Slow:
    def op(self, x):
        time.sleep(1.0)
        return x

    def close(self):
        pass


def _slow():
    return _Slow()


def test_a_read_that_starts_inside_the_window_counts_and_is_recorded():
    got = client_runner.run((_slow, {}), [1, 2], [1, 2], "threads", clients=2, run_s=0.5, reads=True)
    assert got["ops"] == 2 and got["ops_after_window"] == 2  # each client: one read, started inside, ended after
    assert got["wall_s"] > 0.5 and abs(got["ops_per_s"] - got["ops"] / got["wall_s"]) < 1e-9
    row = client_runner.row_fields(got, "threads", True, True)
    assert row["ops_after_window"] == 2 and row["median_ms"] > 0
    assert row["metrics"] == {"ops_per_s": got["ops_per_s"]}  # latency is no part of the spread rule or the A/A control


def _row(ms, ops, p99):
    return {
        "mode": "parallel",
        "role": "data",
        "valid": True,
        "outcome": "answered",
        "backend": "sqlite",
        "lane": "cross_model",
        "scale": "s",
        "workload": "CM01.2clients",
        "durability_class": "-",
        "clients": 2,
        "ops": ops,
        "median_ms": ms,
        "p95_ms": 2 * ms,
        "p99_ms": p99,
        "metrics": {"ops_per_s": 100.0},
    }


def _payload(rows):
    (cell,) = analyze.verdicts(rows, None, None)["cells"].values()
    return cell, rp.figure_stats("cross_model", "c", cell)


def test_latency_is_published_and_does_not_move_the_run_index():
    rows = [_row(ms, 5000, 3 * ms) for ms in (1.0, 2.0, 4.0, 8.0, 16.0)]
    assert len({core.run_figure(r) for r in rows}) == 1
    cell, stats = _payload(rows)
    assert cell["index_sd"] == 0 and "median_ms" not in cell
    assert stats["median ms"]["median"] == 4.0 and stats[rp.P95_COLUMN]["median"] == 8.0
    assert stats[rp.P99_COLUMN]["median"] == 12.0 and stats[rp.OPS_COLUMN]["median"] == 5000


def test_a_p99_of_too_few_operations_says_so():
    cell, stats = _payload([_row(1.0, 500, None) for _ in range(5)])
    assert "p99_ms" not in cell["tail"]
    assert stats[rp.P99_COLUMN] == {"text": "under 1,000 operations"}


def test_every_client_count_of_a_test_is_booked_with_the_largest_peak():
    ids = [f"sqlite/table/s/q.{n}clients@-" for n in (1, 2, 4)]
    other = "sqlite/table/s/r.1clients@-"
    cells = [*ids, ids[0] + core.AA_SUFFIX, other, "sqlite/table/s/q@-"]
    schedule = {"peaks_mb": dict.fromkeys(cells, 8000), "peak_source": dict.fromkeys(cells, "cap")}
    peaks = {ids[0]: 1000, ids[1]: 2000, ids[2]: 3000, other: 100, "sqlite/table/s/q@-": 5000}
    needs = driver.timed_needs(schedule, peaks)
    assert [needs[c] for c in cells] == [3600, 3600, 3600, 3600, 120, 6000]
    # a count left out of the pass lends the others nothing
    without = driver.timed_needs(schedule, {ids[0]: 1000, ids[1]: 2000, other: 100}, exclude=[ids[2]])
    assert [without[c] for c in ids[:2]] == [2400, 2400]
    # the limit a run is launched with is the group's, whatever each count's own solo peak was
    solo = {"peaks_mb": {ids[0]: 1000, ids[1]: 2000}, "peak_source": dict.fromkeys(ids[:2], "solo")}
    cfg = types.SimpleNamespace(margin_mb=256)
    assert {driver.full_limit_mb({"mem_gb": 24, "backends": {}}, cfg, solo, c) for c in ids[:2]} == {2256}
    # a count left out takes its A/A copy with it
    copy = ids[2] + core.AA_SUFFIX
    assert sq.share_max({ids[0]: 10, ids[2]: 90, copy: 90}, exclude=[ids[2]])[ids[0]] == 10
    assert sq.client_group("sqlite/table/s/q@-", cells) == []
    assert sq.client_group(f"table|{ids[1]}", [f"table|{c}" for c in cells]) == [f"table|{c}" for c in cells[:4]]


def test_the_vector_client_cells_follow_the_same_rules():
    def row(ms):
        return {
            "clients": 2,
            "p50_ms": ms,
            "p95_ms": 2 * ms,
            "p99_ms": None,
            "ops": 500,
            "qps": 100.0,
            "recall10": 0.99,
            "outcome": "reached",
        }

    rows = [row(ms) for ms in (1.0, 2.0, 4.0)]
    assert len({verdict.run_figure(r) for r in rows}) == 1
    cell = verdict.cell_figure(rows)
    assert "p50_ms" not in cell and cell["index_sd"] == 0
    stats = rp.figure_stats("vector", "c", cell)
    assert stats[rp.column_names("p50_ms")[0]]["median"] == 2.0 and stats[rp.P95_COLUMN]["median"] == 4.0
    assert stats[rp.P99_COLUMN] == {"text": "under 1,000 operations"} and stats[rp.OPS_COLUMN]["median"] == 500
    cells = [schedule.cell_id("sqlite", client_runner.with_clients("sift", n)) for n in (1, 2)]
    copy = cells[0] + schedule.CONTROL_SUFFIX
    assert sq.share_max({cells[0]: 1, cells[1]: 3, copy: 1}) == dict.fromkeys([*cells, copy], 3)
