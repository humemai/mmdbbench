"""The graph lanes kit (experiments/graph_lanes): cells against the design page, the stand-in and its manifest, the oracle on a graph small enough to count by
hand, the SQL reference engines end to end (SQLite here, DuckDB in the adapter smoke), the registry of analytics options against the registration file, the
registration in the adapter smoke, and the shared passes reused from the table lanes.

No docker, no JVM, no DuckDB and no server here.
"""

import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
GL = os.path.join(HERE, "graph_lanes")
TL = os.path.join(HERE, "table_lanes")
for p_ in (GL, TL, HERE):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

import adapter_ci  # noqa: E402
import bounded_class as bc  # noqa: E402
import graph_cells as gc  # noqa: E402
import graph_cli  # noqa: E402
import graph_data as data  # noqa: E402
import graph_engine_bolt as bolt  # noqa: E402
import graph_engines as ge  # noqa: E402
import graph_options as options  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

DESIGN = open(os.path.join(HERE, "..", "docs", "next-design.md"), encoding="utf-8").read()
PREREG = open(os.path.join(GL, "PREREG-graph-lanes.md"), encoding="utf-8").read()
ROSTER_NAMES = {
    "ArangoDB": ["arangodb"],
    "ArcadeDB": ["arcadedb_embedded", "arcadedb_server", "arcadedb_embedded_native", "arcadedb_server_native"],
    "DuckDB with DuckPGQ": ["duckdb_duckpgq"],
    "LadybugDB": ["ladybugdb"],
    "Memgraph": ["memgraph"],
    "MongoDB": ["mongodb"],
    "Neo4j": ["neo4j"],
    "PostgreSQL with AGE": ["postgresql_age"],
    "SurrealDB": ["surrealdb_embedded", "surrealdb_server"],
    "HumemDB": ["humemdb"],
}


@pytest.fixture
def lanes():
    """The graph lanes' settings for one test, then the table lanes' again (the module state is shared with test_table_lanes.py)."""
    old = (core.HARNESS, list(core.LANES), list(core.OLTP_LANES), driver.CLI)
    graph_cli.setup()
    yield
    core.HARNESS = old[0]
    core.use_lanes(old[1], old[2])
    driver.CLI = old[3]


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = str(tmp_path_factory.mktemp("graphroot"))
    data.generate(r, "smoke")
    return r


@pytest.fixture(scope="module")
def prepared(root):
    params, golden = data.draw_params(data.read_tables(root), "smoke")
    man = json.load(open(os.path.join(root, "inputs.json")))
    params.update({"profile": "smoke", "tables": man["tables"], "generator": man["generator"]})
    return params, golden


# ---------------------------------------------------------------- the cells are the design page's


def test_roster_of_the_design_is_the_roster_of_the_kit():
    row = [ln for ln in DESIGN.splitlines() if ln.startswith("| Graph OLTP and OLAP |")][0]
    named = [x.strip() for x in row.split("|")[2].split(",")]
    wanted = [re.sub(r" \(embedded and server\)", "", x) for x in named]
    assert set(wanted) == set(ROSTER_NAMES), wanted
    keys = {k for ks in ROSTER_NAMES.values() for k in ks}
    dropped = {
        "memgraph",
        "duckdb_duckpgq",
        "postgresql_age",
    }  # still named on the design page (published text), no longer in the kit (#803)
    assert keys - dropped == set(ge.STUBS) | {
        "neo4j",
        "arangodb",
        "ladybugdb",
        "arcadedb_embedded",
        "arcadedb_server",
        "arcadedb_embedded_native",
        "arcadedb_server_native",
        "surrealdb_embedded",
        "surrealdb_server",
        "mongodb",
        "humemdb",
    }  # every engine of the roster has a class, real or a stub
    assert set(ge.ENGINES) == {
        "sqlite",
        "humemdb",
        "humemdb_server",
        "neo4j",
        "arangodb",
        "ladybugdb",
        "arcadedb_embedded",
        "arcadedb_server",
        "arcadedb_embedded_native",
        "arcadedb_server_native",
        "arcadedb_embedded_nogav",
        "arcadedb_server_nogav",
        "arcadedb_embedded_native_nogav",
        "arcadedb_server_native_nogav",
        "surrealdb_embedded",
        "surrealdb_server",
        "mongodb",
    } and not (set(ge.ENGINES) & set(ge.STUBS))


def test_the_cells_are_in_the_graph_section_and_ids_are_sequential():
    assert gc.QUERIES == [f"G{i:02d}" for i in range(1, 10)]
    section = DESIGN.split("### 3.5 Graph lanes")[1].split("### 3.6")[0]
    for c in gc.CELLS:
        for suite_id in re.findall(r"\b(?:IS|IC|BI|Q)\d+\b", c[4]):
            assert suite_id[:2] in ("IS", "IC", "BI", "Q1") or suite_id in section
    assert {c[1] for c in gc.CELLS} == {gc.LANE_OLTP, gc.LANE_OLAP} and gc.OLTP + gc.OLAP == gc.QUERIES
    assert not any("LDBC benchmark" in c[3] for c in gc.CELLS)
    assert "This is not an LDBC Benchmark" in PREREG


