"""vector_lane: the shared-queue driver, with fake cells that only sleep (humemai/mmdbbench#265, #378). No engine and nothing timed."""

import json
import sys

import pytest

from vector_lane import containers, queue_run


@pytest.fixture(autouse=True)
def _no_container_sweep(monkeypatch):
    """The cell and the pair driver sweep containers (containers.py); these tests touch no docker."""
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])


import shared_queue as sq


def cfg(n=2):
    return sq.QueueConfig(n, 2, f"0-{2 * n - 1}", 10_000, 100)


def jobs_of(cells, per=1):
    return {
        "n_workers": 2,
        "needed": {c: per for c in cells},
        "jobs": [
            {"job": f"q{i}", "cell": c, "rep": r, "block": 1}
            for i, (c, r) in enumerate((c, r) for r in range(1, per + 1) for c in cells)
        ],
    }


def run(tmp_path, queue, argv_for, rows=None, **kw):
    log = str(tmp_path / "queue.jsonl")

    def logged_rows():
        """a row for every run in the queue log (the top-up runs have jobs of their own)"""
        try:
            return [
                {"job": json.loads(x)["job"], "exec_id": json.loads(x)["exec_id"], "outcome": "reached"}
                for x in open(log)
                if x.strip()
            ]
        except FileNotFoundError:
            return []

    kw.setdefault("throttle_ms", lambda: 0)  # not the counter of this machine: a hot laptop would void the fake runs
    out = queue_run.run_queue_phase(
        cfg(),
        queue,
        {c: 100 for c in queue["needed"]},
        argv_for,
        rows or logged_rows,
        log,
        gate=lambda: (True, 50.0),
        taskset=False,
        poll_s=0.02,
        read_stat=lambda: "cpu0 1 0 0 1\n",
        log=lambda *_: None,
        **kw,
    )
    return out, [json.loads(x) for x in open(log)]


def test_every_run_is_logged_with_its_worker_overlaps_and_busy_share(tmp_path):
    q = jobs_of(["x/d1", "y/d2", "z/d3", "w/d4"])

    def argv_for(job):
        secs = {"x/d1": 0.1, "y/d2": 0.6, "z/d3": 0.4, "w/d4": 0.4}[job["cell"]]
        return [sys.executable, "-c", f"import time; time.sleep({secs})"]

    out, recs = run(tmp_path, q, argv_for)
    assert len(recs) >= 4 and {r["worker"] for r in recs} == {0, 1} and {r["cpus"] for r in recs} == {"0-3"}
    assert {
        "job",
        "cell",
        "cpus",
        "start",
        "end",
        "rc",
        "overlaps",
        "busy_fraction",
        "foreign_busy_cores",
        "gate_passed",
        "need_mb",
    } <= set(recs[0])
    by = {}
    for r in recs:
        by.setdefault(r["cell"], r)  # the first run of each cell, before any top-up
    assert by["x/d1"]["busy_fraction"] > 0.9 and {o["cell"] for o in by["x/d1"]["overlaps"]} == {"y/d2"}
    # the last run has no neighbour for most of its time: the share is recorded, it is not a verdict, and the pass adds no filler runs
    assert out["short"] == {} and out["topups"] == [] and min(r["busy_fraction"] for r in recs) < 0.9


def test_no_row_makes_a_run_invalid(tmp_path):
    q = jobs_of(["x/d1", "y/d2"])
    out, _ = run(tmp_path, q, lambda job: [sys.executable, "-c", "pass"], rows=lambda: [])
    assert out["short"] == {"x/d1": 1, "y/d2": 1} and all(r["invalid_reason"] == "no row" for r in out["records"])
    # three runs invalid for their own reason: no more runs of that cell; the other cell then has no neighbour to run beside, so the pass gives up on it
    assert (
        out["broken"]
        and all(v == ["no row"] * 3 for v in out["broken"].values())
        and set(out["broken"]) | set(out["stopped"]) == {"x/d1", "y/d2"}
    )


