"""humemai/mmdbbench#794: a calibration run that ENDED with a censored outcome (over a limit, not finished, out of memory at the lane cap) is a finished
calibration. It saves a peak with the outcome beside it, `calibrate` goes on, the queue holds the cell and the pass shows the outcome. A run that failed for
another reason (a crash, a wrong answer) stays missing. Fake children; no engine, no docker, nothing timed."""

import json
import os
import signal
import sys
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in (HERE, os.path.join(HERE, "table_lanes")):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import memory_peak  # noqa: E402
import mixed_pass as mp  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402
from test_mixed_pass import cfg, make_cap_lane  # noqa: E402
from test_table_lanes import _FakeClock, _fake_children  # noqa: E402

# ---------------------------------------------------------------- the table lanes

OVER_CAP = {"outcome": "over cap", "cap_s": 300, "error": "one query passed the cap", "metrics": {}, "valid": True}
TABLE_RUNS = {
    "load": dict(OVER_CAP, cap_scope="load"),
    "cell": dict(OVER_CAP, cap_scope="cell"),
    "query": dict(OVER_CAP, cap_scope="query"),
    "not finished": {"outcome": "not finished", "metrics": {}, "valid": True, "error": "not finished within 55 min"},
    "oom": None,  # killed by the kernel: no row, exit -9
    "crash": None,  # no row, exit 1
    "wrong": {"outcome": "wrong", "metrics": {}},
}


def _table(tmp_path, monkeypatch, kind, peak_read=True):
    """A lane of capped cells whose first one ends as `kind` in every run; the others answer."""
    lane, cs = make_cap_lane(tmp_path, "document", "duckdb", "a", 4)
    bad = sorted(lane.missing_peaks({}))[0]
    clock = _FakeClock()
    _fake_children(monkeypatch, clock, {c["query"]: 0.4 for c in cs})
    plain = driver.subprocess.Popen

    def popen(cmd, stdout=None, stderr=None, env=None):
        cell = json.loads(cmd[cmd.index("--cell-json") + 1])
        if core.cell_id(cell) != bad:
            return plain(cmd, stdout=stdout, stderr=stderr, env=env)
        row = TABLE_RUNS[kind]
        if row is not None:
            stdout.write("ROW " + json.dumps(dict(cell, **row)) + "\n")
            stdout.flush()
        proc = type("P", (), {})()
        proc.returncode = -9 if kind == "oom" else (1 if row is None else 0)
        proc.poll = proc.wait = lambda *a, **k: proc.returncode
        proc.kill = proc.terminate = lambda: None
        return proc

    monkeypatch.setattr(driver.subprocess, "Popen", popen)
    monkeypatch.setattr(driver, "run_peak_mib", lambda r: 700.0 if peak_read or core.row_key(r) != bad else None)
    return lane, bad


def _marks(folder):
    with open(os.path.join(folder, getattr(sq, "MARKS_FILE", "peaks_censored.json"))) as f:
        return json.load(f)


@pytest.mark.parametrize("kind", ["load", "cell", "query", "not finished", "oom", "wrong"])
def test_a_table_calibration_run_that_ended_censored_is_finished(tmp_path, monkeypatch, kind):
    monkeypatch.setenv("MMDB_HARNESS_COMMIT", "0" * 40)
    monkeypatch.setattr(mp, "check_env", lambda lanes: None)
    lane, bad = _table(tmp_path, monkeypatch, kind)
    work = str(tmp_path / "mixed")
    peaks = mp.calibrate_all([lane], cfg(), log=lambda *_: None, work=work)["document"]
    cap = lane.schedule["peaks_mb"][bad]
    assert peaks[bad] == (cap if kind == "oom" else 700.0)
    outcome = "out of memory" if kind == "oom" else TABLE_RUNS[kind]["outcome"]
    assert _marks(lane.ctx["work"]) == {bad: outcome}
    assert mp.read_excluded(work) == set()
    queue, solo = mp.merge([lane], cfg(), {"document": peaks})
    k = mp.key("document", bad)
    assert k in queue["needed"] and not solo and queue["peaks_mb"][k] <= cap
    assert k not in mp.placeholder_walls(queue)  # its calibration run is its time
    mp.mixed_pass([lane], cfg(), work, log=lambda *_: None, pass_id="p")
    rows = core.read_rows(os.path.join(lane.ctx["work"], "rows.jsonl"))
    ran = [r for r in rows if r["mode"] == "parallel" and core.row_key(r) == bad]
    assert [r["outcome"] for r in ran] == [outcome]  # one run: the first settles the cell


def test_a_served_table_cell_whose_server_peak_was_not_read_keeps_the_cap(tmp_path, monkeypatch):
    lane, bad = _table(tmp_path, monkeypatch, "cell", peak_read=False)
    peaks = mp.calibrate_all([lane], cfg(), log=lambda *_: None)["document"]
    assert peaks[bad] == lane.schedule["peaks_mb"][bad]


@pytest.mark.parametrize("kind", ["crash"])
def test_a_table_calibration_run_that_failed_stays_missing(tmp_path, monkeypatch, kind):
    lane, bad = _table(tmp_path, monkeypatch, kind)
    with pytest.raises(sq.QueueError, match="calibration is incomplete") as e:
        mp.calibrate_all([lane], cfg(), log=lambda *_: None)
    assert mp.key("document", bad) in str(e.value)


# ---------------------------------------------------------------- the vector lane