def test_cell_list_is_unique_and_the_reads_have_no_class():
    cells = gc.cell_list(["sqlite", "duckdb"], "snb_small")
    # nine reads per engine, each also at 1, 2, and 4 clients (#1065), and the write cells of SQLite (five, and its check cell); `duckdb` is not registered
    # here, so it has the reads alone
    assert len({core.cell_id(c) for c in cells}) == len(cells) == 78
    reads = [c for c in cells if not gc.is_write(c)]
    assert len(reads) == 72 and {c["durability_class"] for c in reads} == {bc.NO_CLASS}
    assert [c["workload"] for c in reads[:4]] == ["G01", "G01.1clients", "G01.2clients", "G01.4clients"]
    assert core.cell_id(cells[0]) == "sqlite/graph_oltp/snb_small/G01@-"


# ---------------------------------------------------------------- the stand-in and its manifest


def test_standin_manifest_and_determinism(tmp_path, root):
    man = json.load(open(os.path.join(root, "inputs.json")))
    assert man["generator"]["kind"] == "standin" and not core.verify_inputs(root, man)
    assert (
        sorted(man["tables"]) == sorted(data.TABLES)
        and man["tables"]["person"]["rows"] == data.PROFILES["smoke"]["persons"]
    )
    again = str(tmp_path / "again")
    assert data.generate(again, "smoke") == man
    t = data.read_tables(root)
    knows = {(a, b) for a, b, _ in t["knows"]}
    assert all((b, a) in knows for a, b in knows) and not any(
        a == b for a, b in knows
    )  # both directions in the file, no self loop
    bad = dict(man, files={k: dict(v, bytes=v["bytes"] + 1) for k, v in man["files"].items()})
    assert core.verify_inputs(root, bad)


def test_oracle_on_a_graph_counted_by_hand():
    # persons 1-2-3 form a triangle, 4 hangs off 3, 5 is alone; persons 1 and 4 are called Ada
    person = [(1, "Ada", 0), (2, "Bao", 0), (3, "Chen", 1), (4, "Ada", 1), (5, "Eli", 1)]
    pairs = [(1, 2, 10), (2, 3, 20), (1, 3, 30), (3, 4, 40)]
    knows = [(a, b, s) for a, b, s in pairs] + [(b, a, s) for a, b, s in pairs]
    tables = {
        "person": person,
        "knows": knows,
        "message": [(1, 1), (2, 1), (3, 4)],
        "tag": [(1,), (2,), (3,)],
        "has_tag": [(1, 1), (1, 2), (2, 1), (2, 2), (3, 3)],
    }
    g = data.Graph(tables)
    assert g.friends_of(3) == [(4, 40), (1, 30), (2, 20)]
    assert g.friends_within_3_named(1, "Ada") == [(4, 2)]
    assert g.shortest_path_length(1, 4) == [(2,)] and g.shortest_path_length(1, 5) == [(-1,)]
    assert g.reachable_within_4(1) == [(3,)]
    assert g.friend_message_counts(3) == [(1, 2), (4, 1), (2, 0)]
    assert g.triangle_count() == [(1,)]
    assert g.two_hop_paths() == [
        (2 * 1 + 2 * 1 + 3 * 2 + 1 * 0,)
    ]  # per middle person: its degree times its degree less one
    assert g.tag_cooccurrence_top() == [(1, 2, 2)]
    assert g.messages_per_city() == [(0, 2, 2), (1, 3, 1)]


def test_two_hop_paths_by_hand():
    # a-b-c path graph: the paths a-b-c and c-b-a, none that returns to its start
    tables = {
        "person": [(1, "A", 0), (2, "B", 0), (3, "C", 0)],
        "knows": [(1, 2, 1), (2, 1, 1), (2, 3, 1), (3, 2, 1)],
        "message": [],
        "tag": [],
        "has_tag": [],
    }
    assert data.Graph(tables).two_hop_paths() == [(2,)]


# ---------------------------------------------------------------- the SQL reference engine, end to end


def args(root, work, **kw):
    import argparse

    return argparse.Namespace(data_root=root, work=work, cpus="0-1", mem_gb=1, profile="smoke", backend="sqlite", **kw)


def test_sqlite_answers_every_cell_equal_to_the_oracle(root, tmp_path, lanes):
    work = str(tmp_path / "study")
    a = args(root, work)
    assert graph_cli.cmd_prepare(a) == 0 and graph_cli.cmd_load(a) == 0 and graph_cli.cmd_qualify(a) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert sorted(forms) == gc.ALL and all(
        f["outcome"] == "answered" and f["form"] == ("write" if q in gc.WRITES else "sql") for q, f in forms.items()
    )


def test_a_wrong_answer_is_wrong_not_a_fast_time(root, prepared, tmp_path, lanes):
    work = str(tmp_path / "study")
    a = args(root, work)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    params, golden = prepared
    eng = graph_cli.make_engine("sqlite", a)
    eng.open(os.path.join(work, "store", "sqlite"), str(tmp_path / "run"), False)
    bad = {q: [list(map(list, r)) for r in v] for q, v in golden.items()}
    bad["G07"][0][0][0] += 1
    f = gc.qualify_query(eng, "G07", params, bad, graph_cli.classify(eng))
    eng.close()
    assert f["outcome"] == "wrong" and f["tried"][0]["status"] == "wrong"


