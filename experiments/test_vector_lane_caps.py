"""vector_lane: the time limits enforced from outside (humemai/mmdbbench#866). No docker, no real engine: the stand-in engine of test_vector_lane_store.py, and caps
of a fraction of a second."""

import json
import os
import time
import types

import pytest

import test_vector_lane_store as base
from vector_lane import cell, containers, limits, store
from vector_lane import __main__ as cli

core = limits.core
FileEngine, args, build = base.FileEngine, base.args, base.build
toy = base.toy  # the fixture of the store tests: a stand-in engine on a real SQLite file


@pytest.fixture(autouse=True)
def _no_container_sweep(monkeypatch):
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])
    monkeypatch.setattr(core, "CAP_GRACE_S", 0.2)


def build_args(toy, **kw):
    tmp, b = toy
    ns = dict(
        schedule=str(tmp / "sched.json"),
        one=False,
        arm=None,
        dataset=None,
        arcadedb=None,
        store_root=str(tmp / "stores"),
        data_root=str(tmp),
        workdir=str(tmp / "w"),
        mem_gib=1,
        heap="1g",
        cpus=None,
        smoke_base=b,
        n_base=300,
        n_queries=20,
        verify_sha=False,
    )
    ns.update(kw)
    return types.SimpleNamespace(**ns)


def schedule_of(toy, cell_id="fake_file/toy5"):
    with open(toy[0] / "sched.json", "w") as f:
        json.dump({"cells": [cell_id]}, f)


def fake_build_argv(sleep_s):
    """The build step as a child process that takes `sleep_s` seconds, so that the cap, not the engine, is what ends it."""
    return lambda arm, ds, extra, spec="": ["python3", "-c", f"import time; time.sleep({sleep_s})"]


def test_build_past_the_load_cap_is_ended_and_recorded(toy, monkeypatch):
    schedule_of(toy)
    monkeypatch.setitem(core.LOAD_CAP_S_BY_SIZE, "small", 0.5)
    monkeypatch.setattr(cli, "build_argv", fake_build_argv(30))
    sdir = store.store_dir(str(toy[0] / "stores"), "fake_file", "toy5")
    os.makedirs(sdir)
    open(os.path.join(sdir, "partial"), "w").close()
    a = build_args(toy)
    t0 = time.time()
    assert cli.cmd_build(a) == 0
    assert time.time() - t0 < 20  # ended by the cap, not after the 30 s of the child
    rec = core.load_over_cap(a.workdir, "fake_file.toy5")
    assert rec["outcome"] == "over cap" and rec["cap_s"] == 0.5
    assert not os.path.exists(sdir)  # the partial store is removed
    # a second start reads the record and does not build again
    monkeypatch.setattr(cli, "build_argv", lambda *x, **k: pytest.fail("a build over cap must not be tried again"))
    assert cli.cmd_build(a) == 0


def test_build_under_the_load_cap_is_left_alone(toy, monkeypatch):
    schedule_of(toy)
    monkeypatch.setitem(core.LOAD_CAP_S_BY_SIZE, "small", 60)
    monkeypatch.setattr(cli, "build_argv", fake_build_argv(0))
    a = build_args(toy)
    assert cli.cmd_build(a) == 0
    assert core.load_over_cap(a.workdir, "fake_file.toy5") is None


def test_build_failure_still_reports_a_nonzero_code(toy, monkeypatch):
    schedule_of(toy)
    monkeypatch.setattr(cli, "build_argv", lambda *x, **k: ["python3", "-c", "raise SystemExit(3)"])
    assert cli.cmd_build(build_args(toy)) == 1


def test_load_s_is_a_metric_only_from_a_timed_claim():
    from vector_lane import verdict

    single = {"store_phase": "single", "ingest_s": 2.0, "index_s": 3.0}
    assert verdict.metric_value(single, "load_s") == 5.0
    assert verdict.metric_value(dict(single, store_phase="measure"), "load_s") is None
    assert verdict.run_index(dict(single, store_phase="measure", p50_ms=1.0, qps=1.0)) is None


def test_query_past_the_cap_is_over_cap(toy, monkeypatch):
    monkeypatch.setattr(core, "CAP_S", 0.2)
    orig = FileEngine.search

    def slow(self, q, k):
        time.sleep(0.5)
        return orig(self, q, k)

    monkeypatch.setattr(FileEngine, "search", slow)
    a = args(toy)
    row = cell.run_cell(
        "fake_file",
        "toy5",
        1,
        "parallel",
        a["data_root"],
        a["workdir"],
        None,
        calibrate=True,
        smoke_base=a["smoke_base"],
        n_base=300,
        n_queries=20,
    )
    assert row["outcome"] == "over cap" and row["cap_s"] == 0.2 and "past the cap" in row["error"]


def test_query_under_the_cap_is_unchanged(toy):
    a = args(toy)
    row = cell.run_cell(
        "fake_file",
        "toy5",
        1,
        "parallel",
        a["data_root"],
        a["workdir"],
        None,
        calibrate=True,
        smoke_base=a["smoke_base"],
        n_base=300,
        n_queries=20,
    )
    assert row["outcome"] in ("reached", "not reached")


def test_hung_query_is_ended_from_outside_and_recorded(toy, monkeypatch):
    """A query that never returns (an engine holding the interpreter) is ended by the supervisor of `cmd_cell`, which writes the over-cap row."""
    monkeypatch.setattr(core, "CAP_S", 0.3)
    monkeypatch.setattr(FileEngine, "search", lambda self, q, k: time.sleep(60))
    tmp, b = toy
    out = tmp / "rows.jsonl"
    ns = types.SimpleNamespace(
        arm="fake_file",
        dataset="toy5",
        rep=1,
        mode="parallel",
        data_root=str(tmp),
        workdir=str(tmp / "w"),
        cpus=None,
        smoke_data=False,
        smoke_base=b,
        n_base=300,
        n_queries=20,
        mem_gib=1,
        heap="1g",
        calibrate=True,
        oppoints=None,
        calibrate_if_missing=False,
        verify_sha=False,
        store_root=None,
        out=str(out),
    )
    t0 = time.time()
    assert cli.cmd_cell(ns) == 1
    assert time.time() - t0 < 20
    rows = [json.loads(x) for x in open(out)]
    assert len(rows) == 1 and rows[0]["outcome"] == "over cap" and rows[0]["cap_enforced_by"] == "driver"
    assert rows[0]["backend"] == "fake_file"


def test_cell_of_a_build_over_cap_writes_the_row_and_opens_nothing(toy, monkeypatch):
    tmp, b = toy
    os.makedirs(tmp / "w")
    core.write_json_atomic(
        core.load_over_cap_path(str(tmp / "w"), "fake_file.toy5"),
        {"name": "fake_file.toy5", "outcome": "over cap", "cap_s": 1, "error": "the load passed the cap"},
    )
    monkeypatch.setattr(cell, "run_cell", lambda *x, **k: pytest.fail("nothing is opened"))
    out = tmp / "rows.jsonl"
    ns = types.SimpleNamespace(
        arm="fake_file",
        dataset="toy5",
        rep=1,
        mode="parallel",
        workdir=str(tmp / "w"),
        store_root=str(tmp / "stores"),
        out=str(out),
    )
    assert cli.cmd_cell(ns) == 1
    row = json.loads(open(out).read())
    assert row["outcome"] == "over cap" and row["load_over_cap"] is True and row["cap_s"] == 1