@pytest.mark.parametrize("reservation,limit", [(512, 512), (1124, 768)])
def test_scoped_vector_budget_and_invalid_attempt_on_resume(tmp_path, monkeypatch, reservation, limit):
    from vector_lane import __main__ as cli

    env_key = queue_run.hostjob.DRIVER_SCOPE_ENV
    monkeypatch.setenv(env_key, "inherited.scope")
    launches = []
    monkeypatch.setattr(queue_run.subprocess, "Popen", lambda argv, env, **kw: launches.append((argv, env)))
    rows = []
    log = tmp_path / "queue.jsonl"
    job = dict(jobs_of(["x/d1"])["jobs"][0], worker=0)

    def hooks(scoped):
        return queue_run.queue_hooks(
            cfg(),
            lambda j: ["fake"],
            lambda: rows,
            log,
            gate=lambda: (True, 45),
            cgroup=scoped,
            full_mb=768,
            temp_now=lambda: 45,
            read_stat=lambda: "cpu0 1 0 0 1\n",
        )

    unscoped, _ = hooks(False)
    unscoped(job, "0-3", reservation)
    assert env_key not in launches[-1][1]
    start, finish = hooks(True)
    child = start(job, "0-3", reservation)
    argv, env = launches[-1]
    scope = "mmdb-vl-" + child.exec_id
    assert "--unit=" + scope in argv and env[env_key] == scope + ".scope"
    assert f"MemoryMax={limit}M" in argv and env["VECLANE_MEM_LIMIT_MB"] == str(limit)
    assert "CPUQuota=200%" in argv and "CPUQuotaPeriodSec=10ms" in argv
    assert env["MMDB_HELPER_CPUS"] == "0-3"
    rows.append(
        dict(exec_id=child.exec_id, outcome="error", mode="parallel", invalid_reason=sq.DRIVER_BUDGET, cpus_ok=False)
    )
    child.peak_mib = limit
    child.p = type("Proc", (), {"returncode": 1})()
    child.timed_out = reservation > limit
    rec = dict(
        worker=0, cpus="0-3", need_mb=reservation, extra=False, t0=0, t1=1, overlaps=[], busy_fraction=1, throttle_ms=0
    )
    assert finish(job, child, rec) == sq.DRIVER_BUDGET
    records = queue_run.read_log(log)
    assert records[0]["invalid_reason"] == sq.DRIVER_BUDGET
    assert not records[0]["timeout"] and not records[0].get("memory_end") and not records[0]["outcome"]
    assert "settled" not in rec
    assert queue_run.learn_peaks(records, rows, full_mb=768) == {}
    path = tmp_path / "rows.jsonl"
    path.write_text(json.dumps(rows[0]) + "\n")
    assert cli.valid_have(path, log, False) == {} and cli.valid_settled(path, log) == {}


@pytest.mark.parametrize("reason,expected", [(sq.DRIVER_BUDGET, "not run"), ("error", "broken")])
def test_verdict_distinguishes_driver_failures_from_engine_errors(tmp_path, capsys, reason, expected):
    from vector_lane import __main__ as cli

    cid = "humemdb/sift1m"
    control = {"cell": cid, "copy": cid + "@aa"}
    (tmp_path / "queue.json").write_text(json.dumps({"control": control}))
    with (tmp_path / "rows.jsonl").open("w") as rows, (tmp_path / "queue.jsonl").open("w") as log:
        for i in range(sq.MAX_OWN_INVALID):
            row = dict(job=f"q{i}", mode="parallel", outcome="error", invalid_reason=reason)
            print(json.dumps(row), file=rows)
            print(json.dumps(dict(job=row["job"], cell=cid, foreign_busy_cores=0)), file=log)
    cli.main(["verdict", "--out-dir", str(tmp_path)])
    cell = json.loads(capsys.readouterr().out)["cells"][cid]
    assert cell["attempts"] == sq.MAX_OWN_INVALID and cell["outcome"] == expected


def test_each_cell_gets_its_worker_environment_and_cpus(tmp_path):
    out_file = tmp_path / "env.txt"
    code = (
        "import os; open(%r, 'a').write(os.environ['VECLANE_JOB'] + ' ' + os.environ['VECLANE_WORKER'] + ' ' + os.environ['VECLANE_CPUS'] + ' ' + os.environ['VECLANE_ROLE'] + chr(10))"
        % str(out_file)
    )
    q = jobs_of(["x/d1", "y/d2"])
    run(tmp_path, q, lambda job: [sys.executable, "-c", code])
    lines = sorted(set(out_file.read_text().split("\n")) - {""})
    assert {"q0 0 0-3 data", "q1 1 0-3 data"} <= set(
        lines
    )  # a run that lost its neighbour is topped up, so there can be more lines


