"""Every step that starts a database has a limit enforced from outside, the untimed preparation included (mmdbbench#174): every start of a check has the step limit of
its size, and a check that goes on losing nothing ends with a record when a start puts no new query on file."""

import argparse
import ctypes
import importlib
import json
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for d in (
    "table_lanes",
    "document_lanes",
    "graph_lanes",
    "key_value_lane",
    "text_search_lane",
    "time_series_lane",
    "cross_model_lane",
    "lifecycle_lane",
    "",
):
    sys.path.insert(0, os.path.join(HERE, d) if d else HERE)

import table_core as core  # noqa: E402

libc = ctypes.PyDLL(None)  # a call through PyDLL keeps the interpreter lock for its whole duration


def hang():
    libc.sleep(60)


def limit_of(monkeypatch, seconds):
    monkeypatch.delenv(core.CELL_LIMIT_ENV, raising=False)
    monkeypatch.setattr(core, "CAP_GRACE_S", 0.2)
    monkeypatch.setattr(core, "LOAD_CAP_S_BY_SIZE", {"small": seconds, "large": 4 * seconds})


class Eng:
    klass = "served"
    cname = run_vol = None

    def open(self, *a):
        self.cname, self.run_vol = "c1", "v1"
        time.sleep(0.5)  # long enough for the mark to name the server
        hang()

    def close(self):
        pass


def removed_servers(monkeypatch):
    removed = []
    monkeypatch.setattr(core, "remove_server_detached", lambda eng: removed.append((eng.cname, eng.run_vol)))
    monkeypatch.setattr(core.memory_peak, "container_oom_state", lambda n: {"kills": 0, "flag": False})
    return removed


def assert_stopped(work, name="e", limit=1):
    rec = core.load_over_cap(str(work), name)
    assert rec["step"] == "qualify" and rec["outcome"] == "over cap" and rec["cap_s"] == limit
    form = core.over_cap_form(str(work), name)
    assert form["outcome"] == "over cap" and form["load_over_cap"]
    assert core.over_cap_form(str(work), name, {"form": "f"}) is None  # what has an answer keeps it
    assert not list(work.glob("*.cap*")) and not list(work.glob("*.opening"))


def starts(work):
    return len((work / "starts").read_text().split())


def answering(work, queries, each_s=0.0, then=None):
    """A check's child: the queries that are not on file, one after another, then `then()`."""
    fpath = str(work / "forms_e.json")

    def body():
        with open(work / "starts", "a") as f:
            f.write("x\n")
        forms = json.load(open(fpath)) if os.path.exists(fpath) else {}
        for q in queries:
            if q in forms:
                continue
            time.sleep(each_s)
            forms[q] = {"outcome": "answered", "form": "f", "tried": []}
            core.write_json_atomic(fpath, forms)
        if then:
            then()
        return 0

    return fpath, body


def test_a_check_whose_open_hangs_ends_at_the_step_limit_with_the_record(tmp_path, monkeypatch):
    limit_of(monkeypatch, 1)
    removed = removed_servers(monkeypatch)
    eng = Eng()

    def body():
        core.open_loaded(eng, eng.open, str(tmp_path), "e")

    t = time.monotonic()
    assert core.qualify_supervised(str(tmp_path), "e", str(tmp_path / "forms_e.json"), body) == 0
    assert time.monotonic() - t < 20 and removed == [("c1", "v1")]
    assert_stopped(tmp_path)


def test_the_step_limit_follows_the_size(tmp_path, monkeypatch):
    limit_of(monkeypatch, 0.5)
    removed_servers(monkeypatch)
    assert core.qualify_supervised(str(tmp_path), "e", str(tmp_path / "f.json"), hang, scale="tpch_large") == 0
    assert_stopped(tmp_path, limit=2.0)


def test_a_check_that_puts_queries_on_file_restarts_and_loses_no_answer(tmp_path, monkeypatch):
    limit_of(monkeypatch, 1.5)
    removed_servers(monkeypatch)
    queries = ["q1", "q2", "q3", "q4", "q5"]
    fpath, body = answering(tmp_path, queries, each_s=0.6)
    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0
    assert sorted(json.load(open(fpath))) == queries and starts(tmp_path) >= 2
    assert core.load_over_cap(str(tmp_path), "e") is None


def test_a_hang_between_two_queries_stops_after_a_start_with_no_new_query(tmp_path, monkeypatch):
    limit_of(monkeypatch, 1)
    removed_servers(monkeypatch)
    fpath, body = answering(tmp_path, ["q1"], then=hang)
    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0
    assert starts(tmp_path) == 2 and json.load(open(fpath))["q1"]["outcome"] == "answered"
    assert_stopped(tmp_path)


