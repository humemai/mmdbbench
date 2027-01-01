"""The limits of #846: a load with its index build (one limit per size) and an untimed check of one query (300 s), both ended from outside the process.

The stand-in for an embedded engine that never lets go of the interpreter is a C sleep through `ctypes.PyDLL`: no thread of its own process runs while it sleeps."""

import ctypes
import gc
import json
import os
import signal
import subprocess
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


@pytest.fixture
def roomy_step(monkeypatch):
    """For the checks whose queries end at their own caps: the quick 1 s step limit of this file must not end their child first on a slow runner."""
    monkeypatch.setattr(core, "LOAD_CAP_S_BY_SIZE", {"small": 60})


def test_a_step_that_holds_the_interpreter_is_ended_from_outside(tmp_path):
    def target():
        core.arm_cap(0.3)
        libc.sleep(60)

    t = time.monotonic()
    rc = core.run_supervised(target, str(tmp_path / "x.cap"), lambda slot, path: "killed", grace_s=0.2, poll_s=0.05)
    assert rc == "killed" and time.monotonic() - t < 20
    assert not any(f.startswith("x.cap") for f in os.listdir(tmp_path))  # the slot files go with it


@pytest.mark.usefixtures("roomy_step")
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


@pytest.mark.usefixtures("roomy_step")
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


@pytest.mark.usefixtures("roomy_step")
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


# An untimed step runs in a cgroup of its own at the cap of a timed cell (the same figure a served engine's container gets as `--memory`)


def _step(tmp_path, cmd="load", **kw):
    ran = []
    a = types.SimpleNamespace(cmd=cmd, mem_gb=24, work=str(tmp_path), backend="e", f=lambda a: ran.append(1) or 0, **kw)
    return a, ran