CHILD = r"""
import json, os, signal, sys, time
kind, out, rep = sys.argv[1], sys.argv[2], int(sys.argv[3])
if kind == "slow":
    time.sleep(60)
if kind == "oom":
    os.kill(os.getpid(), signal.SIGKILL)
limit = int(os.environ.get("VECLANE_MEM_LIMIT_MB", "0"))
row = {"exec_id": os.environ["VECLANE_EXEC"], "job": os.environ["VECLANE_JOB"], "mixed_pass": os.environ.get("VECLANE_MIXED_PASS"),
       "role": "data", "rep": rep, "mode": "parallel" if os.environ.get("VECLANE_MIXED_PASS") else "calibration",
       "outcome": "reached", "recall10": 0.99, "qps": 100.0, "p50_ms": 1.0, "p99_ms": 2.0, "build_s": 1.0, "ingest_s": 1.0, "index_s": 1.0}
if kind in ("load", "cell", "query"):
    row.update(outcome="over cap", cap_scope=kind, cap_s=3600, error="passed its limit")
if kind == "served oom":
    row.update(outcome="error", error="ConnectionError: the server is gone", server_oom_killed=True)
if kind == "crash":
    row.update(outcome="error", error="boom")
if kind == "fills":  # the server fills a limit below the cap and the run still answers
    row["container_peak_mib"] = 0.97 * limit if limit < 8000 else 300.0
if kind == "ok":
    row["container_peak_mib"] = 300.0  # no cgroup here: an answering run's reading
elif os.environ.get("CONTAINER_PEAK"):
    row["container_peak_mib"] = float(os.environ["CONTAINER_PEAK"])
with open(out, "a") as f:
    f.write(json.dumps(row) + "\n")
"""


def _vector(tmp_path, monkeypatch, kind, arm="sqlite_vec1"):
    """A vector lane of two cells whose `arm` cell ends as `kind` in every run."""
    import vector_lane.__main__ as vm
    from vector_lane import containers, queue_run
    from vector_lane import schedule as vs

    bad = f"{arm}/sift1m"
    sched = vs.build_schedule(list(dict.fromkeys(["sqlite_vec1/sift1m", bad, "humemdb/sift1m"])))
    if kind == "slow":
        sched["run_cap_s"] = 1
    (tmp_path / "vs.json").write_text(json.dumps(sched))
    argv = ["run-plan", "--data-root", str(tmp_path), "--schedule", str(tmp_path / "vs.json"), "--no-cgroup"]
    argv += ["--out-dir", str(tmp_path / "vout"), "--phase", "queue", "--run-name", "t"]
    child = tmp_path / "child.py"
    child.write_text(CHILD)

    def argv_for_of(a, spec, base, calibration):
        out = base[base.index("--out") + 1]

        def argv_for(job):
            mine = kind if job["cell"].startswith(bad) else "ok"
            return [sys.executable, str(child), mine, out, str(job["rep"])]

        return argv_for

    real = queue_run.queue_hooks

    def hooks(*a, **k):
        k.update(gate=lambda: (True, 40.0), temp_now=lambda: 40.0, taskset=False, read_stat=lambda: "cpu0 1 0 0 1\n")
        return real(*a, **k)

    monkeypatch.setattr(queue_run, "queue_hooks", hooks)
    monkeypatch.setattr(vm, "timed_argv_for", argv_for_of)
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])
    monkeypatch.setattr(
        memory_peak, "ended_for_memory", lambda rc, peak, limit, flagged=False: flagged or rc in (-9, 137)
    )
    monkeypatch.setattr(mp.driver, "QUEUE_POLL_S", 0.01)
    monkeypatch.setattr(mp, "check_env", lambda lanes: None)
    return mp.VectorLane("vector", vm.parser().parse_args(argv), vm), bad


@pytest.mark.parametrize("kind", ["load", "cell", "query", "slow", "oom", "served oom"])
def test_a_vector_calibration_run_that_ended_censored_is_finished_and_the_pass_shows_it(tmp_path, monkeypatch, kind):
    arm = "arcadedb_server" if kind == "served oom" else "sqlite_vec1"
    monkeypatch.setenv("MMDB_HARNESS_COMMIT", "0" * 40)
    lane, bad = _vector(tmp_path, monkeypatch, kind, arm)
    work = str(tmp_path / "mixed")
    peaks = mp.calibrate_all([lane], cfg(), log=lambda *_: None, work=work)["vector"]
    cap = lane.a.mem_gib * 1024
    outcome = {"slow": "did not finish", "oom": "out of memory", "served oom": "out of memory"}.get(kind, "over cap")
    assert peaks[bad] == cap  # no memory was read here: an out-of-memory run and an unread peak both keep the cap
    assert _marks(lane.a.out_dir) == {bad: outcome}

    queue, _ = mp.merge([lane], cfg(), {"vector": peaks})
    text = "\n".join(mp.balance_report(queue))
    assert "NOT AN ESTIMATE" not in text and "no logged calibration run" not in text

    monkeypatch.setattr(mp, "check_stores", lambda lanes: None)
    mp.mixed_pass([lane], cfg(), work, log=lambda *_: None, pass_id="p")
    lane.pass_id, lane.mixed_work = "p", work
    lane.analyze()
    with open(os.path.join(lane.a.out_dir, "verdict.json")) as f:
        cell = json.load(f)["cells"][bad]
    assert cell["outcome"] == outcome
    assert cell["outcomes"] == {outcome: 1} and cell["attempts"] == 1  # one run, counted once
    ran = [r for r in map(json.loads, open(os.path.join(lane.a.out_dir, "queue.jsonl"))) if r["cell"] == bad]
    assert len(ran) == 1  # the first run settles the cell