def test_verdict_command_reads_rows_by_queue_cell_and_skips_stand_in_rows_and_runs_with_idle_workers(tmp_path, capsys):
    from vector_lane import __main__ as cli

    def row(rep, job, role="data", f=1.0, cell="pgvector/wiki768"):
        arm, ds = cell.split("/")
        return {
            "backend": arm,
            "dataset": ds,
            "mode": "parallel",
            "rep": rep,
            "role": role,
            "job": job,
            "outcome": "reached",
            "p50_ms": 2.0 * f,
            "qps": 500.0 / f,
            "ingest_s": 10.0 * f,
            "index_s": 20.0 * f,
            "cpus_ok": True,
            "error": None,
        }

    ctl, copy = "sqlite_vec1/sift1m", "sqlite_vec1/sift1m@aa"
    jobs = [{"job": f"q{i}", "cell": "pgvector/wiki768", "rep": i, "block": 1} for i in range(1, 6)]
    jobs += [{"job": f"a{i}", "cell": ctl, "rep": i, "block": 1} for i in range(1, 6)] + [
        {"job": f"b{i}", "cell": copy, "rep": i, "block": 1} for i in range(1, 6)
    ]
    jobs += [{"job": "q91", "cell": "pgvector/wiki768", "rep": 6, "block": 2}]
    rows = [row(i, f"q{i}", f=1.0 + 0.001 * i) for i in range(1, 6)]
    rows += [row(i, f"a{i}", f=1.0 + 0.001 * i, cell=ctl) for i in range(1, 6)] + [
        row(i, f"b{i}", f=1.0 + 0.001 * i, cell=ctl) for i in range(1, 6)
    ]
    rows += [row(1, "q90", role="standin", f=9.0), row(6, "q91", f=9.0)]
    plog = [
        {"job": j["job"], "cell": j["cell"], "busy_fraction": 1.0, "foreign_busy_cores": 0.0}
        for j in jobs
        if j["job"] != "q91"
    ]
    plog += [
        {"job": "q91", "cell": "pgvector/wiki768", "busy_fraction": 0.5, "foreign_busy_cores": 0.0}
    ]  # not all workers busy: not data
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in plog))
    (tmp_path / "queue.json").write_text(json.dumps({"jobs": jobs, "control": {"cell": ctl, "copy": copy}}))
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    cell = out["cells"]["pgvector/wiki768"]
    assert (
        cell["n"] == 5
        and cell["attempts"] == 6
        and out["cells"][copy]["n"] == 5
        and out["aa_control"]["verdict"] == "PASS"
    )


def test_verdict_reads_top_up_jobs_from_the_logged_records(tmp_path, capsys):
    from vector_lane import __main__ as cli

    ctl, copy = "sqlite_vec1/sift1m", "sqlite_vec1/sift1m@aa"

    def row(job, cell="pgvector/wiki768", f=1.0):
        arm, ds = cell.split("/")
        return {
            "backend": arm,
            "dataset": ds,
            "mode": "parallel",
            "rep": 1,
            "role": "data",
            "job": job,
            "outcome": "reached",
            "p50_ms": 2.0 * f,
            "qps": 500.0 / f,
            "ingest_s": 10.0,
            "index_s": 20.0,
            "cpus_ok": True,
            "error": None,
        }

    ids = ["q1", "q2", "q3", "q4", "t1-000"]  # the fifth valid run is a top-up job that the first queue never had
    plog = [
        {"job": j, "cell": "pgvector/wiki768", "busy_fraction": 1.0, "foreign_busy_cores": 0.0, "start": float(i)}
        for i, j in enumerate(ids)
    ]
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(row(j)) + "\n" for j in ids))
    (tmp_path / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in plog))
    (tmp_path / "queue.json").write_text(
        json.dumps({"jobs": [{"job": "q1", "cell": "pgvector/wiki768"}], "control": {"cell": ctl, "copy": copy}})
    )
    (tmp_path / "result.json").write_text(json.dumps({"short": {}, "broken": {"x/y": ["a", "b", "c"]}, "stopped": {}}))
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["cells"]["pgvector/wiki768"]["n"] == 5 and out["pass"]["broken"] == {"x/y": ["a", "b", "c"]}


