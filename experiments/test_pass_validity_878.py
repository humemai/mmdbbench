"""humemai/mmdbbench#878, validity: what the pass does with a wrong answer, a run over its limit, a failed cache drop, a check cell, a helper container, foreign
load and a run that ends for memory. Every test here fails on the code before the fix. No engine, no docker, nothing timed."""

import json
import os
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (
    "table_lanes",
    "lifecycle_lane",
    "time_series_lane",
    "graph_lanes",
    "document_lanes",
    "text_search_lane",
    "cross_model_lane",
    "key_value_lane",
):
    if os.path.join(HERE, _d) not in sys.path:
        sys.path.insert(0, os.path.join(HERE, _d))

import memory_peak  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_cells as cells  # noqa: E402
import table_core as core  # noqa: E402
import one_container  # noqa: E402
import table_driver as driver  # noqa: E402
from vector_lane import verdict as vv  # noqa: E402

CELL = "sqlite/table_olap/tpch_small/q01@-"


def prow(cell=CELL, outcome="answered", t=1.0, valid=True, reason=None, metrics=None, **kw):
    """A row of the parallel pass of one run of a table-driver cell."""
    parts = cell.split("/")
    r = {
        "backend": parts[0],
        "lane": parts[1],
        "scale": parts[2],
        "workload": parts[3].split("@")[0],
        "durability_class": "-",
        "mode": "parallel",
        "role": "data",
        "mixed_pass": None,
        "valid": valid,
        "outcome": outcome,
        "metrics": {"median_ms": 10.0 * t}
        if metrics is None and outcome in ("answered", "rewrite")
        else (metrics or {}),
        "t0": t,
        "t1": t + 0.5,
        "run_id": f"r{t}",
    }
    if reason:
        r["invalid_reason"] = reason
    r.update(kw)
    return r


def cid(cell=CELL):
    return core.cell_id(prow(cell))


# ---------------------------------------------------------------- judge: the child's own verdict and a wrong answer


def test_a_run_the_child_called_invalid_keeps_its_own_reason():
    row = {"outcome": "cache drop failed", "valid": False, "invalid_reason": "cache drop failed", "metrics": {}}
    assert driver.judge(row, {}) == "cache drop failed"


def test_record_does_not_turn_a_failed_cache_drop_into_a_valid_run(tmp_path):
    ctx = {"work": str(tmp_path)}
    row = {"outcome": "cache drop failed", "valid": False, "invalid_reason": "cache drop failed", "metrics": {}}
    out = driver.record(ctx, dict(row), driver.judge(row, ctx))
    assert out["valid"] is False and out["invalid_reason"] == "cache drop failed"


def test_a_wrong_answer_is_a_finished_run():
    row = {"outcome": "wrong", "answer_ok": False, "metrics": {"median_ms": 3.0}, "foreign_cores_mean": 9.0}
    assert driver.judge(row, {}) is None  # the database's own fault, never noise: a busy host does not void it
    void = dict(row, valid=False, invalid_reason="cache drop failed")
    assert (
        driver.judge(void, {}) == "cache drop failed"
    )  # a run that is void for an outside cause is repeated as before


@pytest.mark.parametrize("right", [0, 2])
def test_one_wrong_run_ends_the_cell_and_the_verdict_says_how_many_runs_were_right_before_it(right):
    cfg = sq.QueueConfig(1, 2, "0-1", 10_000, 100)
    queue = sq.build_queue(["a", "b"], 1, needed=3)
    rows, started = [], []

    def start(job, cpus, need):
        started.append(job["cell"])
        return SimpleNamespace(poll=lambda: 0, kill=lambda: None)

    def finish(job, proc, rec):
        rec["throttle_reason"] = None
        if job["cell"] == "a":
            outcome = "wrong" if len(rows) == right else "answered"
            rows.append(prow(CELL, outcome, t=len(rows) + 1.0, metrics={"median_ms": 1.0}))
            assert driver.judge(rows[-1], {}) is None
            if outcome in sq.SETTLING_OUTCOMES:
                rec["settled"] = outcome
        return None

    res = sq.run_queue(cfg, queue, {c: 100 for c in "ab"}, start, finish, sleep=lambda s: None, log=lambda *_: None)
    assert started.count("a") == right + 1 and started.count("b") == 3 and not res["short"] and not res["broken"]
    cid = core.cell_id(rows[0])
    c = analyze.verdicts(rows, None, {"needed": {cid: 3}})["cells"][cid]
    assert c["outcome"] == "wrong" and c["index_mean"] is None and c["right_before_wrong"] == right and not c["short"]


def test_a_wrong_filler_ends_the_cell_too():
    rows = [prow(CELL, "answered", t=i + 1.0, metrics={"median_ms": 1.0}) for i in range(3)]
    rows.append(dict(prow(CELL, "wrong", t=4.0, metrics={"median_ms": 1.0}), extra_run=True))
    cid = core.cell_id(rows[0])
    c = analyze.verdicts(rows, None, {"needed": {cid: 3}})["cells"][cid]
    assert c["outcome"] == "wrong" and c["index_mean"] is None and c["right_before_wrong"] == 3


def test_a_wrong_run_beyond_the_runs_the_figure_reads_still_ends_the_cell():
    rows = [prow(CELL, "answered", t=i + 1.0, metrics={"median_ms": 1.0}) for i in range(3)]
    rows.append(prow(CELL, "wrong", t=4.0, metrics={"median_ms": 1.0}))
    cid = core.cell_id(rows[0])
    c = analyze.verdicts(rows, None, {"needed": {cid: 3}})["cells"][cid]
    assert c["outcome"] == "wrong" and c["index_mean"] is None and c["right_before_wrong"] == 3


