"""A smoke that has a missing row or an infrastructure failure must fail; the drop helper image is checked up front; an engine a lane runs has a design row.

Faults of 2026-12-19 (a benchmark host): five served engines ended `cache drop failed` in every cell because the helper image was absent, humemdb had no
CM06 `strict` row because it had no `ENGINE_DESIGN_ROW` entry, and the smoke returned 0 anyway.
"""

import inspect
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for d in (
    "cross_model_lane",
    "text_search_lane",
    "time_series_lane",
    "graph_lanes",
    "document_lanes",
    "key_value_lane",
    "lifecycle_lane",
    "table_lanes",
):
    if os.path.join(HERE, d) not in sys.path:
        sys.path.insert(0, os.path.join(HERE, d))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cross_model_cells as cc  # noqa: E402
import cross_model_cli  # noqa: E402
import cross_model_engines as ce  # noqa: E402
import document_cli  # noqa: E402
import graph_cli  # noqa: E402
import graph_engines as ge  # noqa: E402
import key_value_cli  # noqa: E402
import lifecycle_cli  # noqa: E402
import pagecache  # noqa: E402
import smoke_check  # noqa: E402
import table_core as core  # noqa: E402
import text_search_cli  # noqa: E402
import text_search_data  # noqa: E402
import text_search_engines as tse  # noqa: E402
import time_series_cli  # noqa: E402
import time_series_data  # noqa: E402
import time_series_engines as tte  # noqa: E402


def _cell(b, w="CM01", cls="-", lane="cm_read"):
    return {"backend": b, "lane": lane, "scale": "caselaw_smoke", "workload": w, "durability_class": cls}


def _row(c, outcome="answered", **kw):
    return dict(c, outcome=outcome, mode="solo", role="data", **kw)


def _problems(rows, cells, **kw):
    return smoke_check.problems(rows, cells, core.cell_id, **kw)


# ---- fault 1: the smoke returns 0 whatever the rows say


def test_good_rows_and_declared_gaps_are_no_problem():
    cells = [_cell("a"), _cell("b"), _cell("c")]
    rows = [
        _row(cells[0]),
        _row(cells[1], "cannot express", error="no such step"),
        _row(cells[2], "not run", error="stub"),
    ]
    assert _problems(rows, cells, stubs={"c"}) == []
    assert smoke_check.finish([]) == 0


def test_a_cache_drop_failure_is_a_problem():
    c = _cell("postgresql")
    got = _problems(
        [
            _row(
                c, "cache drop failed", error="the drop helper failed (exit 125): Unable to find image 'dbbench:client'"
            )
        ],
        [c],
    )
    assert len(got) == 1 and "cache drop failed" in got[0] and "dbbench:client" in got[0]


@pytest.mark.parametrize(
    "outcome", ["error", "crashed", "did not start", "did not finish", "not finished", "not run", "?"]
)
def test_infrastructure_outcomes_are_problems(outcome):
    c = _cell("x")
    assert len(_problems([_row(c, outcome)], [c])) == 1  # `not run` on a backend that is not a declared stub too


def test_an_expected_cell_without_a_row_is_a_problem():
    cells = [_cell("sqlite", "CM06", "strict"), _cell("humemdb", "CM06", "strict")]
    got = _problems([_row(cells[0])], cells)
    assert got == ["humemdb/cm_read/caselaw_smoke/CM06@strict: no row"]


def test_exceptions_of_load_or_qualify_are_problems_and_finish_returns_one(capsys):
    errors = []
    smoke_check.note(errors, "arangodb: RuntimeError: boom")
    out = _problems([], [], errors=errors)
    assert out == ["arangodb: RuntimeError: boom"]
    assert smoke_check.finish(out) == 1 and "SMOKE FAILED" in capsys.readouterr().out


def test_every_lane_smoke_ends_in_the_shared_check():
    for fn in (
        cross_model_cli.cmd_smoke,
        document_cli.cmd_smoke,
        graph_cli._smoke,
        key_value_cli.cmd_smoke,
        lifecycle_cli.cmd_smoke,
        text_search_cli.cmd_smoke,
        time_series_cli.cmd_smoke,
    ):
        src = inspect.getsource(fn)
        assert "smoke_check.finish(" in src and "smoke_check.problems(" in src, fn.__qualname__
        assert not src.rstrip().endswith("return 0"), fn.__qualname__


# ---- fault 2: the helper image is checked before the run