def _cell_runs_verdict(tmp_path, capsys, factors, exec_ids=False):
    """The verdict of one cell whose valid runs finish in the order of `factors` (the run figure is p50 times the factor), under the saved rule 3 runs, 5 on a spread over 5 percent."""
    from vector_lane import __main__ as cli

    ctl, copy, cell = "sqlite_vec1/sift1m", "sqlite_vec1/sift1m@aa", "pgvector/wiki768"
    ids = [f"q{i}" for i in range(len(factors))]
    rows = [
        {
            "backend": "pgvector",
            "dataset": "wiki768",
            "mode": "parallel",
            "rep": 1,
            "role": "data",
            "job": j,
            **({"exec_id": f"x-{j}"} if exec_ids else {}),
            "outcome": "reached",
            "p50_ms": 2.0 * f,
            "qps": 500.0 / f,
            "ingest_s": 10.0 * f,
            "index_s": 20.0 * f,
            "cpus_ok": True,
            "error": None,
        }
        for j, f in zip(ids, factors)
    ]
    plog = [
        {
            "job": j,
            **({"exec_id": f"x-{j}"} if exec_ids else {}),
            "cell": cell,
            "busy_fraction": 1.0,
            "foreign_busy_cores": 0.0,
            "start": 0.0,
            "end": 10.0 + i,
        }
        for i, j in enumerate(ids)
    ]
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in plog))
    (tmp_path / "queue.json").write_text(
        json.dumps(
            {
                "jobs": [],
                "control": {"cell": ctl, "copy": copy},
                "needed": {cell: 3},
                "needed_spread": 5,
                "spread_limit": 0.05,
            }
        )
    )
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    return json.loads(capsys.readouterr().out)["cells"][cell]


def test_a_figure_uses_exactly_the_first_3_runs_when_they_spread_by_at_most_5_percent(tmp_path, capsys):
    """#731: the first 3 valid runs spread by 2 percent and a 4th valid run finished after them (a spare): the figure is over 3 and names them."""
    c = _cell_runs_verdict(tmp_path, capsys, [1.00, 1.01, 1.02, 3.0])
    assert c["n"] == 3 and c["n_valid"] == 4 and c["runs_used"] == ["q0", "q1", "q2"]


def test_runs_used_names_the_executions_when_the_rows_carry_them(tmp_path, capsys):
    """#733: a restart of a pass gives a job id again, so runs_used names the execution (`exec_id`) when the row has one."""
    c = _cell_runs_verdict(tmp_path, capsys, [1.00, 1.01, 1.02, 3.0], exec_ids=True)
    assert c["runs_used"] == ["x-q0", "x-q1", "x-q2"]


def test_a_figure_uses_the_first_5_runs_when_the_first_3_spread_by_more_than_5_percent(tmp_path, capsys):
    c = _cell_runs_verdict(tmp_path, capsys, [1.00, 1.04, 1.08, 1.0, 1.0, 9.0])
    assert c["n"] == 5 and c["n_valid"] == 6 and c["runs_used"] == ["q0", "q1", "q2", "q3", "q4"]
    short = _cell_runs_verdict(
        tmp_path, capsys, [1.00, 1.04, 1.08, 1.0]
    )  # 4 of the 5 owed: the 4 there are, none dropped
    assert short["n"] == 4 and short["runs_used"] == ["q0", "q1", "q2", "q3"]


def test_the_first_runs_are_those_that_finished_first_not_those_that_started_first(tmp_path, capsys):
    from vector_lane import __main__ as cli

    ctl, copy, cell = "sqlite_vec1/sift1m", "sqlite_vec1/sift1m@aa", "pgvector/wiki768"
    row = lambda j, f: {  # noqa: E731
        "backend": "pgvector", "dataset": "wiki768", "mode": "parallel", "rep": 1, "role": "data", "job": j, "outcome": "reached",
        "p50_ms": 2.0 * f, "qps": 500.0 / f, "ingest_s": 10.0, "index_s": 20.0, "cpus_ok": True, "error": None,
    }  # fmt: skip
    # q0 started first and finished last: the 3 that finished first (q1, q2, q3) are the figure
    fin = {"q0": 40.0, "q1": 11.0, "q2": 12.0, "q3": 13.0}
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(row(j, 1.0 if j != "q0" else 9.0)) + "\n" for j in fin))
    (tmp_path / "queue.jsonl").write_text(
        "".join(
            json.dumps(
                {"job": j, "cell": cell, "busy_fraction": 1.0, "foreign_busy_cores": 0.0, "start": float(k), "end": e}
            )
            + "\n"
            for k, (j, e) in enumerate(fin.items())
        )
    )
    (tmp_path / "queue.json").write_text(
        json.dumps(
            {
                "jobs": [],
                "control": {"cell": ctl, "copy": copy},
                "needed": {cell: 3},
                "needed_spread": 5,
                "spread_limit": 0.05,
            }
        )
    )
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["cells"][cell]["runs_used"] == ["q1", "q2", "q3"]