def test_the_lifecycle_row_with_a_wrong_answer_has_no_timing_figure():
    import lifecycle_cells as lc

    src = open(lc.__file__).read()
    # the growth cell and the kill cell both empty `metrics` when `answer_ok` is false (read from the code that fills the row)
    assert src.count('if row["answer_ok"] else {}') == 1 and 'if rec and row["answer_ok"] else {}' in src


# ---------------------------------------------------------------- answer_ok: the cold answer and every repetition


class OlapEngine:
    """script() answers 'good' except in the call numbers named in `bad`."""

    def __init__(self, bad):
        self.bad, self.n = set(bad), 0

    def script(self, stmts):
        self.n += 1
        return [("x",)] if self.n in self.bad else [("ok",)]


def _olap(bad):
    row = {}
    ref = [["ok"]]
    eng = OlapEngine(bad)
    old_apply = cells.tpch.apply_form
    cells.tpch.apply_form = lambda stmts, form: stmts
    try:
        cells.run_olap(eng, {"workload": "q01"}, "suite", {1: {"stmts": ["select 1"]}}, ref, row)
    finally:
        cells.tpch.apply_form = old_apply
    return row


@pytest.mark.parametrize("bad", [{1}, {2}, {3}, {4}])
def test_table_olap_answer_is_wrong_when_the_cold_run_or_any_repetition_is_wrong(bad):
    assert (
        _olap(bad)["answer_ok"] is False
    )  # call 1 is the cold run, 2 to 4 the timed ones: before, only the last (4) counted


def test_table_olap_answer_is_right_when_every_run_is_right():
    assert _olap(set())["answer_ok"] is True


def _fake_query_engine(bad):
    n = {"i": 0}

    class E:
        def form(self, q, b):
            n["i"] += 1
            return "bad" if n["i"] in bad else "ok"

    return E()


@pytest.mark.parametrize("modname", ["time_series_cells", "graph_cells"])
@pytest.mark.parametrize("bad", [{1}, {2}])
def test_ts_and_graph_answer_covers_cold_and_every_repetition(modname, bad, monkeypatch):
    mod = __import__(modname)
    monkeypatch.setattr(mod.data, "equal", lambda r, e, *a: r == e)
    qname = next(iter(mod.data.QUERIES)) if hasattr(mod.data, "QUERIES") else "q"
    if modname == "graph_cells":
        qname = "G06"  # a whole-graph cell: the cold run and three timed repetitions; the point cells (G01 to G05) have their own run (#883)
    row = {}
    # one binding: call 1 is cold, 2 to 4 the three timed repetitions, so `bad` {2} is the first repetition, not the last
    params, golden = {qname: [0]}, {qname: ["ok"]}
    mod.run_query(_fake_query_engine(bad), {"workload": qname}, "form", params, golden, row, None)
    assert row["answer_ok"] is False


def test_document_answer_covers_cold_and_every_repetition(monkeypatch):
    import document_cells as dc

    monkeypatch.setattr(dc.data, "equal", lambda r, e, *a: r == e)
    monkeypatch.setattr(dc, "invoke", lambda eng, form, a: getattr(eng, form)("D10", a))  # prepared arguments (#886)
    monkeypatch.setattr(dc, "prepared", lambda eng, wl, b: b)
    row = {}
    dc.run_olap(
        _fake_query_engine({2}), {"workload": "D10"}, "form", {"D10": [0], "expected": {"D10": ["ok"]}}, row, None
    )
    assert row["answer_ok"] is False


def test_text_search_checks_every_pass_of_answers():
    import text_search_cells as tsc

    binds = [{"op": "and", "terms": "a b", "k": 10}]
    exp = [{"total": 2, "ids": [1, 2], "sha256": "x"}]
    good = [{"ids": [1, 2], "total": 2}]
    bad = [{"ids": [1, 9], "total": 2}]
    assert tsc.check_results("aligned", binds, good, exp) == []
    assert tsc.check_results("aligned", binds, bad, exp)  # a pass that is wrong is found by itself, with no query made


# ---------------------------------------------------------------- verdicts: every scheduled cell, with its outcome


def sched(*cell_ids, needed=3):
    return {
        "needed": {c: needed for c in cell_ids},
        "cells": {c: {"class": "light", "wall": 1.0} for c in cell_ids},
        "classes": {},
    }


def over(t, outcome="over cap"):
    return prow(CELL, outcome, t=t)


def test_three_runs_over_the_limit_leave_the_cell_in_the_result_with_that_outcome_and_no_figure():
    rows = [over(1.0), over(2.0), over(3.0)]
    v = analyze.verdicts(rows, None, sched(cid()))
    c = v["cells"][cid()]
    assert c["outcome"] == "over cap" and c["censored"] and c["index_mean"] is None and not c["short"]
    assert c["outcomes"] == {"over cap": 3}


def test_one_run_over_the_limit_among_the_runs_used_censors_the_cell_and_no_figure_comes_from_the_fast_runs():
    rows = [prow(t=1.0), prow(t=2.0), over(3.0)]
    c = analyze.verdicts(rows, None, sched(cid()))["cells"][cid()]
    assert c["outcome"] == "over cap" and c["index_mean"] is None and "median_ms" not in c
    assert c["outcomes"] == {"answered": 2, "over cap": 1}


def test_the_spread_rule_does_not_apply_to_a_cell_with_a_run_over_the_limit():
    # the first 3 figures would spread by 100 percent and ask for 5 runs; with a censored run among them the cell needs 3 and is complete
    rows = [prow(t=1.0), prow(t=2.0, metrics={"median_ms": 99.0}), over(3.0)]
    c = analyze.verdicts(rows, None, dict(sched(cid()), needed_spread=5, spread_limit=0.05))["cells"][cid()]
    assert not c["short"] and c["outcome"] == "over cap"