@pytest.mark.parametrize("qid, clients", [("G01", 4), ("G07", 2)])
def test_a_read_with_several_clients_checks_every_answer(root, prepared, tmp_path, lanes, qid, clients):
    work = str(tmp_path / "study")
    a = args(root, work)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    params, golden = prepared
    eng = graph_cli.make_engine("sqlite", a)
    eng.open(os.path.join(work, "store", "sqlite"), str(tmp_path / "run"), False)
    cell = {"backend": "sqlite", "lane": gc.BY_ID[qid]["lane"], "scale": "snb_smoke", "durability_class": bc.NO_CLASS}
    cell["workload"] = f"{qid}.{clients}clients"
    try:
        row = gc.run_query(eng, cell, "sql", params, golden, {}, None)
        assert row["answer_ok"] and row["clients"] == clients and row["client_mode"] == "processes"
        assert (
            row["bindings"] == len(params[qid]) == row["bindings_checked"] and row["ops"] > 0 and row["ops_per_s"] > 0
        )
        bad = {q: [list(map(list, r)) for r in v] for q, v in golden.items()}
        bad[qid][-1] = [[-7]]
        row = gc.run_query(eng, cell, "sql", params, bad, {}, None)
        assert not row["answer_ok"] and "differ" in row["answer_note"]
    finally:
        eng.close()


def test_a_client_of_a_suite_cell_imports_the_module_of_its_class():
    assert [gc.engine_module(s) for s in ("lsqb_small", "snbiv1_small", "snb_small")] == [
        "graph_lsqb",
        "graph_snb",
        "graph_engines",
    ]


def test_a_form_the_engine_lacks_cannot_express(root, prepared, tmp_path, lanes):
    work = str(tmp_path / "study")
    a = args(root, work)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    params, golden = prepared
    eng = graph_cli.make_engine("sqlite", a)
    eng.open(os.path.join(work, "store", "sqlite"), str(tmp_path / "run"), False)
    eng.FORMS = {"G01": ["native_graph_language"]}
    f = gc.qualify_query(eng, "G01", params, golden, graph_cli.classify(eng))
    eng.close()
    assert f["outcome"] == "cannot express" and "no form" in f["error"]


def test_a_form_over_the_cap_is_over_cap_and_the_next_form_runs(root, tmp_path, lanes, monkeypatch):
    import time

    class Slow(ge.ENGINES["sqlite"]):
        FORMS = {"G01": ["slow", "sql"], "G02": ["slow"], "G03": ["sql"]}

        def slow(self, qid, binding):
            time.sleep(30)

    monkeypatch.setitem(graph_cli.ENGINES, "sqlite", Slow)
    work = str(tmp_path / "study")
    a = args(root, work, cap_s=1)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    t0 = time.time()
    monkeypatch.setattr(gc, "QUERIES", ["G01", "G02", "G03"])
    assert graph_cli.cmd_qualify(a) == 0
    assert time.time() - t0 < 25  # the sleeping form was ended at the cap, not waited for
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert [t["status"] for t in forms["G01"]["tried"]] == ["over cap", "ok"]  # the next form of the cell ran
    assert forms["G01"]["form"] == "sql" and forms["G01"]["outcome"] == "rewrite"
    assert forms["G02"]["outcome"] == "over cap" and forms["G02"]["tried"] == [{"form": "slow", "status": "over cap"}]
    assert forms["G03"]["outcome"] == "answered"  # the engine was reopened and the next cell ran
    assert not os.path.exists(os.path.join(work, "qualify_partial_sqlite.json"))


def test_the_parent_ends_a_form_the_in_child_timer_cannot_stop(root, tmp_path, lanes, monkeypatch):
    """An embedded engine that holds the GIL starves the thread timer (#721): with the timer unable to fire, the parent ends the child at the cap, writes the
    over-cap partial once, and the next form runs and is chosen."""
    import time

    class NoTimer:
        def __init__(self, seconds, on_fire):
            pass

        def __enter__(self):
            pass

        def __exit__(self, *e):
            pass

    class Slow(ge.ENGINES["sqlite"]):
        FORMS = {"G01": ["slow", "sql"], "G02": ["sql"]}

        def slow(self, qid, binding):
            time.sleep(60)

    monkeypatch.setitem(graph_cli.ENGINES, "sqlite", Slow)
    monkeypatch.setattr(gc.tcells, "Watchdog", NoTimer)
    monkeypatch.setattr(gc, "CAP_GRACE_S", 1)
    work = str(tmp_path / "study")
    a = args(root, work, cap_s=1)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    monkeypatch.setattr(gc, "QUERIES", ["G01", "G02"])
    t0 = time.time()
    assert graph_cli.cmd_qualify(a) == 0
    assert time.time() - t0 < 30  # ended about at cap + grace, not after the 60 s sleep
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert [t["status"] for t in forms["G01"]["tried"]] == ["over cap", "ok"]  # one over-cap entry, the next form ran
    assert forms["G01"]["form"] == "sql" and forms["G01"]["outcome"] == "rewrite"
    assert forms["G02"]["outcome"] == "answered"
    assert not os.path.exists(os.path.join(work, "qualify_partial_sqlite.json"))
    assert not os.path.exists(
        os.path.join(work, "qualify_running_sqlite.json")
    )  # no record is left to end a later child


