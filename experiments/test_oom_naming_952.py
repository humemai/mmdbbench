"""humemai/mmdbbench#952: one function names a step or query that did not answer (`core.stopped_outcome`), and its evidence starts when the query is armed. One test
per way a kill for memory was lost or given to the wrong query. Fake engines and a fake docker; nothing timed."""

import json
import os
import signal
import sys
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (
    "",
    "table_lanes",
    "document_lanes",
    "graph_lanes",
    "key_value_lane",
    "cross_model_lane",
    "time_series_lane",
    "text_search_lane",
):
    sys.path.insert(0, os.path.join(HERE, _d))

import memory_peak  # noqa: E402
import table_core as core  # noqa: E402
from test_calibration_censored_794 import steps  # noqa: E402, F401
from test_table_lanes import _qualify  # noqa: E402

SERVED = types.SimpleNamespace(cname="c1")


def read(path):
    with open(path) as f:
        return json.load(f)


def test_the_t02_timing_prints_a_query_that_ran_out_of_memory(tmp_path, monkeypatch, capsys):
    import text_search_cli as tsc

    (tmp_path / "params.json").write_text("{}")
    monkeypatch.setattr(tsc, "ds_ctx", lambda *a: {"bindings": {"T02": [{"qid": "7", "k": 10}]}})

    def supervised(work, name, fpath, body, label=""):
        keys = [f"{part} 7 {turn}" for part in ("top", "count") for turn in ("first", "second")]
        core.write_json_atomic(fpath, {k: {"outcome": "out of memory", "tried": []} for k in keys})
        return 0

    monkeypatch.setattr(tsc.core, "qualify_supervised", supervised)
    a = types.SimpleNamespace(work=str(tmp_path), backend="sqlite", config="aligned", dataset="nq", questions=1)
    assert tsc.cmd_t02_apart(a) == 0
    assert "top 7: out of memory (first out of memory)" in capsys.readouterr().out


def test_a_load_that_stopped_before_it_began_keeps_the_store(tmp_path, monkeypatch, steps):  # noqa: F811
    store = tmp_path / "store"
    store.mkdir()
    (store / "load.json").write_text("{}")
    killed = tmp_path / "killed"
    monkeypatch.setattr(memory_peak, "oom_kill_count", lambda *a, **k: int(killed.exists()))

    def body():  # a failed input check, while another process of the same cgroup is killed for memory
        killed.write_text("x")
        return 1

    assert core.load_supervised(str(tmp_path), "e", str(store), "small", body) == 1
    assert (store / "load.json").exists() and core.load_over_cap(str(tmp_path), "e") is None


def _killed_child(tmp_path, monkeypatch):
    """A child that arms `q1` and is killed for memory; returns the body and the kernel's count."""
    fpath = str(tmp_path / "forms_e.json")
    killed = tmp_path / "killed"
    monkeypatch.setattr(memory_peak, "oom_kill_count", lambda *a, **k: int(killed.exists()))

    def body():
        if os.path.exists(fpath):
            return 0
        core.arm_query("q1", "f", None)
        killed.write_text("x")
        os.kill(os.getpid(), signal.SIGKILL)

    return fpath, body


def test_a_check_whose_own_process_is_killed_for_memory_files_the_query_and_goes_on(tmp_path, monkeypatch, steps):  # noqa: F811
    fpath, body = _killed_child(tmp_path, monkeypatch)
    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0
    assert read(fpath)["q1"]["outcome"] == "out of memory"


def test_the_table_check_files_a_query_that_killed_its_process_for_memory(tmp_path, monkeypatch, steps):  # noqa: F811
    killed = tmp_path / "killed"
    monkeypatch.setattr(memory_peak, "oom_kill_count", lambda *a, **k: int(killed.exists()))

    def script(n):
        if n == 9:
            killed.write_text("x")
            os.kill(os.getpid(), signal.SIGKILL)
        return []

    import table_cli

    forms = _qualify(tmp_path, monkeypatch, 5, script, want=table_cli.OVER_CAP_EXIT)
    assert forms["q09"]["outcome"] == "out of memory"


def test_the_graph_check_files_a_form_that_killed_its_process_for_memory(tmp_path, monkeypatch, steps):  # noqa: F811
    import graph_cli

    a = types.SimpleNamespace(work=str(tmp_path), backend="e", cap_s=60)
    seen = tmp_path / "seen"

    def child(a):
        if seen.exists():
            os._exit(0)
        seen.write_text("x")
        graph_cli._write_json(
            graph_cli._running_path(a), {"q": "q1", "form": "f", "tried": [], "start": 1e12, "before": {"cgroup": 0}}
        )
        os._exit(137)

    monkeypatch.setattr(graph_cli, "_qualify_child", child)
    monkeypatch.setattr(graph_cli, "_release_killed", lambda a: None)
    monkeypatch.setattr(memory_peak, "oom_kill_count", lambda *a, **k: 1)
    assert graph_cli._qualify_loop(a) == 0
    assert read(tmp_path / "qualify_partial_e.json")["q1"] == [{"form": "f", "status": "out of memory"}]