def test_the_record_of_a_run_has_the_covariates_of_the_study(tmp_path):
    q = jobs_of(["x/d1", "y/d2"])
    out, recs = run(tmp_path, q, lambda job: [sys.executable, "-c", "import time; time.sleep(0.2)"])
    r = recs[0]
    assert {
        "host_co_runners",
        "cores_used",
        "memory_peak_mib",
        "pkg_temp_start_c",
        "pkg_temp_max_c",
        "pkg_temp_end_c",
        "throttle_ms",
        "timeout",
        "outcome",
    } <= set(r)
    assert r["cores_used"] == r["cpus"] and r["timeout"] is False and r["outcome"] is None


def test_a_run_over_the_limit_is_stopped_logged_as_over_the_limit_and_its_cell_is_not_run_again(tmp_path):
    q = jobs_of(["x/d1", "y/d2"])
    out, recs = run(tmp_path, q, lambda job: [sys.executable, "-c", "import time; time.sleep(30)"], cap_s=0.3)
    # a run that hits the cap is a finished run with no figure (#878): it counts, it is not repeated, the cell shows `did not finish`
    assert (
        len(recs) == 2
        and all(r["timeout"] and r["outcome"] == "did not finish" for r in recs)
        and not out["broken"]
        and not out["short"]
    )
    assert all(r["valid"] for r in out["records"])  # finished runs


def test_study_script_parses_and_names_every_phase():
    import os
    import subprocess

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vector_lane", "study", "run_ab.sh")
    assert subprocess.run(["bash", "-n", path]).returncode == 0
    text = open(path, encoding="utf-8").read()
    for phase in ("plan)", "smoke)", "queue|calibrate|dryrun)", "verdict)"):
        assert phase in text
    import shutil
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        copy = shutil.copy(path, d)
        res = subprocess.run(
            ["bash", copy],
            env={"PATH": os.environ["PATH"], "MMDB_DATA": "/nonexistent", "OUT": "bogus", "HOME": "/nonexistent-home"},
            capture_output=True,
        )
    assert res.returncode == 2 and b"unknown phase" in res.stderr


def _row(execid, job, cell, mixed=None, **kw):
    arm, ds = cell.split("/")
    r = {
        "backend": arm,
        "dataset": ds,
        "mode": "parallel",
        "role": "data",
        "job": job,
        "outcome": "reached",
        "p50_ms": 2.0,
        "qps": 500.0,
        "ingest_s": 10.0,
        "index_s": 20.0,
        "cpus_ok": True,
        "error": None,
    }
    if execid:
        r["exec_id"] = execid
    if mixed:
        r["mixed_pass"] = mixed
    return r | kw


def _rec(execid, job, cell, mixed=None, start=0.0):
    r = {"job": job, "cell": cell, "busy_fraction": 1.0, "foreign_busy_cores": 0.0, "start": start}
    if execid:
        r["exec_id"] = execid
    if mixed:
        r["mixed_pass"] = mixed
    return r


def _write(tmp_path, rows, recs):
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))


def test_two_passes_in_one_folder_never_join_a_row_to_the_other_passes_record(tmp_path, capsys):
    from vector_lane import __main__ as cli

    ctl = {"cell": "sqlite_vec1/sift1m", "copy": "sqlite_vec1/sift1m@aa"}
    (tmp_path / "queue.json").write_text(json.dumps({"control": ctl}))
    # both passes give the job id q0000 to different cells
    rows = [_row("ea", "q0000", "pgvector/wiki768", "A"), _row("eb", "q0000", "qdrant/wiki768", "B")]
    recs = [_rec("ea", "q0000", "pgvector/wiki768", "A"), _rec("eb", "q0000", "qdrant/wiki768", "B")]
    _write(tmp_path, rows, recs)
    seen = {}
    for pid in ("A", "B"):
        assert cli.main(["verdict", "--out-dir", str(tmp_path), "--pass-id", pid]) == 0
        seen[pid] = json.loads(capsys.readouterr().out)["cells"]
    assert {c for c in seen["A"] if not c.endswith("@aa")} == {
        "pgvector/wiki768"
    }  # the control copy is listed too (#878)
    assert {c for c in seen["B"] if not c.endswith("@aa")} == {"qdrant/wiki768"}
    assert seen["A"]["pgvector/wiki768"]["n"] == 1 and seen["B"]["qdrant/wiki768"]["n"] == 1
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0  # standalone: neither pass
    assert {c for c in json.loads(capsys.readouterr().out)["cells"] if not c.endswith("@aa")} == set()
    # the restart count joins by pass and execution too
    assert cli.valid_have(str(tmp_path / "rows.jsonl"), str(tmp_path / "queue.jsonl"), False, mixed_pass="A") == {
        "pgvector/wiki768": 1
    }
    assert cli.valid_have(str(tmp_path / "rows.jsonl"), str(tmp_path / "queue.jsonl"), False, mixed_pass="B") == {
        "qdrant/wiki768": 1
    }


