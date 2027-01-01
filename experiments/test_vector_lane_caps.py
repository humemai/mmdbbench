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
    """The build step as a child process that takes `sleep_s` seconds, so that the cap, not the engine, is what ends it. It says that it has begun, as `build_cell` does."""
    code = f"import os, time; open(os.environ['{core.CAP_SLOT_ENV}'] + '.begun', 'w').close() if '{core.CAP_SLOT_ENV}' in os.environ else None; time.sleep({sleep_s})"
    return lambda arm, ds, extra, spec="": ["python3", "-c", code]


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


def test_a_build_says_that_it_has_begun_before_it_touches_the_store(toy, monkeypatch, tmp_path):
    slot = tmp_path / "slot.cap"
    monkeypatch.setenv(core.CAP_SLOT_ENV, str(slot))
    assert cli.cmd_build(build_args(toy, one=True, arm="fake_file", dataset="toy5")) == 0
    assert os.path.exists(f"{slot}.begun")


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


@pytest.mark.parametrize("copied", [False, True])
@pytest.mark.parametrize("fault", ["mask", "unreadable", "missing"])
def test_failed_recheck_prevents_vector_tuning_even_if_cleanup_times_out(toy, monkeypatch, copied, fault):
    tmp, _ = toy
    if copied:
        build(toy)
    slot_path = str(tmp / "cell.cap")
    monkeypatch.setenv(core.CAP_SLOT_ENV, slot_path)
    checked = []

    def evidence(*, memory_key):
        assert memory_key == "VECLANE_MEM_LIMIT_MB"
        checked.append(True)
        if len(checked) == 1:
            return {"driver_budget": {"cpus": "0-3"}}
        if fault == "unreadable":
            raise OSError("cannot read cpu.max")
        return {} if fault == "missing" else {"driver_budget": {"cpus": "0"}}

    monkeypatch.setattr(cell.cell_budget, "driver_fields", evidence)
    monkeypatch.setattr(FileEngine, "search", lambda *args: pytest.fail("search after allocation changed"))
    row = base.measure(toy, store_root=str(tmp / "stores") if copied else None)
    assert row["cache_drop_restart_done"] and len(checked) == 2
    assert row["invalid_reason"] == "driver budget" and row["outcome"] == "error"
    assert row["driver_budget"] == {"cpus": "0-3"} and "driver_budget_rechecked" not in row
    assert "timed_t0" not in row and not (tmp / "op.json").exists()
    assert not list((tmp / "w").glob("measure-*"))

    cli._check_cell_limit(types.SimpleNamespace(passed=lambda: True), cell.datasets.SPECS["toy5"], row)
    assert row["outcome"] == "error" and "cap_scope" not in row
    out = tmp / "rows.jsonl"
    slot = types.SimpleNamespace(overdue_entry=lambda grace: (core.CELL_SLOT, 1))
    assert cli._record_killed(types.SimpleNamespace(out=str(out)), slot, slot_path) == 1
    saved = json.loads(out.read_text())
    assert saved["outcome"] == "error" and saved["invalid_reason"] == "driver budget"
    assert saved["error"] == row["error"] and "cap_scope" not in saved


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
        clients=None,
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
        clients=None,
        workdir=str(tmp / "w"),
        store_root=str(tmp / "stores"),
        out=str(out),
    )
    assert cli.cmd_cell(ns) == 1
    row = json.loads(open(out).read())
    assert row["outcome"] == "over cap" and row["load_over_cap"] is True and row["cap_s"] == 1


# ---------------------------------------------------------------- mmdbbench#881: the load and the whole cell have limits of their own, enforced from outside


