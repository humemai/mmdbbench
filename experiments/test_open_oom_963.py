"""A database that runs out of memory while `qualify` opens its loaded store (mmdbbench#963): that is its result, and the step goes on. One test per path that
opens a store: the lanes with `qualify_supervised` (document), the table lane, the graph lane, the hybrid store of the text lane, and `t02-apart`. No engine,
no docker: the "kernel" is a kill count in a file."""

import gzip
import json
import os
import signal
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in ("", "table_lanes", "document_lanes", "graph_lanes", "text_search_lane"):
    sys.path.insert(0, os.path.join(HERE, _d))

import memory_peak  # noqa: E402
import table_core as core  # noqa: E402
from test_calibration_censored_794 import steps  # noqa: E402, F401


class Eng:
    """A store that opens `ok` times; after that its process is killed for memory in `open`."""

    cname = None
    klass = "embedded"

    def __init__(self, killed, ok=0):
        self.killed, self.ok = killed, ok

    def open(self, *a):
        if self.ok:
            self.ok -= 1
            return
        self.killed.write_text("x")
        os.kill(os.getpid(), signal.SIGKILL)

    def close(self):
        pass

    def settings_ok(self):
        return True, []

    def has_vectors(self):
        return True


@pytest.fixture
def killed(tmp_path, monkeypatch):
    path = tmp_path / "killed"
    monkeypatch.setattr(memory_peak, "oom_kill_count", lambda *a, **k: int(path.exists()))
    (tmp_path / "params.json").write_text("{}")
    with gzip.open(tmp_path / "golden.json.gz", "wt") as f:
        f.write("{}")
    return path


def args(tmp_path, **more):
    return types.SimpleNamespace(work=str(tmp_path), data_root=str(tmp_path), profile="micro", backend="e", **more)


def assert_on_file(tmp_path, name="e"):
    """The record is what the study cells read: a query with no form is `out of memory` for the open, one that an earlier run answered stays."""
    form = core.over_cap_form(str(tmp_path), name)
    assert form["outcome"] == "out of memory" and form["load_over_cap"]
    assert form["error"] == "the database ran out of memory while qualify opened its loaded store"
    assert core.over_cap_form(str(tmp_path), name, {"form": "f"}) is None
    assert "while qualify opened" in core.over_cap_notes(str(tmp_path))[1]


def test_a_lane_check_records_a_store_that_killed_its_process(tmp_path, monkeypatch, killed):
    import document_cli

    monkeypatch.setattr(document_cli.data, "files_of", lambda *a: [])
    monkeypatch.setattr(document_cli, "make_engine", lambda *a, **k: Eng(killed))
    assert document_cli.cmd_qualify(args(tmp_path)) == 0
    assert_on_file(tmp_path)
    assert not list(tmp_path.glob("*.opening"))


def test_the_table_check_records_a_store_that_killed_its_process(tmp_path, monkeypatch, killed):
    import table_cli

    monkeypatch.setattr(table_cli, "manifest_for", lambda a: ({}, None))
    monkeypatch.setattr(table_cli, "make_engine", lambda *a, **k: Eng(killed))
    monkeypatch.setattr(table_cli.tpch, "load_queries", lambda d: {})
    assert table_cli.cmd_qualify(args(tmp_path)) == 0
    assert_on_file(tmp_path)


def test_the_graph_check_records_a_store_that_killed_its_process(tmp_path, monkeypatch, killed):
    import graph_cli

    monkeypatch.setattr(graph_cli, "make_engine", lambda *a, **k: Eng(killed))
    assert graph_cli.cmd_qualify(args(tmp_path, cap_s=60)) == 0
    assert_on_file(tmp_path)


def text_args(tmp_path, monkeypatch, eng):
    import text_search_cli as tsc

    monkeypatch.setattr(
        tsc, "ds_ctx", lambda *a: {"classes": ["T08"], "bindings": {"T02": [{"qid": "7", "k": 10}]}, "expected": {}}
    )
    monkeypatch.setattr(tsc.data, "classes_of", lambda *a: ["T08"])
    monkeypatch.setattr(tsc.tc, "write_classes", lambda b: [])
    monkeypatch.setattr(tsc, "make_engine", lambda *a, **k: eng)
    monkeypatch.setattr(tsc.ENGINES["sqlite"], "unavailable_reason", classmethod(lambda cls: None))
    a = args(tmp_path, config="aligned", dataset="nq", questions=1)
    a.backend = "sqlite"
    return tsc, a


