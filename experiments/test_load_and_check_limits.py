"""The limits of #846: a load with its index build (one limit per size) and an untimed check of one query (300 s), both ended from outside the process.

The stand-in for an embedded engine that never lets go of the interpreter is a C sleep through `ctypes.PyDLL`: no thread of its own process runs while it sleeps."""

import ctypes
import json
import os
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("table_lanes", "document_lanes", ""):
    sys.path.insert(0, os.path.join(HERE, d) if d else HERE)

import smoke_check  # noqa: E402
import table_core as core  # noqa: E402

libc = ctypes.PyDLL(None)  # a call through PyDLL keeps the interpreter lock for its whole duration


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(core, "CAP_GRACE_S", 0.2)
    monkeypatch.setattr(core, "LOAD_CAP_S_BY_SIZE", {"small": 1})


def test_a_step_that_holds_the_interpreter_is_ended_from_outside(tmp_path):
    def target():
        core.arm_cap(0.3)
        libc.sleep(60)

    t = time.monotonic()
    rc = core.run_supervised(target, str(tmp_path / "x.cap"), lambda slot, path: "killed", grace_s=0.2, poll_s=0.05)
    assert rc == "killed" and time.monotonic() - t < 20
    assert not any(f.startswith("x.cap") for f in os.listdir(tmp_path))  # the slot files go with it


def test_a_query_past_its_cap_is_on_file_as_over_cap_and_the_next_query_runs(tmp_path):
    fpath = str(tmp_path / "forms_e.json")

    def body():
        forms = json.load(open(fpath)) if os.path.exists(fpath) else {}
        for q in ("q1", "q2", "q3"):
            if q in forms:
                continue
            core.arm_query(q, "f", None, cap_s=0.3)
            if q == "q2":
                libc.sleep(60)
            core.disarm_cap()
            forms[q] = {"outcome": "answered", "tried": []}
            core.write_json_atomic(fpath, forms)
        return 0

    t = time.monotonic()
    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0 and time.monotonic() - t < 30
    forms = json.load(open(fpath))
    assert forms["q2"]["outcome"] == "over cap" and forms["q2"]["tried"] == [{"form": "f", "status": "over cap"}]
    assert forms["q1"]["outcome"] == forms["q3"]["outcome"] == "answered"


def _load(tmp_path, body, scale="tpch_small"):
    store = tmp_path / "store" / "e"
    return store, core.load_supervised(str(tmp_path), "e", str(store), scale, lambda: body(store))


def test_a_load_past_its_limit_leaves_no_store_and_one_record(tmp_path):
    def body(store):
        core._begin_load()  # as `track_resources` says in a real load, before the engine writes the store
        os.makedirs(store)
        (store / "partial").write_text("x")
        libc.sleep(60)

    store, rc = _load(tmp_path, body)
    assert rc == 0 and not store.exists()
    rec = core.load_over_cap(str(tmp_path), "e")
    assert rec["outcome"] == "over cap" and rec["cap_s"] == 1 and "cap of 1 s" in rec["error"]
    assert [f for f in os.listdir(tmp_path) if f.startswith("load_")] == ["load_over_cap_e.json"]
    form = core.over_cap_form(str(tmp_path), "e")
    assert (
        form["outcome"] == "over cap" and "form" not in form and "method" not in form
    )  # a lane writes a static row from it


def test_a_load_inside_its_limit_has_no_record_and_a_stale_one_goes(tmp_path):
    core.write_json_atomic(core.load_over_cap_path(str(tmp_path), "e"), {"name": "e", "cap_s": 1, "error": "old"})

    def body(store):
        core.track_resources(types.SimpleNamespace())  # the load starts: the old record and the old load.json go
        os.makedirs(store)
        (store / "load.json").write_text("{}")
        return 0

    store, rc = _load(tmp_path, body)
    assert rc == 0 and (store / "load.json").exists() and core.load_over_cap(str(tmp_path), "e") is None


def test_a_size_without_a_limit_runs_in_this_process(tmp_path):
    here = []
    store, rc = _load(tmp_path, lambda s: here.append(os.getpid()) or 0, scale="tpch_large")
    assert rc == 0 and here == [os.getpid()] and core.load_cap_s("beir_hotpotqa_large") is None
    assert core.load_cap_s("openalex_small") == 1


def test_the_limits_are_in_one_table():
    assert core.CAP_S == 300 and core.__dict__["LOAD_CAP_S_BY_SIZE"] is not None


def test_an_engine_with_a_load_over_cap_is_over_cap_in_the_study_cells_and_the_analysis(tmp_path):
    import document_cli
    import document_cells as dc

    core.write_json_atomic(
        core.load_over_cap_path(str(tmp_path), "sqlite"),
        {
            "name": "sqlite",
            "outcome": "over cap",
            "cap_s": 3600,
            "error": "the load with its index build passed the cap of 3600 s; the run was stopped",
        },
    )
    a = types.SimpleNamespace(work=str(tmp_path), backends="sqlite", only=None)
    cs = document_cli.study_cells(a)
    assert cs and all(f["outcome"] == "over cap" and f["load_over_cap"] for _, f in cs)
    assert len(cs) == len(dc.cell_list(["sqlite"], document_cli.SCALE))
    # the plan does not queue them; the analysis names them
    (tmp_path / "rows.jsonl").write_text("")
    document_cli.cmd_analyze(types.SimpleNamespace(work=str(tmp_path)))
    v = json.load(open(tmp_path / "verdicts.json"))
    assert v["loads_over_cap"][0]["name"] == "sqlite"
    assert "sqlite: over cap" in open(tmp_path / "verdicts.md").read()
    import table_driver

    table_driver.static_rows(
        {"work": str(tmp_path), "run_name": "t"}, cs
    )  # what `solo` writes for them: one row per cell, never a missing one
    rows = core.read_rows(str(tmp_path / "rows.jsonl"))
    assert (
        len(rows) == len(cs)
        and {r["outcome"] for r in rows} == {"over cap"}
        and {r["backend"] for r in rows} == {"sqlite"}
    )