def cell_ns(toy, out):
    tmp, b = toy
    return types.SimpleNamespace(
        arm="fake_file",
        dataset="toy5",
        rep=1,
        mode="parallel",
        clients=None,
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


def test_a_hung_load_is_ended_from_outside_as_over_the_load_limit(toy, monkeypatch):
    monkeypatch.setattr(limits, "load_cap_s", lambda spec: 0.3)
    monkeypatch.setattr(FileEngine, "load", lambda self, base: time.sleep(60))
    out = toy[0] / "rows.jsonl"
    t0 = time.time()
    assert cli.cmd_cell(cell_ns(toy, out)) == 1 and time.time() - t0 < 20
    row = [json.loads(x) for x in open(out)][0]
    assert row["outcome"] == "over cap" and row["cap_scope"] == "load" and row["cap_s"] == 0.3
    assert "load with its index build passed its limit" in row["error"]
    from vector_lane import verdict

    ok, why = verdict.run_valid(row, None)
    assert (
        ok and not why
    )  # a finished run with no figure: the queue settles the cell at this first run (`rec["settled"]`, #878)
    assert row["outcome"] in verdict.CENSORED and verdict.run_figure(row) is None


def test_a_cell_over_its_whole_limit_is_ended_from_outside_apart_from_the_load(toy, monkeypatch):
    monkeypatch.setattr(limits, "cell_limit_s", lambda spec: 0.6)
    orig = FileEngine.search
    monkeypatch.setattr(FileEngine, "search", lambda self, q, k: (time.sleep(0.2), orig(self, q, k))[1])
    out = toy[0] / "rows.jsonl"
    assert cli.cmd_cell(cell_ns(toy, out)) == 1
    row = [json.loads(x) for x in open(out)][0]
    assert row["outcome"] == "over cap" and row["cap_scope"] == "cell" and "the cell passed its limit" in row["error"]


def test_a_load_under_its_limit_and_a_cell_under_its_limit_are_unchanged(toy, monkeypatch):
    monkeypatch.setattr(limits, "load_cap_s", lambda spec: 600)
    monkeypatch.setattr(limits, "cell_limit_s", lambda spec: 600)
    out = toy[0] / "rows.jsonl"
    assert cli.cmd_cell(cell_ns(toy, out)) == 0
    assert [json.loads(x) for x in open(out)][0]["outcome"] in ("reached", "not reached")


def test_the_queries_that_choose_the_effort_are_never_the_timed_ones():
    cal, timed = cell.split_queries(5000)
    assert (
        len(cal) == 1000
        and len(timed) == 4000
        and not set(cal) & set(timed)
        and sorted(cal + timed) == list(range(5000))
    )
    from vector_lane import scoring

    assert scoring.CHOICE_TARGET == 0.955 and scoring.TARGET == 0.95


def test_a_run_below_the_recall_of_0_95_gives_no_speed():
    from vector_lane import verdict

    ok = {"outcome": "reached", "recall10": 0.96, "p50_ms": 2.0, "qps": 100.0, "ingest_s": 1.0, "index_s": 1.0}
    low = dict(ok, outcome="not reached", recall10=0.94)
    assert verdict.run_index(ok) is not None
    assert verdict.metric_value(low, "p50_ms") is None and verdict.metric_value(low, "qps") is None
    assert verdict.run_index(low) is None and verdict.run_figure(low) is None
    assert verdict.metric_value(low, "load_s") == 2.0  # the load is not a speed of the search


def test_the_operating_point_file_is_written_under_a_lock_and_loses_no_cell(tmp_path):
    import multiprocessing

    path = str(tmp_path / "oppoints.json")

    def save(i):
        cell.save_oppoint(path, f"a/c{i}", {"outcome": "reached", "breadth": i, "recall": 0.96, "tried": []})

    ps = [multiprocessing.get_context("fork").Process(target=save, args=(i,)) for i in range(12)]
    [p.start() for p in ps]
    [p.join() for p in ps]
    assert sorted(cell.load_oppoints(path)) == sorted(f"a/c{i}" for i in range(12))


def test_arcadedb_uses_the_common_ceiling_in_both_forms_unless_explicitly_overridden():
    from vector_lane import engines

    assert engines.Config(8, "l2", 2, mem_gib=24).heap == "12g"
    assert engines.Config(8, "l2", 2, mem_gib=1).heap == "512m"
    assert engines.Config(8, "l2", 2, mem_gib=24, heap="4g").heap == "4g"
    srv = engines.ArcadeServer(engines.Config(8, "l2", 2, mem_gib=24))
    assert "-Xmx12g" in srv.java_opts() and "-Xms" not in srv.java_opts()


def test_the_arcadedb_server_loads_through_the_batch_endpoint_and_waits_longer_than_every_limit(monkeypatch):
    import numpy as np
    from vector_lane import engines

    srv = engines.ArcadeServer(engines.Config(3, "l2", 2, mem_gib=2))
    sql, posted = [], []
    monkeypatch.setattr(srv, "_sql", lambda s, *a, **k: sql.append(s))
    monkeypatch.setattr(srv, "_batch", lambda body: posted.append(body))
    srv.load(np.arange(9, dtype="float32").reshape(3, 3))
    assert posted and posted[0].count("\n") == 3 and '"@type": "vertex"' in posted[0] and "INSERT" not in "".join(sql)
    wait = limits.client_wait_s()
    assert wait > max(core.LOAD_CAP_S_BY_SIZE.values()) and wait > max(core.CELL_LIMIT_S_BY_SIZE.values())


def test_arangodb_is_told_its_memory_and_fails_on_a_missing_or_untrained_index(monkeypatch):
    from vector_lane import engines

    a = engines.ArangoDB(engines.Config(3, "l2", 2, mem_gib=3, cpuset="0-1"))
    a.nlists, a.n = 100, 10000

    class Col:
        def __init__(self, idx):
            self.idx = idx

        def add_index(self, spec):
            pass

        def indexes(self, with_hidden=False):
            return self.idx

    class Db:
        def __init__(self, idx):
            self.col = Col(idx)

        def collection(self, name):
            return self.col

    a.cfg.dim = 3
    for idx in ([{"type": "vector"}], [{"type": "vector", "training_state": "training"}], []):
        a.db = Db(idx)
        with pytest.raises(RuntimeError):  # a field that is missing is not "ready"
            a.build_index()
    a.db = Db([{"type": "vector", "training_state": "ready"}])
    a.build_index()
    assert a.extra["arangodb_nlists"] == a.nlists
    a.port = 1
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda *x, **k: types.SimpleNamespace(
            read=lambda: json.dumps(
                {"rocksdb.block-cache-size": 2**40, "rocksdb.total-write-buffer-size": 1, "cache.size": 1}
            ).encode(),
            __enter__=lambda s: s,
            __exit__=lambda *z: None,
        ),
    )
    monkeypatch.setattr(json, "load", lambda r: json.loads(r.read()))
    with pytest.raises(RuntimeError, match="memory override did not take"):
        a.check_memory_pools()
