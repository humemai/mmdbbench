"""humemai/mmdbbench#794: a calibration run that ENDED with a censored outcome (over a limit, not finished, out of memory at the lane cap) is a finished
calibration. It saves a peak with the outcome beside it, `calibrate` goes on, the queue holds the cell and the pass shows the outcome. A run that failed for
another reason (a crash, a wrong answer) stays missing. Fake children; no engine, no docker, nothing timed."""

import json
import os
import sys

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


@pytest.mark.parametrize("kind", ["load", "cell", "query", "not finished", "oom"])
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


@pytest.mark.parametrize("kind", ["crash", "wrong"])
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
row = {"exec_id": os.environ["VECLANE_EXEC"], "job": os.environ["VECLANE_JOB"], "mixed_pass": os.environ.get("VECLANE_MIXED_PASS"),
       "role": "data", "rep": rep, "mode": "parallel" if os.environ.get("VECLANE_MIXED_PASS") else "calibration",
       "outcome": "reached", "recall10": 0.99, "qps": 100.0, "p50_ms": 1.0, "p99_ms": 2.0, "build_s": 1.0, "ingest_s": 1.0, "index_s": 1.0}
if kind in ("load", "cell", "query"):
    row.update(outcome="over cap", cap_scope=kind, cap_s=3600, error="passed its limit")
if kind == "served oom":
    row.update(outcome="error", error="ConnectionError: the server is gone", server_oom_killed=True)
if kind == "crash":
    row.update(outcome="error", error="boom")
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
    arm = "pgvector" if kind == "served oom" else "sqlite_vec1"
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
    ran = [r for r in map(json.loads, open(os.path.join(lane.a.out_dir, "queue.jsonl"))) if r["cell"] == bad]
    assert len(ran) == 1  # the first run settles the cell


def test_a_served_vector_cell_over_its_limit_saves_its_server_peak(tmp_path, monkeypatch):
    monkeypatch.setenv("CONTAINER_PEAK", "900")
    lane, bad = _vector(tmp_path, monkeypatch, "query", "pgvector")
    assert mp.calibrate_all([lane], cfg(), log=lambda *_: None)["vector"][bad] == 900.0


def test_a_vector_calibration_run_that_crashed_stays_missing(tmp_path, monkeypatch):
    lane, bad = _vector(tmp_path, monkeypatch, "crash")
    with pytest.raises(sq.QueueError, match="calibration is incomplete") as e:
        mp.calibrate_all([lane], cfg(), log=lambda *_: None)
    assert mp.key("vector", bad) in str(e.value)