def test_a_cell_that_was_scheduled_and_has_no_row_is_in_the_result_as_not_run():
    other = "duckdb/table_olap/tpch_small/q02@-"
    v = analyze.verdicts([prow(t=1.0), prow(t=2.0), prow(t=3.0)], None, sched(cid(), cid(other)))
    assert v["cells"][cid(other)]["outcome"] == "not run" and v["cells"][cid()]["outcome"] == "answered"


def test_a_cell_out_of_memory_at_the_full_cap_shows_that_outcome_and_no_figure():
    rows = [prow(t=1.0), prow(t=2.0), prow(t=3.0, outcome="out of memory")]
    assert analyze.verdicts(rows, None, sched(cid()))["cells"][cid()]["outcome"] == "out of memory"


def test_the_pass_writes_the_static_row_of_a_cell_it_does_not_run_once_and_the_verdict_shows_it(tmp_path):
    cell = {"backend": "x", "lane": "table_olap", "scale": "tpch_small", "workload": "q09", "durability_class": "-"}
    ctx = {
        "work": str(tmp_path),
        "run_name": "r",
        "static": [(cell, {"outcome": "cannot express", "error": "no such function"})],
    }
    assert driver.write_static_rows(ctx) == 1 and driver.write_static_rows(ctx) == 0  # a restart writes nothing twice
    rows = core.read_rows(str(tmp_path / "rows.jsonl"))
    assert [r["mode"] for r in rows] == ["static"] and rows[0]["outcome"] == "cannot express"
    c = analyze.verdicts(rows, None, sched())["cells"][core.cell_id(cell)]
    assert c["outcome"] == "cannot express" and c["error"] == "no such function" and c["index_mean"] is None


def test_the_lifecycle_finding_is_in_the_result_with_outcome_wrong_and_no_timing():
    rows = [prow(t=i, outcome="wrong", metrics={}) for i in (1.0, 2.0, 3.0)]
    c = analyze.verdicts(rows, None, sched(cid()))["cells"][cid()]
    assert c["outcome"] == "wrong" and c["index_mean"] is None and not c["short"]


# ---------------------------------------------------------------- the vector lane follows the same rule


def vrow(job, outcome="reached", **kw):
    return {
        "job": job,
        "exec_id": job,
        "mode": "parallel",
        "role": "data",
        "mixed_pass": None,
        "outcome": outcome,
        "p50_ms": 2.0,
        "qps": 500.0,
        "ingest_s": 1.0,
        "index_s": 1.0,
        **kw,
    }


def vrec(job, cell, end, **kw):
    return {
        "job": job,
        "exec_id": job,
        "mixed_pass": None,
        "cell": cell,
        "end": end,
        "start": end - 1,
        "foreign_busy_cores": 0.0,
        "extra": False,
        "timeout": False,
        "outcome": None,
        "throttle_ms": None,
        **kw,
    }


def test_vector_over_cap_is_a_finished_run_not_an_invalid_one():
    ok, why = vv.run_valid(vrow("a", "over cap", error="passed the cap"), vrec("a", "c", 5.0), 0.0)
    assert ok and why == ""
    assert vv.run_valid(vrow("a"), vrec("a", "c", 5.0, timeout=True), 0.0)[0]  # the run cap: finished, no figure


