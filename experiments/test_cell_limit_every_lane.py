"""The limit of a whole cell is the same in every lane and enforced from outside (mmdbbench#866). Offline: no docker, no engine; the stand-in cell sleeps."""

import os
import sys
import textwrap
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for p_ in (os.path.join(HERE, "table_lanes"), HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

LANE_FILES = {
    "table": "table_lanes/table_cells.py",
    "key-value": "key_value_lane/key_value_cells.py",
    "document": "document_lanes/document_cells.py",
    "time series": "time_series_lane/time_series_cells.py",
    "cross-model": "cross_model_lane/cross_model_cells.py",
    "graph": "graph_lanes/graph_cells.py",
    "lifecycle": "lifecycle_lane/lifecycle_cells.py",
}


@pytest.mark.parametrize("lane", sorted(LANE_FILES))
def test_every_lane_runs_its_cell_under_the_whole_cell_limit(lane):
    src = open(os.path.join(HERE, LANE_FILES[lane])).read()
    assert "run_limited(" in src
    assert "tcells.run_envelope(" not in src  # a lane that calls the bare envelope has no limit from outside


def test_the_limit_is_the_same_figure_for_every_lane_scale(monkeypatch):
    monkeypatch.delenv(core.CELL_LIMIT_ENV, raising=False)
    for scale in ("tpch_small", "devops_small", "caselaw_small", "kv_small", "ldbc_small", None):
        assert core.cell_limit_s(scale) == 3600
    assert core.cell_limit_s("tpch_large") == 36000  # the small figure times 10 (#174)


def test_the_lifecycle_budget_inside_ends_before_the_limit_outside(monkeypatch):
    # the budget inside starts after engine open; it must end first so the row keeps the step it reached (#740)
    monkeypatch.delenv("LIFECYCLE_CELL_BUDGET_S", raising=False)
    monkeypatch.delenv(core.CELL_LIMIT_ENV, raising=False)
    sys.path.insert(0, os.path.join(HERE, "lifecycle_lane"))
    import lifecycle_cells as lc

    assert lc.CELL_BUDGET_S == 3300 and lc.CELL_BUDGET_S < core.cell_limit_s("ldbc_small")


CHILD = textwrap.dedent(
    """
    import json, os, sys, time
    sys.path[:0] = [{tl!r}, {here!r}]
    import table_cells as tcells

    class Eng:
        klass = "in-process"
        def open(self, *a):
            import pagecache
            pagecache.DROPS.not_applicable("a toy engine has no files")
            if os.environ["CELLTEST_MODE"] == "hang_open":
                time.sleep(60)  # a hang before any query cap is armed: engine open
        def version(self): return "fake 1"
        def settings(self): return {{}}
        def settings_ok(self): return True, {{}}
        def declares_durability(self): return False
        def run_stats(self): return {{}}
        def close(self): pass
        def is_syntax_error(self, e): return False

    def body(row, on_cap):
        row["exec_t0"] = 1.0
        if os.environ["CELLTEST_MODE"] == "hang":
            time.sleep(60)
        if os.environ["CELLTEST_MODE"] == "hang_step":
            with tcells.Watchdog(50, lambda: None, extra={{"lower_bound_s": 50}}):
                time.sleep(60)  # a step with its own longer cap (an ingest) that the whole-cell limit ends first
        row["outcome"] = "answered"

    def emit(row, hard):
        sys.stdout.write("ROW " + json.dumps(row, default=str) + "\\n")
        sys.stdout.flush()
        if hard:
            os._exit(0)

    cell = {{"backend": "fake", "lane": "l", "scale": {scale!r}, "workload": "w", "durability_class": "-"}}
    tcells.run_limited(cell, Eng(), "store", os.environ["CELLTEST_DIR"], "0", emit, False, body)
    """
)


def run_driver(tmp_path, monkeypatch, mode, scale, wait_s=30):
    script = tmp_path / "child.py"
    script.write_text(CHILD.format(tl=os.path.join(HERE, "table_lanes"), here=HERE, scale=scale))
    monkeypatch.setattr(driver, "CLI", str(script))
    monkeypatch.setattr(driver, "cleanup_run", lambda run_id: None)
    monkeypatch.setattr(core, "CAP_GRACE_S", 1.0)
    monkeypatch.setenv("CELLTEST_DIR", str(tmp_path / "run"))
    monkeypatch.setenv("CELLTEST_MODE", mode)
    ctx = {"work": str(tmp_path), "data_root": str(tmp_path), "mem_gb": 1, "allow_foreign": True, "run_name": "t"}
    cell = {"backend": "fake", "lane": "l", "scale": scale, "workload": "w", "durability_class": "-"}
    t0 = time.time()
    r = driver.Run(cell, "0", "0", ctx, "data", "solo")
    while not r.poll():
        assert time.time() - t0 < wait_s, "the driver did not end a cell that is past its limit"
        time.sleep(0.05)
    return r.finish(ctx), time.time() - t0


@pytest.mark.parametrize("scale", ["tpch_small", "devops_small", "kv_small", "ldbc_small"])
@pytest.mark.parametrize("mode", ["hang", "hang_open"])
def test_a_cell_past_its_limit_ends_recorded_whatever_the_scale_and_even_in_engine_open(
    tmp_path, monkeypatch, scale, mode
):
    monkeypatch.setenv(core.CELL_LIMIT_ENV, "1")
    row, took = run_driver(tmp_path, monkeypatch, mode, scale)
    assert row["outcome"] == "over cap" and row["cap_scope"] == "cell" and row["cap_s"] == 1
    assert row["cap_enforced_by"] == "driver" and row["valid"] is True and row["metrics"] == {}
    assert "the cell passed its limit of 1 s" in row["error"]
    assert took < 15


def test_a_cell_ended_by_its_limit_does_not_carry_the_fields_of_a_step_cap(tmp_path, monkeypatch):
    monkeypatch.setenv(core.CELL_LIMIT_ENV, "1")
    row, _ = run_driver(tmp_path, monkeypatch, "hang_step", "devops_small")
    assert row["outcome"] == "over cap" and row["cap_scope"] == "cell" and row["cap_s"] == 1
    assert "lower_bound_s" not in row


def test_a_cell_inside_its_limit_is_not_touched(tmp_path, monkeypatch):
    monkeypatch.setenv(core.CELL_LIMIT_ENV, "30")
    row, _ = run_driver(tmp_path, monkeypatch, "fast", "tpch_small")
    assert row["outcome"] == "answered" and "cap_scope" not in row