def test_the_parent_reads_the_record_only_once_the_child_is_stopped():
    """SIGSTOP is delivered asynchronously: `_wait_stopped` returns only once the child is in the stopped state, and False for a child that ended."""
    import signal
    import subprocess

    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        os.kill(child.pid, signal.SIGSTOP)
        assert graph_cli._wait_stopped(child.pid)
        os.kill(child.pid, signal.SIGCONT)
    finally:
        child.kill()
        child.wait()
    assert not graph_cli._wait_stopped(child.pid, timeout_s=0.5)  # reaped: no process left to stop


def test_a_stale_running_record_does_not_end_a_new_child(root, tmp_path, lanes):
    work = str(tmp_path / "study")
    a = args(root, work)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    graph_cli._write_json(
        graph_cli._running_path(a), {"q": "G01", "form": "sql", "tried": [], "start": 1.0}
    )  # a form that "started" long ago
    assert graph_cli.cmd_qualify(a) == 0
    forms = json.load(open(os.path.join(work, "forms_sqlite.json")))
    assert all(f["outcome"] == "answered" for f in forms.values())
    assert not os.path.exists(graph_cli._running_path(a))


def test_a_cap_that_fires_after_the_form_returned_does_nothing(root, prepared, tmp_path, lanes, monkeypatch):
    """The form's end and the cap take one gate: a callback that starts after the form has returned must not end the process (finding of #708)."""
    work = str(tmp_path / "study")
    a = args(root, work)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    params, golden = prepared
    eng = graph_cli.make_engine("sqlite", a)
    eng.open(os.path.join(work, "store", "sqlite"), str(tmp_path / "run"), False)
    fired = []

    class LateWatchdog:
        def __init__(self, seconds, on_fire):
            self.on_fire = on_fire

        def __enter__(self):
            pass

        def __exit__(self, *e):
            self.on_fire()  # the timer's callback starts after the form has returned

    monkeypatch.setattr(gc.tcells, "Watchdog", LateWatchdog)
    f = gc.qualify_query(eng, "G01", params, golden, graph_cli.classify(eng), 1, fired.append)
    eng.close()
    assert f["outcome"] == "answered" and fired == []


@pytest.mark.parametrize("confirmed,code", [(False, gc.NO_CHECKPOINT_EXIT), (True, gc.CAPPED_EXIT)])
def test_a_stuck_cap_callback_does_not_hang_the_form_end(root, prepared, tmp_path, lanes, monkeypatch, confirmed, code):
    """The cap callback started but blocks (a full pipe, say) while the form returns: the main thread waits a short grace and ends with the cap code."""
    import threading

    work = str(tmp_path / "study")
    a = args(root, work)
    graph_cli.cmd_prepare(a)
    graph_cli.cmd_load(a)
    params, golden = prepared
    eng = graph_cli.make_engine("sqlite", a)
    eng.open(os.path.join(work, "store", "sqlite"), str(tmp_path / "run"), False)
    started, exits = threading.Event(), []

    monkeypatch.setattr(gc, "CHECKPOINT_WRITTEN", threading.Event())

    def stuck(tried):
        if confirmed:
            gc.CHECKPOINT_WRITTEN.set()  # the checkpoint is on disk, only the exit stalls
        started.set()
        threading.Event().wait(30)

    class EarlyWatchdog:
        def __init__(self, seconds, on_fire):
            self.on_fire = on_fire

        def __enter__(self):
            threading.Thread(target=self.on_fire, daemon=True).start()
            started.wait(5)

        def __exit__(self, *e):
            pass

    class Ended(BaseException):
        pass

    def fake_exit(code):
        exits.append(code)
        raise Ended

    monkeypatch.setattr(gc.tcells, "Watchdog", EarlyWatchdog)
    monkeypatch.setattr(gc, "CAP_GRACE_S", 0.2)
    monkeypatch.setattr(os, "_exit", fake_exit)
    with pytest.raises(Ended):
        gc.qualify_query(eng, "G01", params, golden, graph_cli.classify(eng), 1, stuck)
    eng.close()
    assert exits == [code]  # 3 (restart) only for a confirmed checkpoint, 4 (stop) otherwise


def test_a_resource_record_is_deleted_only_when_the_removal_is_confirmed(root, tmp_path, lanes, monkeypatch):
    work = str(tmp_path / "study")
    a = args(root, work)
    os.makedirs(work)
    rpath = graph_cli._resources_path(a)
    json.dump({"cname": "gl-x", "run_vol": "gl_y"}, open(rpath, "w"))
    monkeypatch.setattr(graph_cli, "_gone", lambda kind, name: False)  # docker still knows them
    with pytest.raises(RuntimeError, match="not confirmed"):
        graph_cli._release_killed(a)
    assert os.path.exists(rpath)  # kept
    monkeypatch.setattr(graph_cli, "_gone", lambda kind, name: True)
    graph_cli._release_killed(a)
    assert not os.path.exists(rpath)