def test_vector_verdict_reports_every_cell_with_its_outcome(tmp_path, capsys):
    import vector_lane.__main__ as vm

    out = tmp_path
    recs = [vrec(f"j{i}", "arm/ds", 10.0 + i) for i in range(3)] + [vrec(f"k{i}", "arm/ok", 20.0 + i) for i in range(3)]
    rows = [vrow(f"j{i}", "over cap", error="x") for i in range(3)] + [vrow(f"k{i}") for i in range(3)]
    (out / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (out / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    sch = {
        "seed": 1,
        "cells": ["arm/ds", "arm/ok", "arm/never"],
        "control": {"cell": "arm/ok", "copy": "arm/ok@aa"},
        "needed": 3,
        "run_cap_s": 7200,
    }
    (out / "schedule.json").write_text(json.dumps(sch))
    a = vm.parser().parse_args(["verdict", "--out-dir", str(out), "--schedule", str(out / "schedule.json")])
    assert vm.cmd_verdict(a) == 0
    cells = json.loads(capsys.readouterr().out)["cells"]
    assert cells["arm/ds"]["outcome"] == "over cap" and cells["arm/ds"]["index_mean"] is None
    assert cells["arm/ok"]["outcome"] == "answered" and cells["arm/ok"]["index_mean"] is not None
    assert cells["arm/never"]["outcome"] == "not run"


def test_vector_run_that_hit_the_run_cap_counts_on_a_restart_and_is_not_repeated(tmp_path):
    import vector_lane.__main__ as vm

    log = tmp_path / "queue.jsonl"
    log.write_text(json.dumps(vrec("j1", "arm/ds", 5.0, timeout=True, outcome="did not finish")) + "\n")
    (tmp_path / "rows.jsonl").write_text("")
    assert vm.valid_have(str(tmp_path / "rows.jsonl"), str(log), calibration=False) == {"arm/ds": 1}
    assert vm.valid_figures(str(tmp_path / "rows.jsonl"), str(log)) == {"arm/ds": [None]}


@pytest.mark.parametrize(
    "busy,ms,oom,calibration,expected",
    [
        (50, 30, False, False, "did not finish"),  # both bounds are strict
        (51, 30, False, False, "foreign"),
        (50, 31, False, False, "throttled"),
        (51, 31, False, False, "foreign"),
        (51, 31, True, False, "out of memory"),
        (51, 31, False, False, "wrong"),
        (50, 31, False, True, "did not finish"),
        (51, 31, False, True, "did not finish"),  # a calibration run is never voided for foreign load
    ],
)
def test_watchdog_decision_survives_restart(tmp_path, monkeypatch, capsys, busy, ms, oom, calibration, expected):
    import mixed_pass
    import vector_lane.__main__ as vm

    monkeypatch.setattr(vm.queue_run.containers, "sweep_dead_owners", lambda: None)
    cell = "arm/ds"
    log = tmp_path / ("queue_CALIBRATION.jsonl" if calibration else "queue.jsonl")
    rows = tmp_path / "rows.jsonl"
    rows.write_text(json.dumps(vrow("a", "wrong")) + "\n" if expected == "wrong" else "")
    saved = []
    _, finish = vm.queue_run.queue_hooks(
        sq.QueueConfig(2, 2, "0-3", 10000, 100),
        None,
        lambda: vm.read_rows(rows),
        log,
        gate=lambda: (True, 50),
        temp_now=lambda: 50,
        read_stat=lambda: f"cpu4 {busy} 0 0 {100 - busy}",
        full_mb=500,
        calibration=calibration,
        throttle_voids=not calibration,
        after_run=lambda job, record: saved.append(vm.queue_run.read_log(log)[0]),
    )
    rec = dict(
        worker=0,
        cpus="0-3",
        need_mb=600,
        extra=False,
        t0=0.0,
        t1=1.0,
        overlaps=[],
        busy_fraction=0.0,
        throttle_ms=ms,
        throttle_reason=None if calibration else sq.throttle_reason(ms, 1),
    )
    child = SimpleNamespace(
        exec_id="a",
        stat0={4: (0, 0)},
        timed_out=True,
        server_oom=oom,
        peak_mib=100,
        temp0=50,
        temp_max=50,
        p=SimpleNamespace(returncode=1),
    )
    reason = finish(dict(job="j", cell=cell, rep=1, block=1), child, rec) or rec["throttle_reason"]
    terminal = expected in vv.CENSORED
    assert saved[0].get("invalid_reason") == reason
    assert ("foreign_load" in saved[0]) == (calibration and busy == 51)
    if terminal:
        assert reason is None and rec["settled"] == expected
    else:
        assert reason.startswith(expected) and "settled" not in rec
    if calibration:
        lane = SimpleNamespace(a=SimpleNamespace(out_dir=tmp_path), vm=vm)
        assert (cell in vm.queue_run.learn_peaks(saved, [])) == terminal
        assert (cell in mixed_pass.VectorLane.calibration_walls(lane)) == terminal
        return
    settled = {cell: expected} if terminal else {}
    if expected == "wrong":
        assert rec["twin"] == cell + "@aa"
        settled[rec["twin"]] = expected
    assert vm.valid_settled(rows, log) == settled
    assert vm.valid_have(rows, log, calibration=False) == ({cell: 1} if terminal else {})
    assert vm.valid_figures(rows, log) == ({cell: [None]} if terminal else {})
    schedule = tmp_path / "schedule.json"
    schedule.write_text(
        json.dumps(dict(seed=1, cells=[cell], control=dict(cell=cell, copy=cell + "@aa"), needed=3, run_cap_s=3730))
    )
    args = vm.parser().parse_args(["verdict", "--out-dir", str(tmp_path), "--schedule", str(schedule)])
    assert vm.cmd_verdict(args) == 0
    result = json.loads(capsys.readouterr().out)["cells"][cell]
    assert result["attempts"] == 1 and result["n_valid"] == int(terminal)
    assert result["outcome"] == (expected if terminal else "not run")


# ---------------------------------------------------------------- the check cell is a cell of the pass


@pytest.mark.parametrize(
    "mod,form",
    [
        ("time_series_cli", "form"),
        ("text_search_cli", "form"),
        ("cross_model_cli", "method"),
        ("key_value_cli", "form"),
        ("document_cli", "form"),
        ("graph_cli", "form"),
        ("lifecycle_cli", "form"),
    ],
)
def test_every_lane_puts_its_strict_check_cell_in_the_pass(mod, form, tmp_path, monkeypatch):
    m = __import__(mod)
    strict = {"backend": "e", "lane": "l", "scale": "s", "workload": "w", "durability_class": "strict"}
    bounded = dict(strict, durability_class="bounded")
    nofrm = dict(strict, workload="nf")
    monkeypatch.setattr(
        m,
        "study_cells",
        lambda a: [(bounded, {form: "x"}), (strict, {form: "x"}), (nofrm, {"outcome": "cannot express"})],
    )
    (tmp_path / "schedule.json").write_text("{}")
    a = SimpleNamespace(
        work=str(tmp_path),
        data_root=str(tmp_path),
        mem_gb=2,
        nice=None,
        solo_cpus="0-1",
        budget_gb=1,
        margin_mb=1,
        no_cgroup=True,
        run_name="r",
        allow_foreign=True,
        gate_wait_s=1,
    )
    ctx, _, queued = m.parallel_lane(a)
    ids = [core.cell_id(c) for c in queued]
    assert core.cell_id(strict) in ids and core.cell_id(bounded) in ids and core.cell_id(nofrm) not in ids
    assert [core.cell_id(c) for c, f in ctx["static"]] == [core.cell_id(nofrm)]


# ---------------------------------------------------------------- helper containers on the cell's cpus


_PROBE = """
import json, sys, types
here = sys.argv[1]
sys.path[:0] = [here, here + "/table_lanes"]
import hostjob, table_engines as tl, pagecache
seen = []
tl.subprocess.run = lambda argv, *a, **k: seen.append(list(argv)) or types.SimpleNamespace(returncode=0, stdout="[]", stderr="")
tl.copy_volume("src", "dst", "img:1", 4)
try:
    pagecache.evict_volumes(["v"], image="img", run=tl.subprocess.run)
except Exception:
    pass
print(json.dumps({"pin": list(hostjob.cell_pin()), "runs": seen}))
"""


def _probe(cpus):
    env = {k: v for k, v in os.environ.items() if k not in ("HUMEMOPS_JOB", "MMDB_HELPER_CPUS")}
    if cpus:
        env["MMDB_HELPER_CPUS"] = cpus
    r = subprocess.run([sys.executable, "-c", _PROBE, HERE], env=env, capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_helper_containers_run_on_the_cells_cpus_with_its_quota():
    out = _probe("2-3,8")
    flags = ["--cpuset-cpus", "2-3,8", "--cpu-period", "10000", "--cpu-quota", "30000"]
    assert out["pin"] == flags
    assert len(out["runs"]) == 2  # the volume copy and the page-cache drop
    for argv in out["runs"]:
        at = argv.index("--cpuset-cpus")
        assert argv[at : at + len(flags)] == flags


def test_without_a_pinned_cell_a_helper_container_gets_no_pin():
    assert _probe(None)["pin"] == []


def test_the_driver_gives_its_child_the_cpus_of_the_cell(tmp_path, monkeypatch):
    seen = {}

    class P:
        pid = 1

        def poll(self):
            return 0

    monkeypatch.setattr(driver.subprocess, "Popen", lambda cmd, **k: seen.update(env=k["env"]) or P())
    monkeypatch.setattr(driver, "foreign_containers", lambda: [])
    ctx = {"work": str(tmp_path), "data_root": str(tmp_path), "mem_gb": 1, "allow_foreign": True}
    driver.Run({"backend": "b"}, "4-5", "0-7", ctx, "data", "parallel")
    assert seen["env"]["MMDB_HELPER_CPUS"] == "4-5"


# ---------------------------------------------------------------- foreign load: the timed part, one threshold


def test_foreign_load_is_read_over_the_timed_part_only():
    cov = cells.Cov("0-1")
    cov.th = threading.Thread(target=lambda: None)
    cov.th.start()
    cov.temp0 = cov.thr0 = None
    cov.foreign = [
        (10.0, 3.0),
        (11.0, 3.0),
        (20.0, 0.1),
        (21.0, 0.1),
    ]  # a copy and an open at 3 cores, then the timed part at 0.1
    out = cov.end(timed_from=15.0)
    assert out["foreign_cores_mean"] == pytest.approx(0.1) and out["foreign_window"] == "timed part"
    assert cov.end()["foreign_cores_mean"] == pytest.approx(1.55)  # no timed part: the whole run, as before


def test_one_threshold_of_foreign_load_for_every_lane():
    assert core.FOREIGN_CORES == sq.FOREIGN_MAX_CORES == 0.5
    row = {"outcome": "answered", "metrics": {"median_ms": 1.0}, "foreign_cores_mean": 0.6}
    assert str(driver.judge(row, {})).startswith("foreign")
    assert not vv.run_valid(vrow("a"), vrec("a", "c", 5.0), 0.6)[0]
    assert vv.run_valid(vrow("a"), vrec("a", "c", 5.0), 0.4)[0]


def test_vector_foreign_load_is_read_from_the_start_of_the_timed_part(tmp_path):
    from vector_lane import queue_run

    class Child:
        def __init__(self):
            self.snaps = [(100.0, {0: (0, 100)}), (160.0, {0: (10, 200)})]
            self.stat0 = {0: (0, 0)}

        stat_at = queue_run._Child.stat_at

    c = Child()
    assert c.stat_at(150.0) == {0: (10, 200)} and c.stat_at(999.0) is None


# ---------------------------------------------------------------- a run that ends for memory


def test_a_first_memory_end_puts_the_cell_back_at_its_full_cap_and_is_not_one_of_its_own_invalid_runs():
    cfg = sq.QueueConfig(2, 2, "0-3", 10_000, 100)
    queue = sq.build_queue(["a", "b", "c"], 2, needed=3, spares=1)
    queue["full_mb"] = {"a": 4000, "b": 4000, "c": 4000}
    peaks = {"a": 500, "b": 500, "c": 500}
    needs = []

    def start(job, cpus, need):
        if job["cell"] == "a":
            needs.append(need)
        return SimpleNamespace(poll=lambda: 0, kill=lambda: None)

    def finish(job, proc, rec):
        if job["cell"] == "a" and rec["need_mb"] < 4100:
            return f"{sq.MEMORY_END_PREFIX}: no row"
        return None

    res = sq.run_queue(cfg, queue, peaks, start, finish, sleep=lambda s: None, log=lambda *_: None)
    assert res["broken"] == {} and res["valid"]["a"] == 3 and peaks["a"] == 4000
    assert needs[0] == 600 and set(needs[1:]) == {4100}  # one run at the learned limit, every later run at the cap


def test_memory_ends_are_not_counted_toward_breaking_a_cell_even_after_three():
    cfg = sq.QueueConfig(2, 2, "0-3", 10_000, 100)
    queue = sq.build_queue(["a", "b", "c"], 2, needed=1, spares=0)
    queue["full_mb"] = {"a": 4000, "b": 4000, "c": 4000}
    ends = {"n": 0}

    def finish(job, proc, rec):
        if job["cell"] == "a" and ends["n"] < 3:
            ends["n"] += 1
            return f"{sq.MEMORY_END_PREFIX}: x"
        return None

    res = sq.run_queue(
        cfg,
        queue,
        {c: 500 for c in "abc"},
        lambda j, c, n: SimpleNamespace(poll=lambda: 0, kill=lambda: None),
        finish,
        sleep=lambda s: None,
        log=lambda *_: None,
    )
    assert res["broken"] == {} and res["valid"]["a"] == 1


def _hooks(tmp_path, full=8000, learned=1000):
    cfg = sq.QueueConfig(2, 2, "0-3", 20_000, 100)
    sch = {"classes": {CELL: "light"}, "peaks_mb": {CELL: full}}
    ctx = {"work": str(tmp_path), "claim_cpus": "0-3", "run_name": "r", "no_cgroup": True, "mem_gb": 24}
    start, finish = driver.lane_hooks(
        ctx, cfg, sch, {CELL: {"backend": "sqlite"}}, {CELL: learned}, log=lambda *_: None
    )
    return cfg, finish


def _killed_row(limit):
    return {
        "outcome": "error",
        "valid": False,
        "invalid_reason": "no row",
        "error": "child exit -9: ",
        "metrics": {},
        "cgroup_limit_mb": limit,
        "cgroup_peak_mib": limit * 0.99,
        "backend": "sqlite",
        "lane": "table_olap",
        "scale": "tpch_small",
        "workload": "q01",
        "durability_class": "-",
    }


def test_a_timed_run_killed_for_memory_below_the_full_cap_is_queued_again(tmp_path):
    cfg, finish = _hooks(tmp_path)
    row = _killed_row(1100)
    rec = {
        "worker": 0,
        "extra": False,
        "need_mb": 1100,
        "overlaps": [],
        "busy_fraction": 0.0,
        "window": lambda a, b: ([], 0.0),
        "throttle_reason": None,
    }
    proc = SimpleNamespace(run=SimpleNamespace(finish=lambda ctx: dict(row), limit_mb=1100))
    reason = finish({"job": "q1", "cell": CELL, "rep": 1, "block": 1}, proc, rec)
    assert reason.startswith(sq.MEMORY_END_PREFIX)


def test_a_timed_run_killed_for_memory_at_the_full_cap_is_the_outcome_out_of_memory(tmp_path):
    cfg, finish = _hooks(tmp_path)
    row = _killed_row(8000)
    rec = {
        "worker": 0,
        "extra": False,
        "need_mb": 8050,  # the margin took a learned limit to the cap
        "overlaps": [],
        "busy_fraction": 0.0,
        "window": lambda a, b: ([], 0.0),
        "throttle_reason": None,
    }
    proc = SimpleNamespace(run=SimpleNamespace(finish=lambda ctx: dict(row), limit_mb=8000))
    assert finish({"job": "q1", "cell": CELL, "rep": 1, "block": 1}, proc, rec) is None
    stored = core.read_rows(str(tmp_path / "rows.jsonl"))[-1]
    assert (
        stored["outcome"] == "out of memory"
        and stored["valid"] is True
        and "invalid_reason" not in stored
        and stored["metrics"] == {}
    )


def test_a_wrong_answer_that_filled_the_cache_is_not_taken_for_a_memory_end(tmp_path):
    cfg, finish = _hooks(tmp_path)
    row = dict(
        _killed_row(1100), invalid_reason=None, outcome="wrong", error=None, valid=True, metrics={"median_ms": 1.0}
    )
    rec = {
        "worker": 0,
        "extra": False,
        "need_mb": 1100,
        "overlaps": [],
        "busy_fraction": 0.0,
        "window": lambda a, b: ([], 0.0),
        "throttle_reason": None,
    }
    proc = SimpleNamespace(run=SimpleNamespace(finish=lambda ctx: dict(row), limit_mb=1100))
    assert finish({"job": "q1", "cell": CELL, "rep": 1, "block": 1}, proc, rec) is None
    assert rec["settled"] == "wrong" and rec["twin"] == CELL + core.AA_SUFFIX


def test_memory_peak_knows_a_run_that_was_killed_at_its_limit():
    assert memory_peak.ended_for_memory(-9, 990.0, 1000)
    assert not memory_peak.ended_for_memory(-9, 500.0, 1000)  # killed by something else
    assert not memory_peak.ended_for_memory(1, 999.0, 1000)
    assert memory_peak.ended_for_memory(0, None, None, flagged=True)  # a container that says it was OOM-killed


def test_vector_run_killed_for_memory_is_queued_again_at_the_full_cap_and_counted_at_it(tmp_path, monkeypatch):
    from vector_lane import containers, queue_run

    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])
    monkeypatch.setattr(memory_peak, "ended_for_memory", lambda rc, peak, limit, flagged=False: True)
    cfg = sq.QueueConfig(2, 2, "0-3", 10_000, 100)
    start, finish = queue_run.queue_hooks(
        cfg,
        lambda job: [sys.executable, "-c", "import os,signal; os.kill(os.getpid(), signal.SIGKILL)"],
        lambda: [],
        str(tmp_path / "q.jsonl"),
        gate=lambda: (True, 50.0),
        taskset=False,
        read_stat=lambda: "cpu0 1 0 0 1\n",
        full_mb=4000,
    )
    job = {"job": "q1", "cell": "a/b", "rep": 1, "block": 1, "worker": 0}
    child = start(job, "0-1", 600)
    child.p.wait()
    rec = {
        "worker": 0,
        "cpus": "0-1",
        "need_mb": 600,
        "extra": False,
        "t0": time.time() - 1,
        "t1": time.time(),
        "overlaps": [],
        "busy_fraction": 0.0,
        "throttle_ms": None,
        "throttle_share": None,
    }
    assert finish(job, child, rec).startswith(sq.MEMORY_END_PREFIX)
    child = start(job, "0-1", 4100)
    child.p.wait()
    assert finish(job, child, dict(rec, need_mb=4100)) is None
    last = json.loads(open(tmp_path / "q.jsonl").read().strip().splitlines()[-1])
    assert last["outcome"] == "out of memory"
    assert last["need_mb"] == 4000 and last["reservation_mb"] == 4100


# ---------------------------------------------------------------- a served cell is charged for its client and its server in every lane


@pytest.mark.parametrize(
    "mod",
    [
        "time_series_cli",
        "text_search_cli",
        "cross_model_cli",
        "key_value_cli",
        "document_cli",
        "graph_cli",
        "lifecycle_cli",
        "table_cli",
    ],
)
def test_every_lane_names_its_served_engines_so_calibration_charges_them_twice(mod):
    m = __import__(mod)
    a = SimpleNamespace(
        work="/w",
        data_root="/d",
        mem_gb=2,
        nice=None,
        solo_cpus="0-1",
        budget_gb=1,
        margin_mb=1,
        no_cgroup=True,
        run_name="r",
        allow_foreign=True,
        gate_wait_s=1,
    )
    ctx = m.mkctx(a)
    registry = getattr(m, "ENGINES", None) or (m.engines.ENGINES if hasattr(m, "engines") else m.le.ENGINES)
    want = sorted(b for b, c in registry.items() if getattr(c, "klass", None) == "served")
    assert want and ctx["served_backends"] == want
    cells = {backend: {"backend": backend} for backend in [*want, "no-such-engine"]}
    # a test that runs in one container has one ceiling for both sides, so it is charged once (#1112)
    apart = [b for b in want if not one_container.image_for(driver.CLI, b)]
    assert driver.queue_weights(ctx, cells) == dict.fromkeys(apart, 2)


# ---------------------------------------------------------------- the first run over a limit settles the cell, in every lane (#878, review)


class _Proc:
    def poll(self):
        return 0

    def kill(self):
        pass


def _settle_queue(settle_cell="a", have=None, settled=None):
    cfg = sq.QueueConfig(2, 2, "0-3", 10_000, 100)
    q = sq.build_queue(["a", "b"], 2, needed=3, seed=1, spares=0)
    started = []

    def start(job, cpus, need):
        started.append(job["cell"])
        return _Proc()

    def finish(job, proc, rec):
        if job["cell"] == settle_cell:
            rec["settled"] = "over cap"  # a lane's finish names the outcome of a run that has no figure
        return None

    res = sq.run_queue(
        cfg, q, {"a": 100, "b": 100}, start, finish, have=have, settled=settled, poll_s=0.001, log=lambda *_: None
    )
    return res, started


def test_the_first_finished_run_over_its_limit_settles_the_cell_and_no_further_run_of_it_starts():
    res, started = _settle_queue()
    assert started.count("a") == 1 and started.count("b") == 3
    assert res["settled"] == {"a": "over cap"} and "a" not in res["short"] and not res["broken"]


def test_a_restart_starts_no_job_of_a_settled_cell():
    res, started = _settle_queue(settle_cell="none", have={"a": 1}, settled={"a": "over cap"})
    assert "a" not in started and res["settled"] == {"a": "over cap"}


def test_the_table_driver_and_the_vector_queue_name_the_run_that_settles(tmp_path, monkeypatch):
    from vector_lane import containers, queue_run

    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])
    cfg = sq.QueueConfig(2, 2, "0-3", 10_000, 100)
    start, finish = queue_run.queue_hooks(
        cfg,
        lambda job: [sys.executable, "-c", "import time; time.sleep(30)"],
        lambda: [],
        str(tmp_path / "q.jsonl"),
        gate=lambda: (True, 50.0),
        taskset=False,
        read_stat=lambda: "cpu0 1 0 0 1\n",
        cap_s=0.2,
    )
    job = {"job": "q1", "cell": "a/b", "rep": 1, "block": 1, "worker": 0}
    child = start(job, "0-1", 600)
    while child.poll() is None:
        time.sleep(0.05)
    rec = {
        "worker": 0,
        "cpus": "0-1",
        "need_mb": 600,
        "extra": False,
        "t0": time.time() - 1,
        "t1": time.time(),
        "overlaps": [],
        "busy_fraction": 0.0,
        "throttle_ms": None,
        "throttle_share": None,
    }
    assert finish(job, child, rec) is None and rec["settled"] == "did not finish"