def test_an_untimed_step_is_started_again_in_a_scope_at_the_cell_cap(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.delenv(core.STEP_LIMIT_ENV, raising=False)
    monkeypatch.setattr(core, "can_scope", lambda: True)

    def popen(cmd, env):
        seen.update(cmd=cmd, env=env)
        return types.SimpleNamespace(wait=lambda: 3, send_signal=lambda n: None)

    monkeypatch.setattr(core.subprocess, "Popen", popen)
    a, ran = _step(tmp_path, "qualify")
    assert core.run_step(a) == 3 and not ran  # the exit code is the inner run's; nothing ran out here
    cmd = seen["cmd"]
    assert cmd[0] == "systemd-run" and {"MemoryMax=24576M", "MemorySwapMax=0", "OOMPolicy=continue"} <= set(cmd)
    assert cmd[-len(sys.orig_argv) :] == [sys.executable, *sys.orig_argv[1:]]
    assert seen["env"][core.STEP_LIMIT_ENV] == "24576"


def test_step_cpu_quota_uses_only_an_explicit_share(monkeypatch):
    monkeypatch.delenv("MMDB_CELL_CORES", raising=False)
    assert not any(arg.startswith("CPUQuota") for arg in core.step_scope_prefix(512, "test"))
    monkeypatch.setattr(core.os, "sched_getaffinity", lambda pid: set(range(8)), raising=False)
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    cmd = core.step_scope_prefix(512, "test")
    assert {"CPUQuota=200%", "CPUQuotaPeriodSec=10ms", "MemoryMax=512M", "OOMPolicy=continue"} <= set(cmd)


@pytest.mark.parametrize("actual", [None, "max 100000", "200000 100000", "10000 10000"])
def test_scoped_step_refuses_wrong_cpu_before_work(tmp_path, monkeypatch, actual):
    monkeypatch.setenv("MMDB_CELL_CORES", "2")
    monkeypatch.setattr(core.os, "sched_getaffinity", lambda pid: set(range(8)), raising=False)
    monkeypatch.setattr(core.memory_peak, "own_cpu_max", lambda: actual)
    a, ran = _step(tmp_path)
    with pytest.raises(RuntimeError, match="step cpu.max"):
        core._run_watched(a)
    assert not ran


def test_a_step_with_no_scope_runs_here_and_its_record_says_so(tmp_path, monkeypatch):
    monkeypatch.setenv(core.STEP_LIMIT_ENV, "x")
    monkeypatch.delenv(core.STEP_LIMIT_ENV)
    monkeypatch.setattr(core, "can_scope", lambda: False)
    a, ran = _step(tmp_path, dataset="nq", config="aligned")
    assert core.run_step(a) == 0 and ran
    rec = json.load(open(tmp_path / "step_load_e_nq_aligned.json"))
    assert rec["mem_limit_enforced"] is False and rec["mem_limit_mb"] is None and rec["exit_code"] == 0


@pytest.mark.parametrize("cmd, argv", [("run-one", None), ("load", ["load"])])
def test_a_timed_run_and_an_in_process_caller_get_no_scope_of_their_own(tmp_path, monkeypatch, cmd, argv):
    monkeypatch.setattr(core, "can_scope", lambda: pytest.fail("no scope here"))
    a, ran = _step(tmp_path, cmd)
    assert core.run_step(a, argv) == 0 and ran and not os.listdir(tmp_path)


LANE_CLIS = [
    ("table_lanes", "table_cli"),
    ("document_lanes", "document_cli"),
    ("key_value_lane", "key_value_cli"),
    ("time_series_lane", "time_series_cli"),
    ("text_search_lane", "text_search_cli"),
    ("graph_lanes", "graph_cli"),
    ("cross_model_lane", "cross_model_cli"),
]


@pytest.mark.parametrize("folder, module", LANE_CLIS)
def test_every_lane_cli_starts_its_steps_through_run_step(folder, module):
    """In a process of its own: importing a lane's CLI sets that lane's registry in `table_core`."""
    code = f"""import sys
sys.path[:0] = [{os.path.join(HERE, folder)!r}, {HERE!r}]
import {module} as cli
cli.core.run_step = lambda a, argv=None: print(a.cmd, argv) or 7
sys.argv = ["cli", "load", "--data-root", "d", "--work", "w", "--backend", "sqlite"]
sys.exit(cli.main())
"""
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert (p.returncode, p.stdout.strip()) == (7, "load None"), p.stderr


def test_a_load_over_the_scope_limit_is_out_of_memory(tmp_path):
    """A real scope of 200 MiB: the kernel ends the loading process, the supervisor stays and writes the record."""
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    script = tmp_path / "step.py"
    script.write_text(
        f"""import sys, types
sys.path[:0] = [{os.path.join(HERE, "table_lanes")!r}, {HERE!r}]
import table_core as core

def body():
    core.track_resources(None)  # the load has begun: the store is its own from here on
    held = []
    while len(held) < 200:  # 2 GB when nothing stops it
        held.append(b"\\x01" * (10 << 20))
    return 0

work = sys.argv[1]
load = lambda a: core.load_supervised(work, "e", work + "/store", "tpch_small", body)
sys.exit(core.run_step(types.SimpleNamespace(cmd="load", mem_gb=200 / 1024, work=work, backend="e", f=load)))
"""
    )
    env = {k: v for k, v in os.environ.items() if k != core.STEP_LIMIT_ENV}
    p = subprocess.run(
        [sys.executable, str(script), str(tmp_path)], env=env, capture_output=True, text=True, timeout=60
    )
    assert p.returncode == 0, p.stdout + p.stderr
    assert core.load_over_cap(str(tmp_path), "e")["outcome"] == "out of memory"
    rec = json.load(open(tmp_path / "step_load_e.json"))
    assert rec["mem_limit_enforced"] is True and rec["mem_limit_mb"] == 200 and rec["mem_peak_mib"] > 150


def test_the_load_record_has_the_limit_and_both_peaks(tmp_path, monkeypatch):
    monkeypatch.setenv(core.STEP_LIMIT_ENV, "24576")
    monkeypatch.setattr(core.memory_peak, "own_peak_mib", lambda: 111.0)
    monkeypatch.setattr(core.memory_peak, "container_peak_mib", lambda cid: 222.0)
    monkeypatch.setattr(core.memory_peak, "container_swap_max", lambda cid: 0)
    monkeypatch.setattr(core.memory_peak, "store_disk_bytes", lambda *a: 1)

    def run(*a, **k):
        return types.SimpleNamespace(returncode=0, stdout="abc\n")

    core._SERVER_PEAK.update(ids={}, mib=None, swap=None)
    core.sample_server_peak("c", run=run)  # while the server ran; the load then removed it
    core.write_load(str(tmp_path), {}, types.SimpleNamespace(cname=None))
    info = json.load(open(tmp_path / "load.json"))
    assert info["mem_limit_mb"] == 24576 and info["mem_limit_enforced"] is True
    assert info["load_mem_peak_mib"] == 111.0 and info["load_server_mem_peak_mib"] == 222.0
    assert info["load_server_swap_max_bytes"] == 0


@pytest.mark.parametrize("own_scope", [True, False])
def test_a_kill_beside_the_step_does_not_name_its_own_bug_out_of_memory(tmp_path, own_scope):
    """A session or job scope holds the harness; while a load runs, an unrelated process of that scope is killed for memory, then the load fails by its own bug.
    With a cgroup of its own the step counts only its own kills: the failure stays a failure and the store stays. Without one the count is the wide one, and the
    record of the step says so."""
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    head = f"""import os, subprocess, sys, time, types
sys.path[:0] = [{os.path.join(HERE, "table_lanes")!r}, {HERE!r}]
import table_core as core
work = sys.argv[1]

def wait(name):
    end = time.monotonic() + 30
    while not os.path.exists(os.path.join(work, name)):
        assert time.monotonic() < end, name
        time.sleep(0.05)
"""
    step = tmp_path / "step.py"
    step.write_text(
        head
        + f"""
def body():
    core.track_resources(None)
    os.makedirs(work + "/store")
    open(work + "/loading", "w").close()
    wait("killed")
    raise RuntimeError("the adapter's own bug")

if not {own_scope}:
    core.can_scope = lambda: False
load = lambda a: core.load_supervised(work, "e", work + "/store", "tpch_small", body)
sys.exit(core.run_step(types.SimpleNamespace(cmd="load", mem_gb=200 / 1024, work=work, backend="e", f=load)))
"""
    )
    session = tmp_path / "session.py"
    session.write_text(
        head
        + f"""
step = subprocess.Popen([sys.executable, {str(step)!r}, work])
wait("loading")
hog = "open('/proc/self/oom_score_adj', 'w').write('1000'); held = []\\nwhile len(held) < 200: held.append(bytes([1]) * (10 << 20))"
assert subprocess.run([sys.executable, "-c", hog]).returncode == -9
open(work + "/killed", "w").close()
code = step.wait()
kernel = core.memory_peak
kills = kernel._oom_kills(kernel.CGROUP_ROOT + kernel._cgroup_of("self", "/proc"))  # the kernel's count alone
open(work + "/kills", "w").write(str(kills or 0))
sys.exit(code)
"""
    )
    env = {k: v for k, v in os.environ.items() if k != core.STEP_LIMIT_ENV}
    # While the memory of the killed process is still being freed, the kernel can kill a second one (the session, the supervisor, or the step's child), and then
    # the scenario did not happen (seen in about 1 run in 50 on the CI runner). Only such an attempt is run again, in a folder of its own.
    for attempt in range(5):
        work = tmp_path / str(attempt)
        work.mkdir()
        unit = f"mmdb-test-session-{os.getpid()}-{own_scope}-{attempt}"
        cmd = [*core.step_scope_prefix(300, unit), sys.executable, str(session), str(work)]
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=90)
        kills = (
            work / "kills"
        )  # the kernel's kills in the session's cgroup; a session that was killed itself wrote none
        if not (p.returncode == -9 or (kills.is_file() and int(kills.read_text()) > 1)):
            break
    else:
        pytest.fail(f"the kernel killed a second process in all five attempts:\n{p.stdout}\n{p.stderr}")
    record = work / "step_load_e.json"
    assert record.is_file(), (
        f"Missing {record} after session exit {p.returncode} (own_scope={own_scope}).\n"
        f"stdout:\n{p.stdout}\nstderr:\n{p.stderr}"
    )
    rec = json.loads(record.read_text())
    over = core.load_over_cap(str(work), "e")
    if own_scope:
        assert p.returncode == 1 and over is None and (work / "store").exists(), p.stdout + p.stderr
        assert rec["oom_kills_counted_in"] == "step"
    else:
        assert over["outcome"] == "out of memory", p.stdout + p.stderr
        assert rec["oom_kills_counted_in"] == "harness cgroup" and rec["mem_limit_enforced"] is False