def test_a_restart_does_not_credit_a_run_that_wrote_no_row_with_an_earlier_row(tmp_path):
    from vector_lane import __main__ as cli

    # one pass: the first attempt of q0003 wrote its row; its restart (same job id, a new execution) ended without one
    _write(
        tmp_path,
        [_row("e1", "q0003", "pgvector/wiki768")],
        [_rec("e1", "q0003", "pgvector/wiki768"), _rec("e2", "q0003", "pgvector/wiki768", start=5.0)],
    )
    assert cli.valid_have(str(tmp_path / "rows.jsonl"), str(tmp_path / "queue.jsonl"), False) == {"pgvector/wiki768": 1}
    # rows and records from before the execution id are still read, joined by their job id
    _write(tmp_path, [_row(None, "q1", "pgvector/wiki768")], [_rec(None, "q1", "pgvector/wiki768")])
    assert cli.valid_have(str(tmp_path / "rows.jsonl"), str(tmp_path / "queue.jsonl"), False) == {"pgvector/wiki768": 1}


def test_a_child_that_writes_no_row_is_a_failed_attempt_even_when_an_earlier_row_has_its_job_id(tmp_path):
    q = jobs_of(["x/d1", "y/d2"])
    earlier = [{"job": j["job"], "exec_id": "from-an-earlier-pass", "outcome": "reached"} for j in q["jobs"]]
    out, recs = run(tmp_path, q, lambda job: [sys.executable, "-c", "pass"], rows=lambda: earlier)
    assert out["short"] == {"x/d1": 1, "y/d2": 1} and all(r["invalid_reason"] == "no row" for r in out["records"])


def test_a_failed_end_read_of_the_throttle_counter_stays_not_measured_and_a_later_sample_does_not_void_the_run(
    tmp_path,
):
    """#615: when the queue cannot read the counter at a run's end, the record has no figure (None) and the 3 percent bound does not apply. A counter that
    moved during cleanup (500 ms after a 0.2 s run) must not be charged to the run by a read inside `finish`."""
    done = tmp_path / "done"
    reads = []

    def counter():
        if not done.exists():
            return 0  # the start of the run
        reads.append(1)
        return (
            None if len(reads) == 1 else 500
        )  # the end read fails; a later read sees a throttle that landed during cleanup

    q = jobs_of(["x/d1"])

    def argv(job):
        return [sys.executable, "-c", f"import time; time.sleep(0.2); open({str(done)!r}, 'w').close()"]

    out, recs = run(tmp_path, q, argv, throttle_ms=counter)
    assert recs[0]["throttle_ms"] is None
    assert not out["broken"] and out["valid"] == {"x/d1": 1}


@pytest.mark.parametrize("throttle_voids", [False, True])
def test_a_throttled_calibration_run_is_valid_and_logs_its_share_a_throttled_data_run_is_not(tmp_path, throttle_voids):
    """#755: a calibration block (`throttle_voids=False`) only measures memory peaks, so heat is recorded (`throttle_ms`, `throttle_share` in the queue
    log) and is never a reason: `verdict.run_valid` must not apply the bound on its own either. A data run over the bound stays invalid."""
    done = tmp_path / "done"

    def counter():
        return 10_000 if done.exists() else 0  # 10 s throttled over a run of about 0.2 s: far over the bound

    q = jobs_of(["x/d1"])

    def argv(job):
        return [sys.executable, "-c", f"import time; time.sleep(0.2); open({str(done)!r}, 'w').close()"]

    out, recs = run(tmp_path, q, argv, throttle_ms=counter, throttle_voids=throttle_voids)
    assert recs[0]["throttle_ms"] == 10_000 and recs[0]["throttle_share"] > 0.03
    if throttle_voids:
        first = out["records"][0]  # the top-up after it sees no new throttle and is valid
        assert not first["valid"] and first["invalid_reason"].startswith("throttled")
    else:
        assert out["valid"] == {"x/d1": 1} and not out["broken"]