def test_an_error_in_the_supervised_step_is_a_failed_step(tmp_path):
    """The step runs in a child, so its exception cannot reach the caller: the return value must say that it failed, and the smoke records it."""

    def body():
        raise RuntimeError("the check broke")

    rc = core.qualify_supervised(str(tmp_path), "x", str(tmp_path / "forms_x.json"), body)
    assert rc not in (0, None)
    errors = []
    smoke_check.step(errors, "x", "qualify", rc, out=lambda *_: None)
    assert errors


def test_a_load_that_returns_after_its_limit_but_before_the_kill_is_over_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "CAP_GRACE_S", 30.0)  # the supervisor would not have acted yet

    def body(store):
        core._begin_load()
        os.makedirs(store)
        time.sleep(1.5)
        (store / "load.json").write_text("{}")
        return 0

    store, rc = _load(tmp_path, body)
    assert rc == 0 and not store.exists() and core.load_over_cap(str(tmp_path), "e")["cap_s"] == 1


def test_a_query_that_answers_after_its_cap_is_over_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "CAP_GRACE_S", 30.0)
    fpath = str(tmp_path / "forms_e.json")

    def body():
        forms = json.load(open(fpath)) if os.path.exists(fpath) else {}
        for q in ("q1", "q2"):
            if q in forms:
                continue
            try:
                core.arm_query(q, "f", None, cap_s=0.3)
                if q == "q1":
                    time.sleep(0.8)  # answers, but late
            finally:
                core.disarm_query()
            forms[q] = {"outcome": "answered", "tried": []}
            core.write_json_atomic(fpath, forms)
        return 0

    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0
    forms = json.load(open(fpath))
    assert forms["q1"]["outcome"] == "over cap" and forms["q2"]["outcome"] == "answered"


def test_a_query_over_its_cap_removes_only_per_run_resources(tmp_path):
    eng = types.SimpleNamespace(cname="c", run_vol="r", golden_vol="g", volume="v")
    seen = {}

    def body():
        core.arm_query("q", "f", eng, cap_s=0.2)
        seen["extra"] = json.load(open(os.environ[core.CAP_SLOT_ENV] + ".extra"))
        libc.sleep(60)

    removed = []
    fpath = str(tmp_path / "forms.json")
    rc = core.run_supervised(
        body,
        str(tmp_path / "q.cap"),
        lambda slot, path: removed.append(json.load(open(path + ".extra"))) or 3,
        grace_s=0.1,
        poll_s=0.05,
    )
    assert rc == 3 and "golden_vol" not in removed[0] and "volume" not in removed[0]
    assert removed[0]["cname"] == "c" and removed[0]["run_vol"] == "r" and not os.path.exists(fpath)


def test_a_load_that_stops_at_a_failed_check_keeps_the_earlier_store_and_record(tmp_path):
    store = tmp_path / "store" / "e"
    os.makedirs(store)
    (store / "load.json").write_text("{}")
    _, rc = _load(tmp_path, lambda s: 1)  # the lane's body returned before it made an engine
    assert rc == 1 and (store / "load.json").exists()


def test_the_plan_leaves_out_old_rows_of_an_engine_whose_load_is_over_cap(tmp_path):
    core.write_json_atomic(core.load_over_cap_path(str(tmp_path), "e"), {"name": "e", "cap_s": 1, "error": "x"})
    rows = [{"backend": "e", "scale": "s"}, {"backend": "f", "scale": "s"}]
    assert core.without_over_cap_loads(str(tmp_path), rows) == [rows[1]]


def test_tracking_for_an_untimed_check_keeps_the_record_and_load_json_of_a_finished_load(tmp_path):
    """#866 review: a smoke runs a load and then a check in one parent; the check must not remove what the load left (`begin_load=False`)."""
    keep = tmp_path / "load.json"
    keep.write_text("{}")
    core._LOAD_START[:] = [str(keep)]
    try:
        core.track_resources(types.SimpleNamespace(), begin_load=False)
        assert keep.exists() and core._LOAD_START == [str(keep)]
        core.track_resources(types.SimpleNamespace())
        assert not keep.exists()
    finally:
        core._LOAD_START.clear()


def test_a_check_over_its_limit_keeps_the_loaded_store(tmp_path, monkeypatch):
    """A whole-store check (capabilities, durability, integrity) over its limit removes its own container and run volume, never the loaded store."""
    eng = types.SimpleNamespace(cname="c", run_vol="r", golden_vol="g", volume="v")
    removed = []
    monkeypatch.setattr(
        core, "remove_server_detached", lambda e: removed.append({k: getattr(e, k, None) for k in core.RESOURCE_ATTRS})
    )
    monkeypatch.setattr(core, "load_cap_s", lambda scale, size=None: 0.2)

    def body():
        core.track_resources(eng, every_s=0.01, begin_load=False)
        time.sleep(60)  # releases the interpreter lock, so the tracker thread writes the names first

    assert core.check_supervised(str(tmp_path), "capabilities", "e", "x_small", body) == 0
    assert removed and removed[0]["golden_vol"] is None and removed[0]["volume"] is None
    assert removed[0]["cname"] == "c" and removed[0]["run_vol"] == "r"
    assert os.path.exists(core.check_over_cap_path(str(tmp_path), "capabilities", "e"))