def test_a_note_in_the_forms_file_is_not_a_query(tmp_path, monkeypatch):
    core.write_json_atomic(str(tmp_path / "f.json"), {"_split_sha256": {"sha256": "x"}, "q1": {}})
    assert core.queries_on_file(str(tmp_path / "f.json")) == {"q1": {}}
    assert core.queries_on_file(str(tmp_path / "none.json")) == {}


def test_the_table_check_asks_the_kit_for_a_new_process_and_then_stops(tmp_path, monkeypatch):
    import table_cli

    limit_of(monkeypatch, 1)
    removed_servers(monkeypatch)
    fpath, body = answering(tmp_path, ["q1"], then=hang)
    monkeypatch.setattr(table_cli, "manifest_for", lambda a: ({}, None))
    monkeypatch.setattr(table_cli, "_qualify_once", lambda a: body())
    a = argparse.Namespace(work=str(tmp_path), backend="e")
    assert table_cli.cmd_qualify(a) == core.OVER_CAP_EXIT and core.load_over_cap(str(tmp_path), "e") is None
    assert table_cli.cmd_qualify(a) == 0
    assert_stopped(tmp_path)


def graph_args(work):
    return argparse.Namespace(work=str(work), data_root=str(work), backend="e", profile="micro", cap_s=60)


def test_the_graph_check_whose_open_hangs_ends_at_the_step_limit(tmp_path, monkeypatch):
    import graph_cli

    limit_of(monkeypatch, 1)
    removed = removed_servers(monkeypatch)

    def child(a):
        eng = Eng()
        core.open_loaded(eng, eng.open, a.work, a.backend, mark=graph_cli._opening_path(a))

    monkeypatch.setattr(graph_cli, "_qualify_child", child)
    assert graph_cli.cmd_qualify(graph_args(tmp_path)) == 0
    assert removed[0] == ("c1", "v1")
    assert_stopped(tmp_path)


def test_the_graph_check_goes_on_while_it_puts_queries_on_file(tmp_path, monkeypatch):
    import graph_cli

    limit_of(monkeypatch, 1.5)
    removed_servers(monkeypatch)
    queries = ["q1", "q2", "q3", "q4"]
    fpath, body = answering(tmp_path, queries, each_s=0.6, then=lambda: os._exit(0))
    monkeypatch.setattr(graph_cli, "_qualify_child", lambda a: body())
    assert graph_cli.cmd_qualify(graph_args(tmp_path)) == 0
    assert sorted(json.load(open(fpath))) == queries and starts(tmp_path) >= 2
    assert core.load_over_cap(str(tmp_path), "e") is None


def test_an_untimed_step_past_its_limit_is_reported_by_the_adapter_job(tmp_path, monkeypatch):
    import adapter_ci

    limit_of(monkeypatch, 1)
    removed_servers(monkeypatch)
    assert core.check_supervised(str(tmp_path), "readback", "sqlite.strict", None, hang) == 0
    assert adapter_ci.steps_over_limit(str(tmp_path), "sqlite") == [
        "the readback check passed the cap of 1 s; the run was stopped"
    ]
    assert adapter_ci.steps_over_limit(str(tmp_path), "duckdb") == []


def test_a_server_that_hangs_before_the_first_query_is_removed_with_its_own_copy(tmp_path, monkeypatch):
    limit_of(monkeypatch, 1)
    removed = removed_servers(monkeypatch)

    class Opens(Eng):
        volume, own_volume = None, False

        def open(self, *a):
            self.cname, self.volume, self.own_volume = "c1", "copy1", True

    def body():
        eng = Opens()
        core.open_loaded(eng, eng.open, str(tmp_path), "e")
        hang()  # the settings check, say

    assert core.qualify_supervised(str(tmp_path), "e", str(tmp_path / "forms_e.json"), body) == 0
    assert removed == [("c1", "copy1")]


def test_the_adapter_job_reports_a_check_that_stopped_partway(tmp_path, monkeypatch):
    import adapter_ci

    limit_of(monkeypatch, 1)
    removed_servers(monkeypatch)
    fpath, body = answering(tmp_path, ["q1"], then=hang)
    core.qualify_supervised(str(tmp_path), "e", fpath, body)
    assert adapter_ci.steps_over_limit(str(tmp_path), "e") == [
        "qualify passed the limit of 1 s with no new query on file; the run was stopped"
    ]