def test_a_served_vector_cell_over_its_limit_saves_its_server_peak(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTAINER_PEAK", "900")
    lane, bad = _vector(tmp_path, monkeypatch, "query", "arcadedb_server")
    assert mp.calibrate_all([lane], cfg(), log=lambda *_: None)["vector"][bad] == 900.0


def test_a_vector_calibration_run_that_crashed_stays_missing(tmp_path, monkeypatch):
    lane, bad = _vector(tmp_path, monkeypatch, "crash")
    with pytest.raises(sq.QueueError, match="calibration is incomplete") as e:
        mp.calibrate_all([lane], cfg(), log=lambda *_: None)
    assert mp.key("vector", bad) in str(e.value)


# ---------------------------------------------------------------- the whole path: served and embedded, first limit and lane cap, every ending

CAP, FIRST = 8000, 2000  # MiB: the lane cap and the first limit
CLIENT, SERVER = (
    500.0,
    700.0,
)  # what a run that fits uses: the client (and an embedded engine), and a server's container


def need(limit):
    return sq.need_mb(cfg(), limit)  # the limit with the margin, which the client's scope gets


def full_of(limit):
    return 0.97 * min(need(limit), CAP)  # a container's limit is never above the cap


# (served, ending) -> {limit: (saved peak, mark, what happens next)}. Next: "done" (nothing more), "cap" (runs at the cap), "repeat" (the queue runs it
# again at this limit; after three tries the cell goes to the cap, or at the cap it is listed). The same rows are the table in the PR.
S, E = CLIENT + SERVER, CLIENT
PATHS = {
    (True, "answered"): {FIRST: (S, None, "done"), CAP: (S, None, "done")},
    (False, "answered"): {FIRST: (E, None, "done"), CAP: (E, None, "done")},
    (True, "over cap"): {FIRST: (S, "over cap", "done"), CAP: (S, "over cap", "done")},
    (False, "over cap"): {FIRST: (E, "over cap", "done"), CAP: (E, "over cap", "done")},
    (True, "filled, then over cap"): {FIRST: (None, None, "cap"), CAP: ("filled", "over cap", "done")},
    (False, "filled, then over cap"): {FIRST: (None, None, "cap"), CAP: ("filled", "over cap", "done")},
    (True, "over cap, server peak unread"): {FIRST: (None, None, "cap"), CAP: (CAP, "over cap", "done")},
    (True, "out of memory"): {FIRST: (None, None, "cap"), CAP: (CAP, "out of memory", "done")},
    (False, "out of memory"): {FIRST: (None, None, "cap"), CAP: (CAP, "out of memory", "done")},
    (True, "crash"): {FIRST: (None, None, "repeat"), CAP: (None, None, "repeat")},
    (False, "crash"): {FIRST: (None, None, "repeat"), CAP: (None, None, "repeat")},
    (True, "over cap, outside load"): {FIRST: (None, None, "repeat"), CAP: (None, None, "repeat")},
    (False, "over cap, outside load"): {FIRST: (None, None, "repeat"), CAP: (None, None, "repeat")},
}
NEW = {  # added by the second review
    (True, "answered, server peak unread"): {FIRST: (None, None, "cap"), CAP: (CAP, None, "done")},
    (True, "over cap, server killed for memory"): {FIRST: (None, None, "cap"), CAP: (CAP, "out of memory", "done")},
}
CHANGES = {  # vector only: the changes run after the row of the search is written
    (True, "server killed in the changes"): {FIRST: (None, None, "cap"), CAP: (S, None, "done")},
}
# a run stopped from outside, whose server the kernel had killed for memory (#952): the flag is not on the row the run wrote, it is read from the container
MEM = {FIRST: (None, None, "cap"), CAP: (CAP, "out of memory", "done")}
OUTSIDE = {
    (True, "stopped by the driver, server killed for memory"): MEM,  # table lanes
    (True, "stopped by the cell's own cap, server killed for memory"): MEM,  # table lanes
    (True, "container removed by the cell, server killed for memory"): MEM,  # table lanes (the lifecycle kill life)
    (True, "stopped by the supervisor, server killed for memory"): MEM,  # vector lane
    (True, "stopped by the queue driver, server killed for memory"): MEM,  # vector lane
}
TABLE_ONLY, VECTOR_ONLY = (
    ("by the driver", "own cap", "removed by the cell"),
    ("by the supervisor", "by the queue driver"),
)
NOT_FINISHED = {
    (True, "not finished"): {FIRST: (S, "not finished", "done"), CAP: (S, "not finished", "done")},
    (False, "not finished"): {FIRST: (E, "not finished", "done"), CAP: (E, "not finished", "done")},
}
CASES = [
    (s, e, limit, want[limit])
    for (s, e), want in {**PATHS, **NEW, **CHANGES, **OUTSIDE, **NOT_FINISHED}.items()
    for limit in (FIRST, CAP)
]
IDS = [f"{'served' if s else 'embedded'}-{e}-{'first' if limit == FIRST else 'cap'}" for s, e, limit, _ in CASES]


def _want_peak(peak, served, limit):
    if peak != "filled":
        return peak
    return round(CLIENT + full_of(limit), 1) if served else round(0.97 * need(limit), 1)


def _lane_ending(lane, ending):
    if lane == "table" and ("changes" in ending or any(x in ending for x in VECTOR_ONLY)):
        pytest.skip("the table lanes have no changes after the row and no vector supervisor")
    if lane == "vector" and any(x in ending for x in TABLE_ONLY):
        pytest.skip("the table lanes' driver")


def _docker_of_a_killed_server(*args):
    """`table_driver._docker`: one container of the run is left, and the kernel had killed it for memory."""
    return {"ps": ["c1"], "inspect": ["true"]}.get(args[0], [])


def _stopped_run(tmp_path, monkeypatch, ending, limit, row):
    """The table lanes' own `Run.finish` over a run that was stopped: `row` is what the run had written so far."""
    for k in ("outcome", "valid", "metrics", "server_oom_killed", "server_mem_peak_mib"):  # none of these is on it
        row.pop(k, None)
    run = driver.Run.__new__(driver.Run)
    run.run_id, run.slot, run.slot_path = "rid", None, str(tmp_path / "rid.cap")
    run.out, run.err = str(tmp_path / "rid.out"), str(tmp_path / "rid.err")
    run.p = SimpleNamespace(returncode=-9, poll=lambda: -9)
    run.t0, run.t1, run.cpus, run.role, run.mode = 0.0, 1.0, "0-3", row["role"], row["mode"]
    run.cell, run.foreign0, run.limit_mb = dict(row), [], need(limit)
    run.extra = {"need_mb": need(limit), "peak_mb": float(limit)}
    run.watch = SimpleNamespace(peak_mib=CLIENT, split_mib={})
    over = {"outcome": "over cap", "cap_s": 300, "valid": True, "metrics": {}, "error": "one execution passed the cap"}
    present = _docker_of_a_killed_server
    if "by the driver" in ending:
        run.capped = 300.0
        (tmp_path / "rid.cap.partial").write_text(json.dumps(row))
    else:  # the cell's timer printed its row and exited at once, without the server's statistics
        (tmp_path / "rid.out").write_text("ROW " + json.dumps(dict(row, **over)) + "\n")
    if "removed by the cell" in ending:  # nothing is left for the driver to ask: the cell reads it as it removes it
        present = lambda *a: []  # noqa: E731
        from lifecycle_lane import lifecycle_served

        box = lifecycle_served.ServedContainer.__new__(lifecycle_served.ServedContainer)
        box.created, box.name = True, "c1"
        box.sh = lambda *a, **k: SimpleNamespace(returncode=0, stdout="abc true\n", stderr="")
        monkeypatch.setenv(core.CAP_SLOT_ENV, run.slot_path)
        box.remove()
        monkeypatch.delenv(core.CAP_SLOT_ENV)
    monkeypatch.setattr(driver, "_docker", present)
    monkeypatch.setattr(driver, "foreign_containers", lambda: [])
    return run


def _table_path(tmp_path, served, ending, limit, calibration=True, monkeypatch=None):
    cell = "sqlite/table_olap/tpch_small/q01@-"
    sch = {"classes": {cell: "light"}, "peaks_mb": {cell: CAP}}
    ctx = {"work": str(tmp_path), "claim_cpus": "0-3", "run_name": "r", "no_cgroup": True, "mem_gb": 24}
    start, finish = driver.lane_hooks(
        ctx, cfg(), sch, {cell: {"backend": "sqlite"}}, {cell: limit}, calibration=calibration, log=lambda *_: None
    )
    row = {"backend": "sqlite", "lane": "table_olap", "scale": "tpch_small", "workload": "q01", "durability_class": "-"}
    mode = "calibration" if calibration else "parallel"
    row.update(
        run="r",
        mode=mode,
        role="calibration" if calibration else "data",
        valid=True,
        metrics={},
        cgroup_peak_mib=CLIENT,
    )
    row.update(outcome="answered", engine_class="served" if served else "embedded", peak_mb=float(limit))
    if served:
        row["server_mem_peak_mib"] = SERVER
    if "over cap" in ending:
        row.update(outcome="over cap", cap_scope="query", cap_s=300, error="one query passed the cap")
    if ending.startswith("not finished"):
        row.update(outcome="not finished", error="not finished within 55 min")
    if "filled" in ending:
        row.update({"server_mem_peak_mib": full_of(limit)} if served else {"cgroup_peak_mib": 0.97 * need(limit)})
    if "unread" in ending:
        row["server_mem_peak_mib"] = None
    if "killed for memory" in ending:
        row["server_oom_killed"] = True
    if ending == "out of memory":
        row.pop("outcome")
        if served:
            row.update(outcome="error", server_oom_killed=True, server_mem_peak_mib=None, error="server is gone")
        else:
            row.update(invalid_reason="no row", error="child exit -9", cgroup_peak_mib=0.97 * need(limit), valid=False)
    if ending == "crash":
        row.pop("outcome")
        row.update(invalid_reason="no row", error="child exit 1", valid=False)
    if "outside load" in ending:
        row["foreign_containers"] = 1
    rec = {"worker": 0, "extra": False, "need_mb": need(limit), "overlaps": [], "busy_fraction": 0.0}
    rec.update(window=lambda a, b: ([], 0.0), throttle_reason=None)
    proc = SimpleNamespace(run=SimpleNamespace(finish=lambda ctx: dict(row), limit_mb=need(limit)))
    if ending.startswith(("stopped", "container removed")):
        proc = SimpleNamespace(run=_stopped_run(tmp_path, monkeypatch, ending, limit, row))
    reason = finish({"job": "c1", "cell": cell, "rep": 1, "block": 1}, proc, rec)
    if not calibration:
        (out,) = core.read_rows(str(tmp_path / "rows.jsonl"))
        settled = driver.have_settled(ctx, {cell}).get(cell)
        assert settled == rec.get("settled")  # a restart reads what the queue did
        return reason, out["outcome"], rec.get("settled")
    peak = driver.read_peaks(ctx, sch).get(cell)
    marks = _marks(str(tmp_path)) if (tmp_path / "peaks_censored.json").exists() else {}
    to_cap = limit < CAP and (cell in driver.calibration_went_over(ctx, sch, {cell: limit}) or peak is None)
    return reason, peak, marks.get(cell), to_cap


def _killed_server_docker(owner):
    """`containers._docker`: one container, owned by the process `owner`, that the kernel had killed for memory."""

    def docker(run, *args):
        if args[0] == "ps":
            return 0, f"c1\t{owner}\t1\n", ""
        return 0, "true\n" if args[0] == "inspect" else "", ""

    return docker


def _killed_by_the_supervisor(tmp_path, monkeypatch, partial, rows_path):
    """The vector lane's own `_record_killed` writes the row of the run into `rows_path`."""
    import vector_lane.__main__ as vm
    from vector_lane import containers

    monkeypatch.setattr(containers, "_docker", _killed_server_docker(4242))
    monkeypatch.setattr(containers, "labelled_volumes", lambda *a, **k: [])
    monkeypatch.setattr(containers, "OOM_KILLED", set())
    partial.pop("server_oom_killed", None)
    partial.pop("container_peak_mib", None)
    slot_path = str(tmp_path / "cell.cap")
    with open(slot_path + ".partial", "w") as f:
        json.dump(partial, f)
    os.remove(rows_path) if os.path.exists(rows_path) else None
    a = SimpleNamespace(arm="arcadedb_server", dataset="sift1m", rep=1, mode=partial["mode"], out=rows_path)
    slot = SimpleNamespace(overdue_entry=lambda grace: (0, 300.0), child_pid=4242)
    vm._record_killed(a, slot, slot_path)


def _stopped_at_the_run_cap(monkeypatch, client):
    """A real `_Child` that the queue stops at the run cap: the server is a grandchild's container."""
    from vector_lane import containers, covariates, queue_run

    monkeypatch.setattr(containers, "_docker", _killed_server_docker(4243))
    monkeypatch.setattr(containers, "_parent_of", lambda pid: {4243: 4242}.get(pid), raising=False)
    p = SimpleNamespace(pid=4242, returncode=None)
    p.poll = lambda: p.returncode
    monkeypatch.setattr(queue_run, "stop_group", lambda proc, wait_s=0: setattr(proc, "returncode", -15))
    child = queue_run._Child(
        p, covariates.parse_cpu_busy("cpu0 1 0 0 1\n"), 0, temp_of=lambda: 40.0, cap_s=-1.0, exec_id="e1"
    )
    child.poll()
    child.peak_mib = client
    return child


def _vector_path(tmp_path, monkeypatch, served, ending, limit, calibration=True):
    import vector_lane.__main__ as vm
    from vector_lane import changes, containers, covariates, queue_run

    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])
    cell = "arcadedb_server/sift1m" if served else "sqlite_vec1/sift1m"
    tag = "_CALIBRATION" if calibration else ""
    rows_path, log_path = str(tmp_path / f"rows{tag}.jsonl"), str(tmp_path / f"queue{tag}.jsonl")
    peaks_path = str(tmp_path / "peaks.json")
    a = SimpleNamespace(mem_gib=CAP / 1024)
    _, finish = queue_run.queue_hooks(
        cfg(),
        None,
        lambda: vm.read_rows(rows_path),
        log_path,
        gate=lambda: (True, 40.0),
        temp_now=lambda: 40.0,
        read_stat=lambda: "cpu0 1 0 0 1\n",
        throttle_voids=False,
        full_mb=CAP,
        calibration=calibration,
        after_run=(lambda job, record: vm.save_peaks_file(a, rows_path, log_path, peaks_path)) if calibration else None,
        **({"change_rows": lambda: vm.read_rows(changes.path_for(rows_path))} if "changes" in ending else {}),
    )
    mode = "calibration" if calibration else "parallel"
    row = {"exec_id": "e1", "job": "c1", "role": "data", "rep": 1, "mode": mode, "outcome": "reached"}
    if served:
        row["container_peak_mib"] = SERVER
    rc, client, timed_out = 0, CLIENT, False
    if "over cap" in ending:
        row.update(outcome="over cap", cap_scope="query", cap_s=3600, error="passed its limit")
    if ending.startswith("not finished"):  # stopped at the run cap; here the cell wrote its row as it closed
        timed_out, rc = True, -15
    if "filled" in ending:
        if served:
            row["container_peak_mib"] = full_of(limit)
        else:
            client = 0.97 * need(limit)
    if "unread" in ending:
        del row["container_peak_mib"]
    if "killed for memory" in ending:
        row["server_oom_killed"] = True
    if "changes" in ending:
        second = {"exec_id": "e1", "job": "c1", "outcome": "error", "server_oom_killed": True}
        with open(changes.path_for(rows_path), "w") as f:
            f.write(json.dumps(second) + "\n")
    if ending == "out of memory" and served:
        row.update(outcome="error", error="the server is gone", server_oom_killed=True)
        row.pop("container_peak_mib")
    elif ending == "out of memory":
        row, rc, client = None, -9, 0.97 * need(limit)
    if ending == "crash":
        row, rc = None, 1
    if row is not None:
        if "outside load" in ending:
            row["cpus_ok"] = False
        (tmp_path / f"rows{tag}.jsonl").write_text(json.dumps(row) + "\n")
    child = SimpleNamespace(exec_id="e1", timed_out=timed_out, stat_at=lambda t: None, temp0=40.0, temp_max=40.0)
    child.stat0 = covariates.parse_cpu_busy("cpu0 1 0 0 1\n")
    child.p, child.peak_mib = SimpleNamespace(returncode=rc), client
    if "by the supervisor" in ending:
        _killed_by_the_supervisor(tmp_path, monkeypatch, dict(row, outcome=None), rows_path)
    if "by the queue driver" in ending:
        (tmp_path / f"rows{tag}.jsonl").unlink()
        child = _stopped_at_the_run_cap(monkeypatch, client)
    rec = {"worker": 0, "cpus": "0-1", "need_mb": need(limit), "extra": False, "t0": 0.0, "t1": 1.0}
    rec.update(overlaps=[], busy_fraction=0.0, throttle_ms=None)
    reason = finish({"job": "c1", "cell": cell, "rep": 1, "block": 1}, child, rec)
    if not calibration:
        record = queue_run.read_log(log_path)[0]
        outcome = record["outcome"] or row["outcome"]
        if "by the supervisor" in ending:
            outcome = record["outcome"] or vm.read_rows(rows_path)[0]["outcome"]
        assert vm.valid_settled(rows_path, log_path).get(cell) == rec.get(
            "settled"
        )  # a restart reads what the queue did
        assert vm.valid_have(rows_path, log_path, False).get(cell, 0) == (0 if reason else 1)
        return reason, outcome, rec.get("settled")
    peak = json.load(open(peaks_path)).get(cell)
    marks = _marks(str(tmp_path)) if (tmp_path / "peaks_censored.json").exists() else {}
    to_cap = limit < CAP and (cell in vm.cells_over_first_limit(log_path, [cell], CAP) or peak is None)
    return reason, peak, marks.get(cell), to_cap