@pytest.mark.parametrize("how", [("stop",), ("kill", "--signal=KILL")])
def test_a_step_does_not_outlive_its_job(tmp_path, how):
    """The step's scope lies beside the job's unit, so it is bound to the unit as the scope of a timed cell is (`hostjob.scope_job_properties`): a job that is stopped,
    or whose processes are killed, takes the step with it."""
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    unit = f"mmdb-test-job-{os.getpid()}-{how[0]}.service"
    script = tmp_path / "step.py"
    script.write_text(
        f"""import os, sys, time, types
sys.path[:0] = [{os.path.join(HERE, "table_lanes")!r}, {HERE!r}]
import table_core as core

def step(a):
    with open({str(tmp_path / "pid")!r} + ".tmp", "w") as f:
        f.write(str(os.getpid()))
    os.replace({str(tmp_path / "pid")!r} + ".tmp", {str(tmp_path / "pid")!r})
    time.sleep(60)

sys.exit(core.run_step(types.SimpleNamespace(cmd="load", mem_gb=200 / 1024, work={str(tmp_path)!r}, backend="e", f=step)))
"""
    )

    def systemctl(*args):
        return subprocess.run(["systemctl", "--user", *args, unit], capture_output=True, text=True)

    def until(what, s=20):
        end = time.monotonic() + s
        while not what():
            assert time.monotonic() < end
            time.sleep(0.05)

    start = ["systemd-run", "--user", "--quiet", "--collect", f"--unit={unit}", f"--setenv=HUMEMOPS_JOB={unit}"]
    subprocess.run([*start, sys.executable, str(script)], check=True)
    try:
        until((tmp_path / "pid").exists)
        pid = int((tmp_path / "pid").read_text())
        assert systemctl(*how).returncode == 0
        until(lambda: not os.path.exists(f"/proc/{pid}"))
    finally:
        systemctl("stop")