def test_a_resource_record_never_removes_a_folder_outside_its_own_work_folder(root, tmp_path, lanes, monkeypatch):
    work = str(tmp_path / "study")
    a = args(root, work)
    os.makedirs(work)
    other = tmp_path / "elsewhere" / "run" / "data"  # the record of a copied work folder names the original's run
    other.mkdir(parents=True)
    rpath = graph_cli._resources_path(a)
    json.dump({"run_vol": str(other)}, open(rpath, "w"))
    monkeypatch.setattr(graph_cli, "make_engine", lambda *_: pytest.fail("the record was used"))
    with pytest.raises(RuntimeError, match="outside this work folder"):
        graph_cli._release_killed(a)
    assert other.is_dir() and os.path.exists(rpath)


def test_gone_needs_a_clean_listing_without_the_exact_name(monkeypatch):
    import subprocess

    out = {"rc": 0, "stdout": ""}
    monkeypatch.setattr(
        graph_cli.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, out["rc"], out["stdout"], "")
    )
    assert graph_cli._gone("container", "gl-x") is True  # exit 0, nothing listed
    out["stdout"] = "gl-xy\n"
    assert graph_cli._gone("container", "gl-x") is True  # another name is not this one
    out["stdout"] = "gl-x\n"
    assert graph_cli._gone("volume", "gl-x") is False  # listed: present
    out.update(rc=1, stdout="")
    assert graph_cli._gone("volume", "gl-x") is False  # docker unreachable: unknown counts as present


def test_the_lock_creates_its_parent_folder(tmp_path):
    fh = graph_cli._lock(str(tmp_path / "new-parent" / "smoke"))
    fh.close()
    assert (tmp_path / "new-parent" / "smoke.qualify.lock").exists()


def test_qualify_refuses_while_another_run_holds_the_lock(root, tmp_path, lanes):
    a = args(root, str(tmp_path / "study"))
    held = graph_cli._lock(a.work)
    try:
        assert graph_cli.cmd_qualify(a) == graph_cli.QUALIFY_LOCKED
    finally:
        held.close()


def test_smoke_releases_every_kept_record_before_the_reset(tmp_path, lanes, monkeypatch):
    work = tmp_path / "smoke"
    (work / "study").mkdir(parents=True)
    rec = work / "study" / "qualify_resources_neo4j.json"  # a backend this smoke does not select
    rec.write_text(json.dumps({"cname": "gl-x"}))
    monkeypatch.setattr(graph_cli, "_gone", lambda kind, name: False)

    class NoDocker:
        def close(self):
            pass

    monkeypatch.setattr(
        graph_cli, "make_engine", lambda name, a, durability=None: NoDocker()
    )  # no real docker command runs here
    ns = graph_cli.parser().parse_args(["smoke", "--work", str(work), "--backends", "sqlite"])
    with pytest.raises(RuntimeError, match="not confirmed"):
        ns.f(ns)
    assert rec.exists()  # not reset


def test_qualify_given_the_lock_keeps_its_ownership(tmp_path, lanes, monkeypatch):
    a = args(str(tmp_path), str(tmp_path / "study"))
    monkeypatch.setattr(graph_cli, "_qualify_loop", lambda a: 0)
    held = graph_cli._lock(a.work)
    assert (
        graph_cli.cmd_qualify(a, held_lock=held) == 0 and not held.closed
    )  # smoke keeps the lock for the rest of its run
    held.close()
    with pytest.raises(BlockingIOError):  # and a direct qualify of the same folder finds it taken
        other = graph_cli._lock(a.work)
        try:
            graph_cli._lock(a.work)
        finally:
            other.close()