@pytest.mark.parametrize("lane", ["table", "vector"])
@pytest.mark.parametrize("served,ending,limit,want", CASES, ids=IDS)
def test_every_ending_of_a_calibration_run(tmp_path, monkeypatch, lane, served, ending, limit, want):
    peak, mark, after = want
    _lane_ending(lane, ending)
    if lane == "vector" and ending == "not finished":
        mark = "did not finish"  # the vector lane's word for it
    if lane == "table":
        reason, got_peak, got_mark, to_cap = _table_path(tmp_path, served, ending, limit, monkeypatch=monkeypatch)
    else:
        reason, got_peak, got_mark, to_cap = _vector_path(tmp_path, monkeypatch, served, ending, limit)
    again = reason is not None and not reason.startswith(sq.OVER_CAP_PREFIX)
    got = "repeat" if again else ("cap" if to_cap or reason is not None else "done")
    expected = _want_peak(peak, served, limit)
    assert (got_peak, got_mark, got) == (
        expected if expected is None else pytest.approx(expected, abs=0.1),
        mark,
        after,
    )


def test_the_first_step_of_a_vector_lane_that_filled_its_limit_runs_again_at_the_cap(tmp_path, monkeypatch):
    import vector_lane.__main__ as vm
    from vector_lane import queue_run

    monkeypatch.setenv("MMDB_HARNESS_COMMIT", "0" * 40)
    lane, bad = _vector(tmp_path, monkeypatch, "fills", "arcadedb_server")
    hooked = queue_run.queue_hooks
    monkeypatch.setattr(queue_run, "queue_hooks", lambda *a, **k: hooked(*a, **dict(k, cgroup=False)))
    lane.a.no_cgroup, lane.a.calibration_first_gb = False, 2
    os.makedirs(lane.a.out_dir, exist_ok=True)
    vm.calibrate_cells(lane.a, lane.sched, cfg(), lane.spec, [bad], {}, lane.peaks_path)
    assert lane.read_peaks()[bad] == 300.0  # the run at the cap, not the one that filled the 2 GiB