@pytest.mark.parametrize("folder, module", LANE_CLIS)
def test_every_untimed_step_of_a_lane_cli_parses_a_memory_limit_and_a_work_folder(folder, module):
    code = f"""import argparse, sys
sys.path[:0] = [{os.path.join(HERE, folder)!r}, {HERE!r}]
import {module} as cli
sub = next(a for a in cli.parser()._actions if isinstance(a, argparse._SubParsersAction))
for name, sp in sub.choices.items():
    if name in cli.core.UNTIMED_STEPS:
        missing = {{"mem_gb", "work"}} - {{a.dest for a in sp._actions}}
        assert not missing, (name, missing)
"""
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert p.returncode == 0, p.stderr


def test_runs_that_differ_in_class_have_records_of_their_own(tmp_path):
    def path(**kw):
        return core.step_record_path(types.SimpleNamespace(cmd="readback", work=str(tmp_path), backend="e", **kw))

    assert len({path(only_class="bounded"), path(only_class="strict"), path(only_class="")}) == 3
    assert path(durability="bounded") != path(durability="strict")


def test_the_outer_process_records_a_step_that_died_without_a_record(tmp_path, monkeypatch):
    monkeypatch.delenv(core.STEP_LIMIT_ENV, raising=False)
    monkeypatch.setattr(core, "can_scope", lambda: True)
    monkeypatch.setattr(
        core.subprocess, "Popen", lambda cmd, env: types.SimpleNamespace(wait=lambda: -9, send_signal=lambda n: None)
    )
    a, _ = _step(tmp_path, "sample-check")
    assert core.run_step(a) == 137
    rec = json.load(open(tmp_path / "step_sample-check_e.json"))
    assert (rec["outcome"], rec["mem_limit_mb"], rec["exit_code"]) == ("killed", 24576, 137)  # no evidence of memory


def test_a_scope_that_cannot_be_made_prints_what_systemd_said(capsys):
    refused = types.SimpleNamespace(returncode=1, stderr="Unknown assignment: OOMPolicy=continue")
    assert not core.can_scope(run=lambda *a, **k: refused)
    assert "Unknown assignment: OOMPolicy=continue" in capsys.readouterr().out


def test_load_scope_reapplies_the_cpu_share(tmp_path, monkeypatch):
    monkeypatch.setenv("MMDB_CELL_CORES", "1")
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    cmd, env = _step_script(tmp_path, "    return 0", cmd="load")
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stdout + p.stderr
    rec = json.loads((tmp_path / "step_load_e.json").read_text())
    assert rec["cpu_max"] == "10000 10000" and rec["mem_limit_enforced"]