@pytest.mark.parametrize("hang", [True, False], ids=["the cap timer fires", "the query came back late"])
def test_the_table_check_at_its_cap_with_the_server_killed(tmp_path, monkeypatch, steps, hang):  # noqa: F811
    import time

    import table_cli

    monkeypatch.setattr(table_cli, "_remove_server_detached", lambda e: None)
    if not hang:
        monkeypatch.setattr(table_cli.CapTimer, "_fire", lambda self: None)

    def script(n):
        if n == 9:
            steps.server = True
            time.sleep(60 if hang else 0.4)
        return []

    monkeypatch.setattr(core, "CAP_GRACE_S", 30)  # the cap inside the child is the one that acts
    forms = _qualify(tmp_path, monkeypatch, 0.2, script, want=table_cli.OVER_CAP_EXIT, cname="c1")  # reopened
    assert forms["q09"]["outcome"] == "out of memory" and forms["q09"]["tried"][-1]["status"] == "out of memory"


@pytest.mark.parametrize("what", ["server", "own process"])
def test_a_kill_before_the_query_was_armed_does_not_name_it(tmp_path, monkeypatch, steps, what):  # noqa: F811
    import time

    fpath = str(tmp_path / "forms_e.json")
    steps.server = what == "server"  # killed earlier in this child, and Docker's flag stays up
    earlier = tmp_path / "earlier"  # a file: the supervisor and the child read the same count
    monkeypatch.setattr(memory_peak, "oom_kill_count", lambda *a, **k: int(earlier.exists()))

    def body():
        if os.path.exists(fpath):
            return 0
        if what == "own process":
            earlier.write_text("x")  # an earlier query's
        core.arm_query("q1", "f", SERVED, cap_s=0.2)
        time.sleep(60)

    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0
    assert read(fpath)["q1"]["outcome"] == "over cap"


def test_the_count_of_the_container_decides_when_it_can_be_read():
    old, new = {"kills": 1, "flag": True}, {"kills": 2, "flag": True}
    assert not memory_peak.killed_since(old, old)
    assert memory_peak.killed_since(old, new) and memory_peak.killed_since(None, new)
    assert memory_peak.killed_since(old, {"kills": None, "flag": True})  # it ran then and is stopped now
    assert not memory_peak.killed_since({"kills": None, "flag": True}, {"kills": None, "flag": True})


def _qualifiers():
    """{lane: a function that runs one query check against a server that dies for memory and raises at once}."""
    import cross_model_cells as cc
    import document_cells as dc
    import graph_cells as gc
    import key_value_cells as kc
    import text_search_cells as xc
    import time_series_cells as tc

    return {"document": dc, "graph": gc, "key value": kc, "cross model": cc, "text": xc, "time series": tc}


class Dies:
    """An engine whose every call kills its server for memory and raises, as a client does on a dropped connection."""

    cname = "c1"

    def __init__(self, state):
        self.state = state

    def __getattr__(self, name):
        def call(*a, **k):
            self.state.server = True
            raise ConnectionError("server closed the connection")

        return call


def _check(lane, mod, eng, monkeypatch):
    ok = lambda e: "error"  # noqa: E731
    if lane == "document":
        monkeypatch.setattr(mod, "forms_of", lambda *a: ["f", "g"])
        monkeypatch.setattr(mod, "call", lambda e, form, *a: e.run())
        return mod.qualify_cell(eng, mod.OLAP[0], {mod.OLAP[0]: [{}]}, {mod.OLAP[0]: [[]]}, None, None, ok)
    if lane == "time series":
        q = next(iter(mod.data.QUERIES))
        monkeypatch.setattr(mod, "forms_of", lambda *a: ["run", "g"])
        monkeypatch.setattr(mod, "call", lambda e, form, *a: e.run())
        return mod.qualify_query(eng, q, {q: [{}]}, {q: [[]]}, ok)
    q = "G01"
    monkeypatch.setattr(mod, "forms_of", lambda *a: ["run", "g"])
    monkeypatch.setattr(mod, "call", lambda e, form, *a: e.run())
    return mod.qualify_query(eng, q, {q: [{}, {}, {}]}, {q: [[], [], []]}, ok, 60)


@pytest.mark.parametrize("lane", ["document", "time series", "graph"])
def test_a_query_whose_server_died_for_memory_and_raised_is_out_of_memory(monkeypatch, steps, lane):  # noqa: F811
    got = _check(lane, _qualifiers()[lane], Dies(steps), monkeypatch)
    assert got["outcome"] == "out of memory" and got["tried"][0]["status"] == "out of memory"


def test_every_lane_names_a_raised_query_with_the_one_function():
    """The lanes whose check needs a whole dataset to call: their exception path is the same lines."""
    for lane, mod in _qualifiers().items():
        with open(mod.__file__) as f:
            text = f.read()
        assert 'stopped_outcome(fallback="error")' in text, lane
        assert '"status": "error", "error": err}' not in text, lane