def test_a_cell_broken_by_three_runs_shows_no_number_even_with_one_lucky_valid_run():
    rows = [
        prow(t=1.0),
        prow(t=2.0, valid=False, reason="error", outcome="error"),
        prow(t=3.0, valid=False, reason="error", outcome="error"),
        prow(t=4.0, valid=False, reason="error", outcome="error"),
    ]
    c = analyze.verdicts(rows, None, sched(cid()))["cells"][cid()]
    assert c["outcome"] == "broken" and c["index_mean"] is None and c["n"] == 0 and c["reasons"]


def test_the_vector_verdict_has_no_number_for_a_broken_cell_and_keeps_not_reached_as_an_outcome(tmp_path, capsys):
    import vector_lane.__main__ as vm

    out = tmp_path
    (out / "queue.json").write_text(
        json.dumps(
            {"control": {"cell": "x/d", "copy": "x/d@aa"}, "cells": ["x/d", "y/d"], "needed": {"x/d": 3, "y/d": 3}}
        )
    )
    base = {
        "mode": "parallel",
        "role": "data",
        "mixed_pass": None,
        "cpus_ok": True,
        "p50_ms": 1.0,
        "qps": 10.0,
        "ingest_s": 1.0,
        "index_s": 1.0,
    }
    rows = [
        dict(base, exec_id="e1", job="q1", outcome="reached", recall10=0.99),
        dict(base, exec_id="e2", job="q2", outcome="error", error="boom"),
        dict(base, exec_id="e3", job="q3", outcome="error", error="boom"),
        dict(base, exec_id="e4", job="q4", outcome="error", error="boom"),
        dict(base, exec_id="e5", job="q5", outcome="not reached", recall10=0.5),
    ]
    (out / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    cells = {"x/d": ["e1", "e2", "e3", "e4"], "y/d": ["e5"]}
    qlog = []
    for c, ids in cells.items():
        for i, e in enumerate(ids):
            qlog.append(
                {
                    "job": "q" + e[1:],
                    "exec_id": e,
                    "cell": c,
                    "mixed_pass": None,
                    "foreign_busy_cores": 0.0,
                    "start": float(e[1:]),
                    "end": float(e[1:]) + 0.5,
                }
            )
    (out / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in qlog))
    assert vm.main(["verdict", "--out-dir", str(out)]) == 0
    res = json.loads(capsys.readouterr().out)["cells"]
    assert res["x/d"]["outcome"] == "broken" and res["x/d"]["index_mean"] is None and res["x/d"]["reasons"]
    assert res["y/d"]["outcome"] == "not reached" and res["y/d"]["recall10"]["min"] == 0.5


