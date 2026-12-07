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
    return sq.QueueConfig([f"{2 * i}-{2 * i + 1}" for i in range(n)], 10_000, 100)


def jobs_of(cells, per=1):
    return {"n_workers": 2, "needed": {c: per for c in cells}, "jobs": [{"job": f"q{i}", "cell": c, "rep": r, "block": 1}
                                                                       for i, (c, r) in enumerate((c, r) for r in range(1, per + 1) for c in cells)]}


def run(tmp_path, queue, argv_for, rows=None, **kw):
    log = str(tmp_path / "queue.jsonl")
    out = queue_run.run_queue_phase(cfg(), queue, {c: 100 for c in queue["needed"]}, argv_for, rows or (lambda: [{"job": j["job"], "outcome": "reached"} for j in queue["jobs"]]),
                                    log, gate=lambda: (True, 50.0), taskset=False, poll_s=0.02, read_stat=lambda: "cpu0 1 0 0 1\n", log=lambda *_: None, **kw)
    return out, [json.loads(x) for x in open(log)]


def test_every_run_is_logged_with_its_worker_overlaps_and_busy_share(tmp_path):
    q = jobs_of(["x/d1", "y/d2", "z/d3", "w/d4"])

    def argv_for(job):
        secs = {"x/d1": 0.1, "y/d2": 0.6, "z/d3": 0.4, "w/d4": 0.4}[job["cell"]]
        return [sys.executable, "-c", f"import time; time.sleep({secs})"]

    out, recs = run(tmp_path, q, argv_for)
    assert len(recs) == 4 and {r["worker"] for r in recs} == {0, 1} and {r["cpus"] for r in recs} == {"0-1", "2-3"}
    assert {"job", "cell", "cpus", "start", "end", "rc", "overlaps", "busy_fraction", "foreign_busy_cores", "gate_passed", "need_mb"} <= set(recs[0])
    by = {r["cell"]: r for r in recs}
    assert by["x/d1"]["busy_fraction"] > 0.9 and {o["cell"] for o in by["x/d1"]["overlaps"]} == {"y/d2"}
    # the last run has no neighbour for most of its time: it is not data
    assert min(r["busy_fraction"] for r in recs) < 0.9 and len(out["short"]) == 1


def test_no_row_makes_a_run_invalid(tmp_path):
    q = jobs_of(["x/d1", "y/d2"])
    out, _ = run(tmp_path, q, lambda job: [sys.executable, "-c", "pass"], rows=lambda: [])
    assert out["short"] == {"x/d1": 1, "y/d2": 1} and all(r["invalid_reason"] == "no row" for r in out["records"])


def test_each_cell_gets_its_worker_environment_and_cpus(tmp_path):
    out_file = tmp_path / "env.txt"
    code = ("import os; open(%r, 'a').write(os.environ['VECLANE_JOB'] + ' ' + os.environ['VECLANE_WORKER'] + ' ' + os.environ['VECLANE_CPUS'] + ' ' + os.environ['VECLANE_ROLE'] + chr(10))" % str(out_file))
    q = jobs_of(["x/d1", "y/d2"])
    run(tmp_path, q, lambda job: [sys.executable, "-c", code])
    lines = sorted(set(out_file.read_text().split("\n")) - {""})
    assert lines == ["q0 0 0-1 data", "q1 1 2-3 data"]


def test_verdict_command_reads_rows_and_queue_log_and_skips_stand_in_rows_and_runs_with_idle_workers(tmp_path, capsys):
    from vector_lane import __main__ as cli

    def row(mode, rep, role="data", pair=None, f=1.0, cell="pgvector/wiki768", start=100.0):
        arm, ds = cell.split("/")
        return {"backend": arm, "dataset": ds, "mode": mode, "rep": rep, "role": role, "pair": pair, "outcome": "reached",
                "p50_ms": 2.0 * f, "qps": 500.0 / f, "ingest_s": 10.0 * f, "index_s": 20.0 * f, "started_at": start,
                "ended_at": start + 10, "cpus_ok": True, "error": None}
    rows = [row("solo", i, f=1.0 + 0.001 * i) for i in (1, 2, 3)]
    rows += [dict(row("parallel", i, f=1.0 + 0.001 * i), job=f"q{i}") for i in range(1, 6)]
    rows += [dict(row("parallel", 1, role="standin", f=9.0), job="q90"), dict(row("parallel", 7, f=9.0), job="q91"), dict(row("parallel", 8, f=9.0), job="q92")]
    plog = [{"job": f"q{i}", "cell": "pgvector/wiki768", "busy_fraction": 1.0, "foreign_busy_cores": 0.0} for i in range(1, 6)]
    plog += [{"job": "q91", "cell": "pgvector/wiki768", "busy_fraction": 0.5, "foreign_busy_cores": 0.0}]    # not all workers busy: not data
    (tmp_path / "rows.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (tmp_path / "queue.jsonl").write_text("".join(json.dumps(r) + "\n" for r in plog))
    assert cli.main(["verdict", "--out-dir", str(tmp_path)]) == 0
    out = json.loads(capsys.readouterr().out)
    cell = out["cells"]["pgvector/wiki768"]
    assert cell["n_solo"] == 3 and cell["n_parallel"] == 5 and cell["verdict"] == "PASS"
    assert out["arms"]["pgvector"] == "PASS"


def test_study_script_parses_and_names_every_phase():
    import os
    import subprocess
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vector_lane", "study", "run_ab.sh")
    assert subprocess.run(["bash", "-n", path]).returncode == 0
    text = open(path, encoding="utf-8").read()
    for phase in ("plan)", "smoke)", "solo)", "anchors|queue)", "verdict)"):
        assert phase in text
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        copy = shutil.copy(path, d)
        res = subprocess.run(["bash", copy], env={"PATH": os.environ["PATH"], "MMDB_DATA": "/nonexistent", "OUT": "bogus",
                                                   "HOME": "/nonexistent-home"}, capture_output=True)
    assert res.returncode == 2 and b"unknown phase" in res.stderr