def _step_script(tmp_path, body, cmd="sample-check", mb=200):
    script = tmp_path / "step.py"
    script.write_text(
        f"""import os, signal, sys, time, types
sys.path[:0] = [{os.path.join(HERE, "table_lanes")!r}, {HERE!r}]
import table_core as core
work = {str(tmp_path)!r}

def step(a):
{body}

sys.exit(core.run_step(types.SimpleNamespace(cmd={cmd!r}, mem_gb={mb} / 1024, work=work, backend="e", f=step)))
"""
    )
    env = {k: v for k, v in os.environ.items() if k not in (core.STEP_LIMIT_ENV, "HUMEMOPS_JOB")}
    return [sys.executable, str(script)], env


@pytest.mark.parametrize(
    "body, outcome",
    [
        ("    held = []\n    while len(held) < 200:\n        held.append(bytes([1]) * (10 << 20))", "out of memory"),
        ("    os.kill(os.getpid(), signal.SIGKILL)", "killed"),
    ],
)
def test_an_unsupervised_step_that_is_killed_is_on_record(tmp_path, body, outcome):
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    cmd, env = _step_script(tmp_path, body)
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == 137, p.stdout + p.stderr
    rec = json.load(open(tmp_path / "step_sample-check_e.json"))
    assert (rec["outcome"], rec["mem_limit_mb"], rec["exit_code"]) == (outcome, 200, 137)


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGHUP])
def test_a_stop_of_the_outer_process_ends_the_step(tmp_path, signum):
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    body = """    try:
        with open(work + "/pid.tmp", "w") as f:
            f.write(str(os.getpid()))
        os.replace(work + "/pid.tmp", work + "/pid")
        time.sleep(60)
    finally:
        open(work + "/cleaned", "w").close()"""
    cmd, env = _step_script(tmp_path, body)
    outer = subprocess.Popen(cmd, env=env)
    pid = None
    try:
        end = time.monotonic() + 30
        while not (tmp_path / "pid").exists():
            assert time.monotonic() < end and outer.poll() is None
            time.sleep(0.05)
        pid = int((tmp_path / "pid").read_text())
        outer.send_signal(signum)
        assert outer.wait(timeout=20) == 128 + signum
        assert not os.path.exists(f"/proc/{pid}") and (tmp_path / "cleaned").exists()
    finally:
        if outer.poll() is None:
            outer.kill()
        if pid and os.path.exists(f"/proc/{pid}"):
            os.kill(pid, 9)


@pytest.mark.parametrize(
    "cmd, rc, outcome",
    [
        ("sample-check", 1, "out of memory"),
        ("sample-check", 137, "out of memory"),
        ("qualify", core.OVER_CAP_EXIT, None),  # the query that ran out is on file, and the next start goes on
    ],
)
def test_a_kill_inside_the_step_is_on_record_whatever_the_exit_code(tmp_path, cmd, rc, outcome):
    """The kernel ends a process the step started (a supervised child, a helper), and the step itself leaves with a code of its own."""
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    hog = "open('/proc/self/oom_score_adj', 'w').write('1000'); held = []\nwhile len(held) < 200: held.append(bytes([1]) * (10 << 20))"
    body = f"""    import subprocess
    assert subprocess.run([sys.executable, "-c", {hog!r}]).returncode == -9
    return {rc}"""
    command, env = _step_script(tmp_path, body, cmd=cmd)
    p = subprocess.run(command, env=env, capture_output=True, text=True, timeout=60)
    assert p.returncode == rc, p.stdout + p.stderr
    rec = json.load(open(tmp_path / f"step_{cmd}_e.json"))
    assert (rec["outcome"], rec["exit_code"]) == (outcome, rc)


def _wait_for(path, proc, s=30):
    end = time.monotonic() + s
    while not path.exists():
        assert time.monotonic() < end and proc.poll() is None
        time.sleep(0.05)


def test_a_second_stop_does_not_cut_off_the_cleanup_of_the_step(tmp_path):
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    body = """    try:
        open(work + "/started", "w").close()
        time.sleep(60)
    finally:
        open(work + "/cleaning", "w").close()
        time.sleep(2)
        open(work + "/cleaned", "w").close()"""
    cmd, env = _step_script(tmp_path, body)
    outer = subprocess.Popen(cmd, env=env)
    try:
        _wait_for(tmp_path / "started", outer)
        outer.send_signal(signal.SIGTERM)
        _wait_for(tmp_path / "cleaning", outer)
        outer.send_signal(signal.SIGTERM)
        assert outer.wait(timeout=20) == 128 + signal.SIGTERM
        assert (tmp_path / "cleaned").exists()
    finally:
        if outer.poll() is None:
            outer.terminate()