def test_the_reset_unlinks_a_symlink_and_leaves_its_target(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("x")
    work = tmp_path / "smoke"
    (work / "sub").mkdir(parents=True)
    (work / "sub" / "f").write_text("y")
    (work / "data").symlink_to(outside, target_is_directory=True)
    (work / "file").write_text("z")
    lock = work / "study.qualify.lock"
    lock.write_text("")
    graph_cli._reset_folder(str(work), str(lock))
    assert sorted(os.listdir(work)) == [
        "study.qualify.lock"
    ]  # the link, the folder and the file are gone, the lock stays
    assert (outside / "keep.txt").read_text() == "x"  # the target was not followed


def test_smoke_refuses_a_symlink_as_its_work_folder(tmp_path, lanes):
    target = tmp_path / "target"
    target.mkdir()
    (target / "keep.txt").write_text("x")
    link = tmp_path / "smoke"
    link.symlink_to(target, target_is_directory=True)
    for suffix in ("", "/", "/."):
        ns = graph_cli.parser().parse_args(["smoke", "--work", str(link) + suffix, "--backends", "sqlite"])
        assert ns.f(ns) == 1
    assert os.listdir(target) == ["keep.txt"] and link.is_symlink()  # nothing was deleted or created


def test_a_symlink_at_the_lock_path_is_refused_and_its_target_kept(tmp_path, lanes, capsys):
    target = tmp_path / "target.txt"
    target.write_text("keep")
    work = tmp_path / "smoke"
    work.mkdir()
    (work / "study").mkdir()
    (work / "marker").write_text("x")
    (work / "study.qualify.lock").symlink_to(target)
    ns = graph_cli.parser().parse_args(["smoke", "--work", str(work), "--backends", "sqlite"])
    assert ns.f(ns) == 1
    assert (
        "study.qualify.lock" in capsys.readouterr().out and (work / "marker").exists()
    )  # names the path, nothing reset
    qa = args(str(tmp_path), str(tmp_path / "q"))
    (tmp_path / "q.qualify.lock").symlink_to(target)
    assert graph_cli.cmd_qualify(qa) == 1
    assert "q.qualify.lock" in capsys.readouterr().out
    assert target.read_text() == "keep"


def test_smoke_refuses_to_reset_while_a_qualify_holds_the_lock(tmp_path, lanes):
    work = tmp_path / "smoke"
    (work / "study").mkdir(parents=True)
    keep = work / "study" / "marker"
    keep.write_text("x")
    held = graph_cli._lock(str(work / "study"))  # the lock a direct `qualify --work <work>/study` takes
    try:
        ns = graph_cli.parser().parse_args(["smoke", "--work", str(work), "--backends", "sqlite"])
        assert ns.f(ns) == 1 and keep.exists()
    finally:
        held.close()


def test_smoke_stops_when_qualify_raises(tmp_path, lanes, monkeypatch):
    def boom(sub):
        raise RuntimeError("cleanup is not confirmed")

    called = []
    monkeypatch.setattr(graph_cli, "cmd_qualify", boom)
    monkeypatch.setattr(graph_cli, "cmd_solo", lambda sub: called.append("solo"))
    ns = graph_cli.parser().parse_args(["smoke", "--work", str(tmp_path / "smoke"), "--backends", "sqlite"])
    assert ns.f(ns) == 1 and called == []


def test_smoke_loads_in_a_child_process_and_stops_on_a_failed_load(tmp_path, lanes, monkeypatch):
    """The parent of the smoke opens no engine (a forked JVM hangs): load runs in another pid, and its exit code is read."""
    mine = os.getpid()
    seen = tmp_path / "load-pids"
    marker = {"rc": 0}

    def fake_load(sub):
        with open(seen, "a") as fh:
            fh.write(f"{os.getpid()}\n")
        return marker["rc"]

    called = []
    monkeypatch.setattr(graph_cli, "cmd_load", fake_load)
    monkeypatch.setattr(graph_cli, "cmd_qualify", lambda sub, held_lock=None: called.append("qualify") or 0)

    def fake_solo(sub):  # one answered row for each cell, as a healthy solo pass leaves
        called.append("solo")
        for c, _ in graph_cli.study_cells(sub):
            core.append_row(os.path.join(sub.work, "rows.jsonl"), dict(c, outcome="answered", mode="solo", role="data"))

    monkeypatch.setattr(graph_cli, "cmd_solo", fake_solo)
    ns = graph_cli.parser().parse_args(["smoke", "--work", str(tmp_path / "ok"), "--backends", "sqlite"])
    assert ns.f(ns) == 0 and called == ["qualify", "solo"]
    called.clear()
    monkeypatch.setattr(
        graph_cli, "cmd_solo", lambda sub: called.append("solo")
    )  # solo left no rows: the smoke fails (no row)
    ns = graph_cli.parser().parse_args(["smoke", "--work", str(tmp_path / "norows"), "--backends", "sqlite"])
    assert ns.f(ns) == 1 and called == ["qualify", "solo"]
    called.clear()
    pids = [int(x) for x in seen.read_text().split()]
    assert pids and mine not in pids
    for rc in (1, 7):  # a load that returns non-zero stops the smoke before qualify
        called.clear()
        marker["rc"] = rc
        ns = graph_cli.parser().parse_args(["smoke", "--work", str(tmp_path / f"bad{rc}"), "--backends", "sqlite"])
        assert ns.f(ns) == 1 and called == []

    def boom(sub):
        raise RuntimeError("no store")

    monkeypatch.setattr(graph_cli, "cmd_load", boom)
    ns = graph_cli.parser().parse_args(["smoke", "--work", str(tmp_path / "raise"), "--backends", "sqlite"])
    assert ns.f(ns) == 1 and called == []


def test_the_lines_of_the_qualify_child_reach_a_pipe(root, tmp_path, lanes):
    import subprocess

    work = str(tmp_path / "study")
    cli = [sys.executable, os.path.join(GL, "graph_cli.py")]
    common = ["--data-root", root, "--work", work, "--profile", "smoke", "--cpus", "0-1", "--mem-gb", "1"]
    for step in ("prepare", "load", "qualify"):
        r = subprocess.run(
            cli + [step] + common + ["--backend", "sqlite"] if step != "prepare" else cli + [step] + common,
            capture_output=True,
            text=True,
        )
        assert r.returncode == 0, r.stderr
    assert r.stdout.count(" answered ") == len(gc.ALL) and "loaded state" in r.stdout


def test_the_smoke_runs_every_cell_once(tmp_path, lanes):
    work = str(tmp_path / "smoke")
    ns = graph_cli.parser().parse_args(
        [
            "smoke",
            "--work",
            work,
            "--backends",
            "sqlite",
            "--profile",
            "micro",
            "--cpus",
            "0-1",
        ]
    )
    assert graph_cli.cmd_smoke(ns) == 0
    table = open(os.path.join(work, "study", "smoke_outcomes.md")).read().splitlines()
    assert len(table) == 2 + len(gc.ALL) and all(ln.endswith("| answered |") for ln in table[2:])
    rows = [json.loads(ln) for ln in open(os.path.join(work, "study", "rows.jsonl"))]
    assert {r["harness"] for r in rows} == {"graph_lanes/1"}
    answered = [r for r in rows if r["backend"] == "sqlite"]
    assert answered and all(r["analytics_option"] == {"option": None, "arm": "default"} for r in answered)


def test_setup_names_the_harness_and_the_lanes(lanes):
    assert (
        core.HARNESS == "graph_lanes/1"
        and core.LANES == [gc.LANE_OLTP, gc.LANE_OLAP]
        and core.OLTP_LANES == [gc.LANE_OLTP]
    )
    assert driver.CLI == os.path.join(GL, "graph_cli.py")


# ---------------------------------------------------------------- the analytics options of #272


def test_every_engine_of_the_registry_has_a_complete_option_entry():
    assert options.problems() == []
    for k in list(ge.ENGINES) + list(ge.STUBS):
        e = ge.ENGINES.get(k) or ge.STUBS[k]
        assert (e.ANALYTICS_KEY or e.name) in options.OPTIONS, k
    for k in ("arcadedb_embedded", "arcadedb_server"):
        assert options.OPTIONS[k]["arms"] == ("on", "off")
    assert options.arm_row("arcadedb_embedded", "off") == {"option": "Graph Analytical View", "arm": "off"}
    with pytest.raises(ValueError):
        options.arm_row("neo4j", "on")


def test_the_registration_file_holds_the_table_of_the_code():
    # the design page also keeps the rows of the databases that are no longer run (#803): the rows of the code are rows of its options table
    table = PREREG[PREREG.index("| engine | option |") :].split("\n\n")[0].splitlines()
    assert all(ln in table for ln in options.markdown().splitlines())
    # every engine of the roster is registered (the Neo4j row, read from the GDS manual's source, was the last one: humemai/mmdbbench#272)
    assert options.pending() == []
    assert (
        "| neo4j |" in PREREG
        and "gds.graph.project" in options.OPTIONS["neo4j"]["creation"]
        and options.OPTIONS["neo4j"]["arms"] == ("default",)
    )
    assert not any(options.NOT_READ in str(v) for o in options.OPTIONS.values() for v in o.values())


def test_the_five_things_an_option_needs_are_the_issues_two():
    assert options.FIELDS == ("creation", "default", "keep_current", "memory", "property_columns")


# ---------------------------------------------------------------- the adapter smoke and the files


def test_the_adapter_smoke_has_a_graph_job_for_the_reference_engines():
    jobs, skipped = adapter_ci.build_matrix(only_lanes={"graph"})
    assert [(j["name"], j["backends"]) for j in jobs] == [
        ("neo4j", "neo4j"),
        ("arangodb", "arangodb"),
        ("ladybugdb", "ladybugdb"),
        ("arcadedb_embedded", "arcadedb_embedded"),
        ("arcadedb_server", "arcadedb_server"),
        ("arcadedb_embedded_native", "arcadedb_embedded_native"),
        ("arcadedb_server_native", "arcadedb_server_native"),
        ("arcadedb_embedded_nogav", "arcadedb_embedded_nogav"),
        ("arcadedb_server_nogav", "arcadedb_server_nogav"),
        ("arcadedb_embedded_native_nogav", "arcadedb_embedded_native_nogav"),
        ("arcadedb_server_native_nogav", "arcadedb_server_native_nogav"),
        ("surrealdb_embedded", "surrealdb_embedded"),
        ("surrealdb_server", "surrealdb_server"),
        ("mongodb", "mongodb"),
        ("humemdb", "humemdb"),
        ("humemdb_server", "humemdb_server"),
        ("reference", "sqlite"),
    ] and not skipped
    assert {j["name"]: j["pull_image"] for j in jobs}["neo4j"] == bolt.NEO4J_IMAGE
    changed, _ = adapter_ci.build_matrix(["experiments/graph_lanes/graph_cells.py"])
    assert {j["lane"] for j in changed} == {"graph"}
    steps, common = adapter_ci.lane_steps("graph", "/x", "0-1", 3)
    assert [s[0] for s in steps] == ["make-synth", "check-data", "prepare"] and common[-2:] == ["--profile", "smoke"]
    assert adapter_ci.engine_steps("graph", "sqlite") == [("load", []), ("qualify", []), ("readback", [])]


def test_run_script_and_prereg_exist():
    sh = os.path.join(GL, "run_ab.sh")
    assert os.access(sh, os.X_OK)
    text = open(sh).read()
    for phase in ("inputs", "check", "load", "qualify", "solo", "plan", "parallel", "analyze", "par"):
        assert f"  {phase})" in text
    assert re.search(r"^## 11\. Decisions of the harness author", PREREG, flags=re.M)


# ---------------------------------------------------------------- Neo4j and Memgraph (the Cypher text; the engines run in the adapter smoke)


def test_one_cypher_text_per_cell_and_every_form_is_a_method():
    assert sorted(bolt.CYPHER) == gc.QUERIES
    for cls in bolt.CLASSES:
        assert cls.klass == "served" and "@sha256:" in cls.IMAGE and cls.DESIGN_ROW in bc.ROWS
        for q, forms in cls.FORMS.items():
            assert q in gc.BY_ID and all(hasattr(cls, f) for f in forms), (cls.name, q)
    assert bolt.GraphNeo4j.FORMS["G03"] == ["cypher_shortest", "cypher"]


def test_cypher_parameters_follow_the_bindings(prepared):
    params, _ = prepared
    for q in gc.QUERIES:
        names = set(re.findall(r"\$(\w+)", bolt.CYPHER[q]))
        assert set(bolt.cypher_params(q, params[q][0])) == names, q


def test_queue_reserves_the_neo4j_startup_floor_before_calibration():
    from unittest.mock import Mock

    ctx = graph_cli.mkctx(Mock(mem_gb=24))
    assert ctx["memory_floor"]("neo4j") == bolt.GraphNeo4j(mem_gb=24).memory_floor_mb()
    assert ctx["memory_floor"]("arangodb") == 0


def test_neo4j_uses_the_common_heap_and_preserves_the_page_cache():
    neo = bolt.GraphNeo4j(mem_gb=24)
    assert neo.memory()[:2] == ("12g", "10g")
    assert neo.server_env()["NEO4J_server_memory_heap_max__size"] == "12g"
    assert not any("heap_initial" in name for name in neo.server_env())
    heap, cache, source = bolt.GraphNeo4j(mem_gb=2).memory()
    assert (heap, cache) == ("1g", "512m") and "fallback" in source


def test_the_arcadedb_classes_state_every_cell_in_opencypher_and_ask_for_their_own_wheel_and_java():
    import graph_engine_arcadedb as ga

    assert set(ga.CYPHER) == set(gc_ids()) and all(ga.CYPHER[q].count("AS c0") >= 1 for q in ga.CYPHER)
    emb, srv = ge.ENGINES["arcadedb_embedded"], ge.ENGINES["arcadedb_server"]
    assert emb.EXTRA_DEPS and emb.EXTRA_DEPS[0].startswith("arcadedb-jvm==") and emb.JAVA == "21"
    assert "@sha256:" in srv.IMAGE and srv.klass == "served" and emb.DESIGN_ROW == srv.DESIGN_ROW == "arcadedb"
    assert ga.wal_flush([{"key": "arcadedb.txWalFlush", "value": "1"}]) == 1 and ga.wal_flush([]) is None
    assert [
        ln["@class"]
        for ln in ga.edge_lines(
            {
                "edges": [
                    ("KNOWS", [("p1", "p2")], [{"since": 5}]),
                    ("HAS_CREATOR", [("m7", "p1")], None),
                    ("HAS_TAG", [("m7", "t3")], None),
                ]
            }
        )
    ] == ["KNOWS", "HAS_CREATOR", "HAS_TAG"]


def gc_ids():
    import graph_cells

    return graph_cells.QUERIES


def test_mongodb_pipelines_walk_the_edge_collection_with_graph_lookup():
    import graph_engine_mongodb as gm

    coll, pipe = gm.pipeline("G03", (1, 9))
    assert (
        coll == "person"
        and pipe[1]["$graphLookup"]["from"] == "knows"
        and pipe[1]["$graphLookup"]["maxDepth"] == gm.DEPTH - 1
    )
    assert (
        gm.pipeline("G02", (1, "Ann"))[1][1]["$graphLookup"]["maxDepth"] == 2
        and gm.pipeline("G04", (1,))[1][1]["$graphLookup"]["maxDepth"] == 3
    )
    assert (
        gm.rows_of("G03", []) == [(-1,)]
        and gm.rows_of("G04", []) == [(0,)]
        and gm.rows_of("G08", [{"a": 1, "b": 2, "c": 3}]) == [(1, 2, 3)]
    )


def test_neo4j_initial_load_is_the_admin_import_from_csv_files_and_names_its_path(tmp_path):
    tables = {
        "person": [(1, "Ann", 7), (2, "Bo, Jr", 8)],
        "knows": [(1, 2, 2020)],
        "message": [(10, 1)],
        "tag": [(5,)],
        "has_tag": [(10, 5)],
    }
    files = bolt.write_neo4j_import_files(tables, str(tmp_path / "in"))
    assert files == sorted(bolt.NEO4J_IMPORT_FILES) and len(files) == 6
    assert (tmp_path / "in" / "person.csv").read_text() == 'id:ID(Person),first_name,city:long\n1,Ann,7\n2,"Bo, Jr",8\n'
    assert (tmp_path / "in" / "tag.csv").read_text() == "id:ID(Tag)\n5\n" and (
        tmp_path / "in" / "knows.csv"
    ).read_text().splitlines()[1] == "1,2,2020"
    args = bolt.NEO4J_IMPORT_ARGS
    assert (
        args[:4] == ["database", "import", "full", "neo4j"]
        and "--id-type=integer" in args
        and "--bad-tolerance=0" in args
    )  # the name before the options that take any number of files
    assert "neo4j-admin database import full" in bolt.GraphNeo4j.BULK_PATH


class _Stop(Exception):
    pass