@pytest.mark.parametrize("peak,limit", [(8192, 9216), (24000, 24576), (24576, 24576)])
def test_host_margin_cannot_raise_either_launcher_above_the_cell_cap(tmp_path, monkeypatch, peak, limit):
    from vector_lane import queue_run

    cfg = sq.QueueConfig(2, 2, "0-3", 64000, 1024)
    need = sq.need_mb(cfg, peak)
    assert sq.charge_mb(cfg, peak) == need == peak + 1024
    assert sq.charge_mb(cfg, peak, 2) == need * 2

    class Intercepted(Exception):
        pass

    def capture(argv, *, env, **kwargs):
        assert f"MemoryMax={limit}M" in argv and "MemorySwapMax=0" in argv
        assert env[key] == str(limit)
        raise Intercepted

    monkeypatch.setattr(subprocess, "Popen", capture)
    monkeypatch.setattr(core, "CapSlot", lambda *a, **k: None)
    ctx = {"work": str(tmp_path), "data_root": str(tmp_path), "mem_gb": 24, "allow_foreign": True}
    key = "TABLELANES_MEM_LIMIT_MB"
    with pytest.raises(Intercepted):
        driver.Run(
            {"backend": "sqlite"}, "0-1", "0-1", ctx, "data", "parallel", {"need_mb": need, "cgroup": True}, share=2
        )
    key = "VECLANE_MEM_LIMIT_MB"
    start, _ = queue_run.queue_hooks(
        cfg,
        lambda job: ["child"],
        lambda: [],
        str(tmp_path / "log"),
        gate=lambda: (True, 50.0),
        cgroup=True,
        read_stat=lambda: "cpu0 1 0 0 1\n",
        full_mb=24576,
    )
    with pytest.raises(Intercepted):
        start({"job": "q1", "worker": 0, "cell": "a/b"}, "0-1", need)