class _Run:
    def __init__(self, rc):
        self.rc, self.calls = rc, []

    def __call__(self, args, **kw):
        self.calls.append(args)
        return type("R", (), {"returncode": self.rc, "stdout": "", "stderr": ""})()


REG = {
    "sqlite": type("E", (), {"klass": "in-process"}),
    "postgresql": type("E", (), {"klass": "served"}),
    "mongodb": type("S", (), {"klass": "served", "STUB": True}),
}


def test_a_missing_helper_image_stops_the_run_and_names_image_and_variable():
    run = _Run(1)
    msg = pagecache.helper_problem(REG, ["sqlite", "postgresql"], image="dbbench:client", run=run)
    assert "dbbench:client" in msg and "MMDB_DROP_HELPER_IMAGE" in msg and "postgresql" in msg
    assert run.calls == [["docker", "image", "inspect", "dbbench:client"]]  # inspect, never a pull or a run


def test_a_present_image_is_no_problem_and_embedded_only_needs_no_docker():
    assert pagecache.helper_problem(REG, ["postgresql"], image="x", run=_Run(0)) is None
    run = _Run(1)
    assert (
        pagecache.helper_problem(REG, ["sqlite", "mongodb"], image="x", run=run) is None and run.calls == []
    )  # embedded and a stub: docker never called


def test_docker_not_installed_is_reported_not_raised():
    def run(*a, **k):
        raise FileNotFoundError("docker")

    assert "docker is not usable" in pagecache.helper_problem(REG, ["postgresql"], run=run)


def test_every_lane_checks_the_image_in_smoke_and_solo():
    for fn in (
        cross_model_cli.cmd_smoke,
        cross_model_cli.cmd_solo,
        graph_cli._smoke,
        graph_cli.cmd_solo,
        text_search_cli.cmd_smoke,
        time_series_cli.cmd_solo,
    ):
        assert "pagecache.helper_problem(" in inspect.getsource(fn), fn.__qualname__


# ---- fault 3: an engine a lane runs has an entry in the lane's ENGINE_DESIGN_ROW


def test_humemdb_gets_the_strict_cm06_check_cell():
    assert cc.check_cell_applies("humemdb", "caselaw_smoke")
    cells = cc.cell_list(["humemdb"], "caselaw_smoke")
    assert [c for c in cells if c["workload"] == "CM06" and c["durability_class"] == "strict"]


@pytest.mark.parametrize(
    "lane, rows, registry",
    [
        ("cross_model", cc.ENGINE_DESIGN_ROW, {**ce.ENGINES, **ce.STUBS}),
        ("text_search", text_search_data.ENGINE_DESIGN_ROW, {**tse.ENGINES, **tse.STUBS}),
        ("time_series", time_series_data.ENGINE_DESIGN_ROW, {**tte.ENGINES, **tte.STUBS}),
        ("graph", ge.ENGINE_DESIGN_ROW, {**ge.ENGINES, **ge.STUBS}),
    ],
)
def test_every_engine_a_lane_runs_is_in_its_design_row_map(lane, rows, registry):
    """An explicit None (as the composed stack has) stays allowed: it says the engine has no row of its own. A missing key is a silent skip of the check cell."""
    assert sorted(set(registry) - set(rows)) == [], f"{lane}: engines with no ENGINE_DESIGN_ROW entry"


def test_an_engine_the_host_cannot_run_does_not_need_the_helper_image():
    reg = {
        "redis": type(
            "E", (), {"klass": "served", "unavailable_reason": staticmethod(lambda: "docker is not available")}
        )
    }
    run = _Run(1)
    assert pagecache.helper_problem(reg, ["redis"], run=run) is None and run.calls == []


def test_a_step_that_returns_non_zero_without_raising_is_a_problem():
    errors = []
    assert smoke_check.step(errors, "sqlite", "load", 0) == 0 and errors == []
    assert smoke_check.step(errors, "sqlite", "load", 1, out=lambda m: None) == 1
    assert _problems([], [], errors=errors) == ["sqlite: load returned 1"]


def test_redis_and_the_lifecycle_lane_need_no_helper_image():
    import key_value_engines as ke

    assert (
        ke.KVRedis.NO_DROP_HELPER is True
        and ke.KVPostgres.klass == "served"
        and not getattr(ke.KVPostgres, "NO_DROP_HELPER", False)
    )
    run = _Run(1)
    assert pagecache.helper_problem({"redis": ke.KVRedis}, ["redis"], run=run) is None and run.calls == []
    assert "pagecache" not in inspect.getsource(lifecycle_cli.cmd_smoke) + inspect.getsource(lifecycle_cli.cmd_solo)