def test_a_single_table_lane_sends_a_served_cell_with_no_server_peak_to_the_cap(tmp_path, monkeypatch):
    lane, bad = _table(tmp_path, monkeypatch, "cell")
    monkeypatch.setattr(driver, "run_peak_mib", lambda r: None if core.row_key(r) == bad else 700.0)
    monkeypatch.setattr(driver, "client_scoped", lambda ctx: True)
    fake = driver.subprocess.Popen

    def with_pid(*a, **k):
        p = fake(*a, **k)
        p.pid = 0
        return p

    monkeypatch.setattr(driver.subprocess, "Popen", with_pid)
    lane.schedule["calibration_first_mb"] = 1024
    lane.setup()
    driver.calibrate(lane.ctx, cfg(), lane.schedule, lane.cbid, log=lambda *_: None)
    rows = [r for r in driver.calibration_rows(lane.ctx) if core.row_key(r) == bad]
    assert [r["peak_mb"] for r in rows] == [1024.0, lane.schedule["peaks_mb"][bad]]
    # an interrupted calibration: only the first step's run is on disk. The restart goes to the cap at once
    cap = lane.schedule["peaks_mb"][bad]
    path = os.path.join(lane.ctx["work"], "rows.jsonl")
    kept = [r for r in core.read_rows(path) if not (core.row_key(r) == bad and r["peak_mb"] == cap)]
    with open(path, "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in kept)
    peaks = os.path.join(lane.ctx["work"], "peaks.json")
    with open(peaks) as f:
        saved = {c: v for c, v in json.load(f).items() if c != bad}
    with open(peaks, "w") as f:
        json.dump(saved, f)
    driver.calibrate(lane.ctx, cfg(), lane.schedule, lane.cbid, log=lambda *_: None)
    rows = [r for r in driver.calibration_rows(lane.ctx) if core.row_key(r) == bad]
    assert [r["peak_mb"] for r in rows] == [1024.0, cap]


def test_a_server_that_dies_while_it_starts_leaves_no_container(monkeypatch):
    from vector_lane import containers, engines

    def run(argv, **k):
        if argv[1] == "port":
            raise engines.subprocess.CalledProcessError(1, argv)
        return SimpleNamespace(returncode=0, stdout="")

    gone = []
    monkeypatch.setattr(engines.subprocess, "run", run)
    monkeypatch.setattr(containers, "owner_labels", lambda: [])
    monkeypatch.setattr(containers, "remove", gone.append)
    spec = SimpleNamespace(run_id="x", container_memory=lambda: "1g", cpuset=None)
    with pytest.raises(engines.subprocess.CalledProcessError):
        engines.start_container(spec, "img", [1])
    assert gone == ["vector_lane-x"]


# a TIMED served run: (ending, the outcome its row has) below the cap goes to the cap; at the cap it is out of memory. A kill in the changes leaves the search's
# own outcome at the cap.
TIMED = ["over cap, server killed for memory", "not finished, server killed for memory", "server killed in the changes"]
TIMED += [e for _, e in OUTSIDE]


@pytest.mark.parametrize("lane", ["table", "vector"])
@pytest.mark.parametrize("limit", [FIRST, CAP], ids=["below", "cap"])
@pytest.mark.parametrize("ending", TIMED)
def test_a_timed_served_run_whose_server_was_killed_for_memory(tmp_path, monkeypatch, lane, limit, ending):
    _lane_ending(lane, ending)
    if lane == "table":
        reason, outcome, settled = _table_path(
            tmp_path, True, ending, limit, calibration=False, monkeypatch=monkeypatch
        )
    else:
        reason, outcome, settled = _vector_path(tmp_path, monkeypatch, True, ending, limit, calibration=False)
    if limit < CAP:  # run again at the full cap, nothing settled
        assert reason.startswith(sq.MEMORY_END_PREFIX) and settled is None
    elif "changes" in ending:  # the search answered at the cap: its row stands, the changes row says what happened
        assert (reason, outcome, settled) == (None, "reached", None)
    else:
        assert (reason, outcome, settled) == (None, "out of memory", "out of memory")


def test_the_changes_row_says_its_server_was_killed_for_memory(monkeypatch):
    from vector_lane import changes, containers, engines

    def fill(*a, **k):
        raise ConnectionError("the server is gone")

    monkeypatch.setattr(changes, "_fill", fill)
    monkeypatch.setattr(changes.limits.core, "publish_cap_row", lambda row: None)
    monkeypatch.setattr(changes.memory_peak, "container_peak_by_name_mib", lambda name: None)
    monkeypatch.setattr(containers, "OOM_KILLED", set())
    monkeypatch.setattr(containers, "note_oom", lambda name: containers.OOM_KILLED.add(name))
    engine = engines.ServedEngine.__new__(engines.ServedEngine)
    engine.name = "vector_lane-x"
    assert changes.run(engine, {"scale": "small"}, None, None, "")["server_oom_killed"] is True
    # killed before the changes started: the cell's own row says it, the changes row does not say it again
    assert "server_oom_killed" not in changes.run(engine, {"server_oom_killed": True}, None, None, "")


def test_a_restarted_vector_calibration_goes_straight_to_the_cap_for_a_cell_that_filled_the_first_limit(
    tmp_path, monkeypatch
):
    import vector_lane.__main__ as vm
    from vector_lane import queue_run

    monkeypatch.setenv("MMDB_HARNESS_COMMIT", "0" * 40)
    lane, bad = _vector(tmp_path, monkeypatch, "ok", "arcadedb_server")
    hooked = queue_run.queue_hooks
    monkeypatch.setattr(queue_run, "queue_hooks", lambda *a, **k: hooked(*a, **dict(k, cgroup=False)))
    lane.a.no_cgroup, lane.a.calibration_first_gb = False, 2
    os.makedirs(lane.a.out_dir, exist_ok=True)
    first = os.path.join(lane.a.out_dir, "queue_CALIBRATION.jsonl")
    with open(first, "w") as f:  # an interrupted calibration: the first run of the cell filled its 2 GiB
        f.write(
            json.dumps(
                {"job": "c000", "exec_id": "old", "cell": bad, "need_mb": 2100, "memory_peak_mib": 2090.0, "rc": 0}
            )
            + "\n"
        )
    vm.calibrate_cells(lane.a, lane.sched, cfg(), lane.spec, [bad], {}, lane.peaks_path)
    assert len(queue_run.read_log(first)) == 1 and lane.read_peaks()[bad] == 300.0


# ---------------------------------------------------------------- the untimed steps: load, check, qualify, the vector store build (#952)

# how the step ends -> the name of its record. A step runs at the full cap: no repeat, only the name.
STEP_ENDS = {
    "stopped at the cap": "over cap",
    "stopped at the cap, server killed for memory": "out of memory",
    "stopped at the cap, container removed by the step, server killed for memory": "out of memory",
    "failed, server killed for memory": "out of memory",
    "failed, own process killed for memory": "out of memory",
    "failed": None,  # no record: the step fails, as before
}


@pytest.fixture
def steps(monkeypatch):
    """Short limits, a `docker` that has one container `c1` (killed for memory when `server` is set), and the kernel's kill count of this process's cgroup."""
    import subprocess

    state = SimpleNamespace(server=False, kills=0)
    monkeypatch.setattr(core, "CAP_GRACE_S", 0.1)
    monkeypatch.setattr(core, "LOAD_CAP_S_BY_SIZE", {"small": 1})
    monkeypatch.setattr(core, "remove_server_detached", lambda eng: None)

    def run(argv, *a, **k):
        out = "true\n" if state.server and "inspect" in argv else "false\n"
        return subprocess.CompletedProcess(argv, 0, out, "")

    monkeypatch.setattr(memory_peak.subprocess, "run", run)
    monkeypatch.setattr(memory_peak, "oom_kill_count", lambda *a, **k: state.kills, raising=False)
    return state


def _body(tmp_path, steps, end):
    """What the step's own process does before it ends as `end`. It runs in a forked child: what it finds out goes through files and its exit code."""
    import time

    def body():
        core._begin_load()  # the step has touched its store, as `track_resources` says in a real load
        core.publish_cap_row({"key": "load", "cname": "c1"}, ".extra")
        if "removed by the step" in end:
            from table_lanes import table_engines

            table_engines._sh = lambda *a, **k: None
            table_engines.remove_container("c1")
        if end.startswith("stopped"):
            time.sleep(60)
        if "own process" in end:
            (tmp_path / "killed").write_text("x")
            os.kill(os.getpid(), signal.SIGKILL)
        return 1

    return body


def _run_step(tmp_path, monkeypatch, steps, step, end):
    steps.server = "server killed" in end
    if "own process" in end:
        monkeypatch.setattr(
            memory_peak, "oom_kill_count", lambda *a, **k: int((tmp_path / "killed").exists()), raising=False
        )
    store = str(tmp_path / "store")
    if step == "load":
        rc = core.load_supervised(str(tmp_path), "e", store, "small", _body(tmp_path, steps, end))
        path = core.load_over_cap_path(str(tmp_path), "e")
    else:
        rc = core.check_supervised(str(tmp_path), "integrity", "e", "small", _body(tmp_path, steps, end))
        path = core.check_over_cap_path(str(tmp_path), "integrity", "e")
    return rc, json.load(open(path)) if os.path.exists(path) else None


@pytest.mark.parametrize("step", ["load", "check"])
@pytest.mark.parametrize("end", list(STEP_ENDS))
def test_an_untimed_step_that_ended_for_memory_is_out_of_memory(tmp_path, monkeypatch, steps, step, end):
    rc, rec = _run_step(tmp_path, monkeypatch, steps, step, end)
    want = STEP_ENDS[end]
    if want is None:
        assert rc != 0 and rec is None
        return
    assert rc == 0 and rec["outcome"] == want
    if step == "load":  # every query of the engine shows it
        assert core.over_cap_form(str(tmp_path), "e")["outcome"] == want
        assert want in core.over_cap_notes(str(tmp_path))[1]


@pytest.mark.parametrize("server", [False, True], ids=["over cap", "server killed for memory"])
def test_a_query_of_the_check_stopped_at_its_cap(tmp_path, monkeypatch, steps, server):
    import time

    monkeypatch.setattr(memory_peak, "container_oom_killed", lambda *a, **k: (tmp_path / "dead").exists())

    fpath = str(tmp_path / "forms_e.json")

    def body():
        if os.path.exists(fpath):
            return 0
        core.arm_query("q1", "f", SimpleNamespace(cname="c1"), cap_s=0.2)
        if server:  # killed while this query runs
            (tmp_path / "dead").write_text("x")
        time.sleep(60)

    assert core.qualify_supervised(str(tmp_path), "e", fpath, body) == 0
    want = "out of memory" if server else "over cap"
    form = json.load(open(fpath))["q1"]
    assert form["outcome"] == want and form["tried"] == [{"form": "f", "status": want}]


@pytest.mark.parametrize("server", [False, True], ids=["over cap", "server killed for memory"])
def test_a_graph_query_stopped_at_its_cap(tmp_path, monkeypatch, steps, server):
    sys.path.insert(0, os.path.join(HERE, "graph_lanes"))
    import graph_cli

    steps.server = server
    a = SimpleNamespace(work=str(tmp_path), data_root=str(tmp_path), profile="micro", backend="e", cap_s=1)
    seen = tmp_path / "seen"

    def child(a):
        if seen.exists():
            os._exit(0)
        seen.write_text("x")
        with open(os.path.join(a.work, "qualify_resources_e.json"), "w") as f:
            json.dump({"cname": "c1"}, f)
        with open(os.path.join(a.work, "qualify_partial_e.json"), "w") as f:
            json.dump({"q1": [{"form": "f", "status": "over cap"}]}, f)
        os._exit(graph_cli.QUALIFY_CAPPED)

    monkeypatch.setattr(graph_cli, "_qualify_child", child)
    monkeypatch.setattr(graph_cli, "_release_killed", lambda a: None)
    assert graph_cli._qualify_loop(a) == 0
    with open(tmp_path / "qualify_partial_e.json") as f:
        assert json.load(f)["q1"][-1]["status"] == ("out of memory" if server else "over cap")


@pytest.mark.parametrize("server", [False, True], ids=["over cap", "server killed for memory"])
def test_a_vector_store_build_stopped_at_the_cap(tmp_path, monkeypatch, steps, server):
    import time

    from vector_lane import containers, limits

    def docker(run, *args):
        if args[0] == "ps":  # the build's own container appears while it runs; its owner is gone when it is asked
            return 0, "c1\t999999999\t1\n" if (tmp_path / "up").exists() else "", ""
        return 0, "true\n" if server and args[0] == "inspect" else "false\n", ""

    monkeypatch.setattr(containers, "_docker", docker)
    spec = SimpleNamespace(id="sift1m", size="small")

    def body():
        (tmp_path / "up").write_text("x")
        time.sleep(60)

    assert limits.build_supervised(str(tmp_path), "e", str(tmp_path / "store"), spec, body) == 0
    want = "out of memory" if server else "over cap"
    assert limits.over_cap_record(str(tmp_path), "e")["outcome"] == want


def test_a_graph_query_whose_form_ran_out_of_memory_is_out_of_memory():
    sys.path.insert(0, os.path.join(HERE, "graph_lanes"))
    import graph_cells

    eng = SimpleNamespace(FORMS={})
    prior = [{"form": "sql", "status": "out of memory"}]
    assert graph_cells.qualify_query(eng, "q", {}, {}, None, prior=prior)["outcome"] == "out of memory"