def test_the_text_check_records_a_hybrid_store_that_killed_its_process(tmp_path, monkeypatch, killed):
    tsc, a = text_args(tmp_path, monkeypatch, Eng(killed, ok=1))  # the plain store opens, the hybrid one does not
    vstore = tsc.store_of(a.work, "nq", "sqlite", "aligned", True)
    os.makedirs(vstore)
    open(os.path.join(vstore, "load.json"), "w").close()
    assert tsc.cmd_qualify(a) == 0
    assert_on_file(tmp_path, "sqlite.aligned.nq.vec")
    assert core.load_over_cap(a.work, "sqlite.aligned.nq") is None


def test_the_t02_timing_keeps_a_store_that_did_not_open_in_its_own_file(tmp_path, monkeypatch, killed, capsys):
    tsc, a = text_args(tmp_path, monkeypatch, Eng(killed))
    assert tsc.cmd_t02_apart(a) == 0
    done = json.loads((tmp_path / "t02_apart.sqlite.aligned.nq.json").read_text())
    assert done["open"]["outcome"] == "out of memory"
    assert "out of memory, the database ran out of memory" in capsys.readouterr().out
    assert not list(tmp_path.glob("load_over_cap_*"))


@pytest.mark.parametrize("oom", [True, False], ids=["killed for memory", "failed otherwise"])
def test_an_open_that_raises_is_the_result_only_when_the_server_was_killed_for_memory(
    tmp_path,
    monkeypatch,
    steps,  # noqa: F811
    oom,
):
    import document_cli

    class Served(Eng):
        def open(self, *a):
            self.cname, steps.server = "c1", oom
            raise ConnectionError("the server is gone")

    (tmp_path / "params.json").write_text("{}")
    with gzip.open(tmp_path / "golden.json.gz", "wt") as f:
        f.write("{}")
    monkeypatch.setattr(document_cli.data, "files_of", lambda *a: [])
    monkeypatch.setattr(document_cli, "make_engine", lambda *a, **k: Served(None))
    rc = document_cli.cmd_qualify(args(tmp_path))
    assert (rc == 0) == oom
    assert (core.load_over_cap(str(tmp_path), "e") is not None) == oom


def test_the_record_of_an_earlier_check_does_not_stop_the_next_one(tmp_path):
    core.write_json_atomic(core.load_over_cap_path(str(tmp_path), "e"), {"name": "e", "step": "qualify"})
    assert core.load_over_cap_for_qualify(str(tmp_path), "e") is None and core.load_over_cap(str(tmp_path), "e") is None
    core.write_json_atomic(core.load_over_cap_path(str(tmp_path), "e"), {"name": "e"})  # a load over its limit stays
    assert core.load_over_cap_for_qualify(str(tmp_path), "e") == {"name": "e"}


def test_the_record_of_a_check_leaves_the_table_oltp_cells_and_the_solo_rows(tmp_path):
    rec = {"name": "e", "step": "qualify", "outcome": "out of memory", "error": "x", "cap_s": None, "scale": None}
    core.write_json_atomic(core.load_over_cap_path(str(tmp_path), "e"), rec)
    cells = [({"backend": "e", "lane": lane}, {}) for lane in ("table_oltp", "table_olap", "graph_oltp")]
    got = [f.get("outcome") for _, f in core.with_load_over_cap(str(tmp_path), cells)]
    assert got == [None, "out of memory", "out of memory"]
    assert core.without_over_cap_loads(str(tmp_path), [{"backend": "e"}]) == [{"backend": "e"}]
    notes = core.over_cap_notes(str(tmp_path))[1]
    assert "Stores with no finished check" in notes and "Loads over" not in notes


def test_a_process_killed_in_the_open_leaves_the_name_of_its_server_to_be_removed(tmp_path, monkeypatch, killed):
    removed = []
    monkeypatch.setattr(core, "remove_server_detached", lambda eng: removed.append((eng.cname, eng.run_vol)))

    class Served(Eng):
        def open(self, *a):
            self.cname, self.run_vol = "c1", "v1"
            time.sleep(1)
            super().open()

    eng = Served(killed)
    monkeypatch.setattr(memory_peak, "container_oom_state", lambda n: {"kills": 0, "flag": False})

    def body():
        core.open_loaded(eng, eng.open, str(tmp_path), "e")

    assert core.qualify_supervised(str(tmp_path), "e", str(tmp_path / "forms_e.json"), body) == 0
    assert removed == [("c1", "v1")]


def test_an_open_that_raises_closes_the_engine(tmp_path):
    closed = []

    class Broken(Eng):
        def open(self, *a):
            raise ConnectionError("never ready")

        def close(self):
            closed.append(True)

    eng = Broken(None)
    with pytest.raises(ConnectionError):
        core.open_loaded(eng, eng.open, str(tmp_path), "e")
    assert closed == [True]