def test_after_a_server_was_killed_the_check_goes_on_in_a_new_process(tmp_path, steps):  # noqa: F811
    fpath = str(tmp_path / "forms_e.json")

    def body():
        forms = read(fpath) if os.path.exists(fpath) else {}
        for q in ("q1", "q2"):
            if q in forms:
                continue
            forms[q] = {"outcome": "out of memory" if q == "q1" else "answered", "pid": os.getpid()}
            core.write_json_atomic(fpath, forms)
            core.reopen_after_kill(forms[q], SERVED)
        return 0

    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0
    assert read(fpath)["q1"]["pid"] != read(fpath)["q2"]["pid"]


def test_the_cross_model_trial_and_search_name_a_server_killed_for_memory(monkeypatch, steps):  # noqa: F811
    import cross_model_cells as cc
    import cross_model_effort as ceff

    class Eng(Dies):
        KIND = {cc.TRIAL: "one"}

        def effort_ladder(self):
            return [1]

        EFFORT_KNOB = "k"

        def set_effort(self, v):
            pass

        def close(self):
            pass

    params = {"CM10": {"trials": 1, "id0": 0}, "dim": 4, "CM01": [{}]}
    assert cc.qualify_trial(lambda: Eng(steps), params)["outcome"] == "out of memory"
    steps.server = False
    eng = Eng(steps)
    eng.__dict__["set_effort"] = lambda v: None
    assert ceff.choose(eng, "CM01", "search", params, {})["outcome"] == "out of memory"


@pytest.mark.parametrize("server", [False, True])
def test_a_vector_run_stopped_after_it_removed_its_killed_server(tmp_path, monkeypatch, server):
    import vector_lane.__main__ as vm
    from vector_lane import containers

    monkeypatch.setattr(containers, "_docker", lambda run, *a: (0, "", ""))  # no container is left
    monkeypatch.setattr(containers, "OOM_KILLED", set())
    slot_path = str(tmp_path / "cell.cap")
    with open(slot_path + ".partial", "w") as f:
        json.dump({"outcome": "answered"}, f)
    if server:
        with open(slot_path + ".oom", "w") as f:
            f.write("{}")
    a = types.SimpleNamespace(arm="pgvector", dataset="sift1m", rep=1, mode="x", out=None)
    seen = []
    monkeypatch.setattr(vm, "_append_over_cap", lambda a, row: seen.append(row) or 1)
    vm._record_killed(a, types.SimpleNamespace(overdue_entry=lambda g: (0, 300.0), child_pid=1), slot_path)
    assert seen[0].get("server_oom_killed", False) == server


def test_a_vector_build_finds_the_killed_container_of_an_owner_still_on_its_way_out(tmp_path, monkeypatch, steps):  # noqa: F811
    import time

    from vector_lane import containers, limits

    def docker(run, *args):
        if args[0] == "ps":
            if not (tmp_path / "up").exists():
                return 0, "", ""
            return 0, f"c1\t{(tmp_path / 'up').read_text()}\t1\n", ""
        return 0, "true\n", ""

    monkeypatch.setattr(containers, "_docker", docker)
    monkeypatch.setattr(containers, "owner_alive", lambda pid, start: True)  # not yet reaped
    monkeypatch.setattr(containers, "group_of", lambda pid: pid, raising=False)  # it leads the build's group here

    def body():
        (tmp_path / "up").write_text(str(os.getpid()))
        time.sleep(60)

    spec = types.SimpleNamespace(id="sift1m", size="small")
    assert limits.build_supervised(str(tmp_path), "e", str(tmp_path / "store"), spec, body) == 0
    assert limits.over_cap_record(str(tmp_path), "e")["outcome"] == "out of memory"


def test_the_build_message_names_what_is_on_file(tmp_path, monkeypatch, capsys):
    import vector_lane.__main__ as vm

    monkeypatch.setattr(vm.limits, "over_cap_record", lambda w, n: {"outcome": "out of memory", "error": "x"})
    monkeypatch.setattr(vm.limits, "over_cap_error", lambda w, n: "x")
    monkeypatch.setattr(vm.containers, "install_term_handlers", lambda: None)
    monkeypatch.setattr(vm.containers, "sweep_dead_owners", lambda: [])
    monkeypatch.setattr(vm.cellmod.store, "read_meta", lambda d: None)
    monkeypatch.setattr(vm.engines.ENGINES["pgvector"], "COPY_KIND", "store")
    a = types.SimpleNamespace(
        one=False, arm="pgvector", dataset="sift1m", store_root=str(tmp_path), data_root=str(tmp_path),
        workdir=str(tmp_path), cpus=None, mem_gib=8, heap=None, arcadedb="", schedule=str(tmp_path / "s.json"), out_dir=str(tmp_path),
    )  # fmt: skip
    (tmp_path / "s.json").write_text(json.dumps({"cells": ["pgvector/sift1m"]}))
    vm.cmd_build(a)
    assert "build out of memory" in capsys.readouterr().out