def test_calibration_that_filled_the_full_cap_thanks_to_the_margin_needs_no_larger_retry():
    row = {"valid": True, "peak_mb": 7950, "cgroup_limit_mb": 8000, "cgroup_peak_mib": 7999}
    assert not driver.filled_smaller_cap(row, 8000)
    assert driver.filled_smaller_cap(row, 9000)


@pytest.mark.parametrize(
    "source,peak,expected",
    [("cap", 8192, 8192), ("cap", 32768, 24576), ("solo", 3000.4, 3513), ("solo", 24696, 24576)],
)
def test_full_retry_uses_the_same_limits_as_the_launcher(source, peak, expected):
    cfg = sq.QueueConfig(2, 2, "0-3", 64000, 512)
    schedule = {"peaks_mb": {CELL: peak}, "peak_source": {CELL: source}}
    assert driver.full_limit_mb({"mem_gb": 24}, cfg, schedule, CELL) == expected


def test_replan_checks_the_current_budget_instead_of_the_previous_full_limit(tmp_path):
    ctx = {"work": str(tmp_path), "run_name": "r", "mem_gb": 8}
    row = dict(
        _killed_row(8192),
        mode="calibration",
        run="r",
        valid=True,
        outcome="out of memory",
        peak_mb=24576,
        full_limit_mb=8192,
        calibration_peak_mib=8192,
    )
    (tmp_path / "rows.jsonl").write_text(json.dumps(row) + "\n")
    (tmp_path / "peaks.json").write_text(json.dumps({CELL: 8192}))
    sch = {"peaks_mb": {CELL: 24576}}
    assert driver.read_peaks(ctx, sch) == {CELL: 8192}
    assert driver.read_peaks(dict(ctx, mem_gb=24), sch) == {}