def test_a_step_started_under_nohup_ignores_a_hangup(tmp_path):
    if not core.can_scope():
        pytest.skip("no cgroup scope can be created here")
    body = """    open(work + "/started", "w").close()
    time.sleep(3)
    return 0"""
    cmd, env = _step_script(tmp_path, body)
    outer = subprocess.Popen(
        cmd, env=env, start_new_session=True, preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN)
    )
    try:
        _wait_for(tmp_path / "started", outer)
        os.killpg(outer.pid, signal.SIGHUP)  # what a session that ends sends to the whole group
        assert outer.wait(timeout=20) == 0
    finally:
        if outer.poll() is None:
            outer.terminate()


def test_a_restarted_qualify_keeps_the_largest_peak_and_out_of_memory_and_a_new_run_does_not(tmp_path, monkeypatch):
    monkeypatch.delenv(core.STEP_LIMIT_ENV, raising=False)
    monkeypatch.delenv("MMDB_STEP_RESTART", raising=False)
    monkeypatch.setattr(core, "can_scope", lambda: True)
    a, _ = _step(tmp_path, "qualify")
    path = core.step_record_path(a)

    def start(peak, outcome, restart=None):
        def wait():
            core.write_json_atomic(path, {"mem_peak_mib": peak, "outcome": outcome})
            return 0

        if restart is not None:
            monkeypatch.setenv("MMDB_STEP_RESTART", str(restart))
        monkeypatch.setattr(
            core.subprocess, "Popen", lambda cmd, env: types.SimpleNamespace(wait=wait, send_signal=lambda n: None)
        )
        core.run_step(a)
        rec = json.load(open(path))
        return rec["mem_peak_mib"], rec["outcome"]

    core.write_json_atomic(path, {"mem_peak_mib": 999.0, "outcome": "out of memory"})  # an older run's record
    assert start(500.0, "out of memory", restart=0) == (500.0, "out of memory")
    assert start(100.0, None, restart=1) == (500.0, "out of memory")
    assert start(700.0, None, restart=2) == (700.0, "out of memory")
    assert start(100.0, None, restart=0) == (100.0, None)


def test_the_table_lane_tells_a_restart_of_qualify_from_a_new_run(tmp_path):
    with open(os.path.join(HERE, "table_lanes", "run_ab.sh")) as f:
        sh = f.read()
    fn = sh[sh.index("qualify_one() {") :]
    fn = fn[: fn.index("\n}\n") + 3]
    stub = 'cli() { printenv MMDB_STEP_RESTART >> seen || echo none >> seen; [ "$(wc -l < seen)" -ge 3 ] || return 3; }'
    p = subprocess.run(
        ["bash", "-c", f"set -euo pipefail\nCOMMON=()\n{stub}\n{fn}\nqualify_one e"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert p.returncode == 0, p.stderr
    assert (tmp_path / "seen").read_text().split() == ["0", "1", "2"]


def test_a_forked_child_does_not_finalize_what_its_parent_left(tmp_path):
    """A forked child hung in its first collection (CI shard 1): it finalized garbage of its parent. That garbage is the parent's alone, also after the child
    has forked again; the child's own garbage stays its own to collect."""
    marks = tmp_path / "finalized"

    class Left:
        def __del__(self):
            with open(marks, "a") as f:
                f.write(f"{os.getpid()}\n")

    def leave():
        left = Left()
        left.me = left  # a cycle: only the collector ends it

    def child():
        leave()
        grandchild = os.fork()  # as a server launcher does
        if grandchild == 0:
            os._exit(0)
        os.waitpid(grandchild, 0)
        gc.collect()
        return 0

    was = gc.isenabled()
    gc.disable()  # the garbage must still be uncollected at the fork
    try:
        leave()
        assert core.run_supervised(child, str(tmp_path / "x.cap"), lambda slot, path: "killed") == 0
        gc.collect()
    finally:
        if was:
            gc.enable()
    # the child's own cycle, then the parent's, each ended in its own process
    child_pid, parent_pid = marks.read_text().split()
    assert child_pid != parent_pid == str(os.getpid())