# ---------------------------------------------------------------- every command of every lane
# Each command of a lane CLI is in one of these lists. A new command fails the test until it is in one, and a command in LIMITED fails unless it hands its work to a
# supervisor before it does anything with a database.
LIMITED = {  # its own limit, enforced from outside
    "table_cli": {"load", "qualify", "readback", "txncheck", "durability"},
    "document_cli": {"load", "qualify", "capabilities", "readback", "durability"},
    "graph_cli": {"load", "readback"},  # `qualify` has its own loop, tested above
    "key_value_cli": {"load", "integrity", "qualify", "readback", "sync-check"},
    "text_search_cli": {"load", "qualify", "sample-check", "t02-apart", "capabilities", "durability", "readback"},
    "time_series_cli": {"load", "qualify"},
    "cross_model_cli": {"load", "qualify"},
    "lifecycle_cli": {"cell"},
    "vector_lane.__main__": {"cell", "build"},
}
ELSEWHERE = {
    "run-one",  # the driver's cell limit (test_cell_limit_every_lane.py), and the check of a TPC-C cell has its own
    "check-one",
    "solo",
    "parallel",
    "run-plan",
    "sync-child",  # inside `sync-check`
    "smoke",  # the test harness of a lane, which calls the steps itself
}
NO_DATABASE = {
    "check-data",
    "prepare",
    "plan",
    "analyze",
    "verdict",
    "generate",
    "make-inputs",
    "make-synth",
    "make-ldbc",
    "make-lsqb",
    "make-snb",
    "make-snb-bi",
    "make-smoke-data",
    "standin-data",
    "shape-check",
    "print-queries",
    "options",
    "join-report",
    "engines",
    "kill-classes",
    "series",
}
OWN_LOOP = {("graph_cli", "qualify")}


class Limited(Exception):
    pass


def commands(module):
    parser = importlib.import_module(module).parser()
    (sub,) = [x for x in parser._actions if isinstance(x, argparse._SubParsersAction)]
    return {name: p.get_default("f") for name, p in sub.choices.items()}


@pytest.mark.parametrize("module", sorted(LIMITED))
def test_every_command_is_listed(module):
    found = set(commands(module))
    own = {c for m, c in OWN_LOOP if m == module}
    assert found - LIMITED[module] - ELSEWHERE - NO_DATABASE - own == set()
    assert LIMITED[module] <= found


@pytest.mark.parametrize("module,command", sorted((m, c) for m, cs in LIMITED.items() for c in cs))
def test_a_command_that_starts_a_database_hands_it_to_a_supervisor(tmp_path, monkeypatch, module, command):
    lane = importlib.import_module(module)
    f = commands(module)[command]

    def supervisor(*a, **k):
        raise Limited

    for name in ("run_supervised", "qualify_supervised", "check_supervised", "load_supervised"):
        monkeypatch.setattr(core, name, supervisor)
    store = tmp_path / "store" / "sqlite"  # what the key-value commands ask for before they start
    store.mkdir(parents=True)
    (store / "load.json").write_text("{}")
    (tmp_path / "params.json").write_text("{}")
    if module == "graph_cli":
        monkeypatch.setattr(lane, "scale_of", lambda a: "ldbc_small")
    if module in ("text_search_cli", "cross_model_cli"):
        monkeypatch.setattr(lane, "drop_old_forms", lambda a: None)
    if module == "text_search_cli":
        monkeypatch.setattr(lane, "ds_ctx", lambda *a: {"bindings": {"T02": [{"qid": "1", "k": 10}]}})
    cell = {"backend": "sqlite", "scale": "small", "workload": "growth", "durability_class": "bounded"}
    a = argparse.Namespace(
        work=str(tmp_path),
        workdir=str(tmp_path),
        data_root=str(tmp_path),
        backend="sqlite",
        dataset="nq",
        config="aligned",
        only_class="",
        durability="bounded",
        cpus="0",
        commits=1,
        mem_gb=1,
        manifest=None,
        profile="micro",
        cell_json=json.dumps(cell),
        questions=1,
        store_root=None,
        vectors=False,
        tpcc=0,
    )
    if (module, command) == ("vector_lane.__main__", "build"):
        monkeypatch.setattr(lane.limits.core, "load_supervised", supervisor)
        monkeypatch.setattr(lane.containers, "install_term_handlers", lambda: None)
        a = lane.parser().parse_args(
            [
                "build",
                "--schedule",
                str(tmp_path / "s.json"),
                "--store-root",
                str(tmp_path),
                "--data-root",
                str(tmp_path),
                "--workdir",
                str(tmp_path),
            ]
        )
        (tmp_path / "s.json").write_text(json.dumps({"cells": ["sqlite_vec1/sift1m"]}))
    if module == "vector_lane.__main__":
        monkeypatch.setattr(lane.containers, "install_term_handlers", lambda: None)
        monkeypatch.setattr(lane.containers, "sweep_dead_owners", lambda: None)
        a.arm, a.rep, a.mode = "sqlite_vec1", 1, "solo"
    with pytest.raises(Limited):
        f(a)