def test_the_fallback_limit_respects_the_engine_startup_floor_inside_the_budget():
    cfg = sq.QueueConfig(2, 2, "0-3", 64000, 512)
    ctx = {"mem_gb": 24, "memory_floor": lambda backend: 23552}
    schedule = {"peaks_mb": {CELL: 8192}, "peak_source": {CELL: "cap"}}
    assert driver.full_limit_mb(ctx, cfg, schedule, CELL) == 23552
    assert driver.full_limit_mb(dict(ctx, mem_gb=16), cfg, schedule, CELL) == 16384


# ---------------------------------------------------------------- foreign load never voids a calibration run (#794)


@pytest.mark.parametrize(
    ("load", "why"),
    [({"foreign_cores_mean": 7.97}, "foreign CPU 7.97 cores"), ({"foreign_containers": 2}, "foreign container")],
)
def test_foreign_load_voids_a_timed_run_and_is_only_recorded_on_a_calibration_run(load, why):
    row = {"outcome": "answered", "metrics": {"median_ms": 1.0}, **load}
    assert driver.judge(dict(row, mode="parallel"), {}) == why
    calibration = dict(row, mode="calibration")
    assert driver.judge(calibration, {}) is None
    assert calibration["foreign_load"] == why
    assert driver.judge(dict(calibration, outcome="error"), {}) == "errored"  # its own failure still voids it


def test_the_vector_verdict_ignores_foreign_load_for_a_calibration_run_only():
    assert not vv.run_valid(vrow("a"), None, 7.97)[0]
    assert vv.run_valid(vrow("a"), None, 7.97, foreign_voids=False)[0]
    assert not vv.run_valid(vrow("a", "error", error="x"), None, 7.97, foreign_voids=False)[0]
