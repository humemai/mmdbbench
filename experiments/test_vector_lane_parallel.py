"""vector_lane: the packing of the parallel whole-host study (PREREG section 12): memory sum, disjoint cores, stop at 5 valid, the
permutation, the run cap, the A/A control in the queue and the dry run (humemai/mmdbbench#331, #378). Fake runs on a virtual clock; no engine."""
import json
import os
import subprocess
import sys

import shared_queue as sq
from vector_lane import queue_run, schedule

CELLS = [f"arm{i}/ds{j}" for i in range(6) for j in range(3)] + [schedule.CONTROL_CELL]


class Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Proc:
    def __init__(self, clock, dur):
        self.clock, self.end, self.killed = clock, clock.t + dur, False

    def poll(self):
        return 0 if (self.killed or self.clock.t >= self.end) else None

    def kill(self):
        self.killed = True


def cfg(workers="0-1/2-3/4-5", budget_gb=60, margin=512):
    return sq.QueueConfig.from_args(workers, budget_gb, margin)


def queue_of(s, c):
    return sq.build_queue(schedule.queue_cells(s), c.n, needed=s["needed"], seed=s["seed"])


def run(c, dur=lambda cell: 10.0, bad=lambda cell, rep: False, need=lambda cell: 24 * 1024):
    s = schedule.build_schedule(CELLS)
    q = queue_of(s, c)
    cells = schedule.queue_cells(s)
    peaks = {x: need(x) for x in cells}
    clk = Clock()
    starts = []

    def start(job, cpus, nd):
        starts.append({"job": job, "cpus": cpus, "need": nd, "t": clk.now()})
        return Proc(clk, dur(job["cell"]))

    def finish(job, proc, rec):
        return "bad" if bad(job["cell"], job["rep"]) else rec["busy_reason"]

    out = sq.run_queue(c, q, peaks, start, finish, clock=clk.now, sleep=clk.sleep, poll_s=0.5, log=lambda *_: None)
    return out, starts, q


def test_the_declared_cap_is_the_need_unless_a_figure_is_given():
    c = cfg()
    need, too_big = queue_run.split_by_need(["a", "b"], 24 * 1024, {"b": 3000}, c)
    assert need == {"a": 24 * 1024, "b": 3000} and too_big == {}
    _, too_big = queue_run.split_by_need(["a"], 70 * 1024, {}, c)
    assert "a" in too_big


def test_the_driver_refuses_workers_that_the_budget_cannot_keep_busy():
    c = cfg("0,1/2,3/4,5/6,7/8,9/10,11", budget_gb=56)
    assert c.workers == ["0-1", "2-3", "4-5", "6-7", "8-9", "10-11"]
    assert queue_run.check_fill(c, {"a": 24 * 1024}) and "at most 2 for this need" in queue_run.check_fill(c, {"a": 24 * 1024})[0]
    assert queue_run.check_fill(c, {"a": 8 * 1024, "b": 1024}) == [] and queue_run.check_fill(c, {"a": 9200})


def test_the_memory_of_the_runs_in_flight_never_exceeds_the_budget():
    c = cfg("0-1/2-3/4-5/6-7", budget_gb=60)          # 4 workers, but a need of 24.5 GiB lets only 2 run at once
    out, starts, _ = run(c)
    for r in out["records"]:
        live = [x for x in out["records"] if x["t0"] <= r["t0"] < (x["t1"] if x["t1"] is not None else float("inf"))]
        assert sum(x["need_mb"] for x in live) <= c.budget_mb
    assert max(sum(x["need_mb"] for x in out["records"] if x["t0"] <= r["t0"] < x["t1"]) for r in out["records"]) <= c.budget_mb


def test_smaller_needs_pack_more_cells_at_once():
    c = cfg("0-1/2-3/4-5", budget_gb=60)
    out, starts, _ = run(c, need=lambda cell: 8 * 1024)
    assert max(len([x for x in out["records"] if x["t0"] <= r["t0"] < x["t1"]]) for r in out["records"]) == 3


def test_every_running_cell_has_its_own_disjoint_cores():
    c = cfg()
    out, _, _ = run(c, need=lambda cell: 8 * 1024)
    for r in out["records"]:
        live = [x for x in out["records"] if x is not r and x["t0"] < r["t1"] and r["t0"] < x["t1"]]
        mine = set(sq.parse_cpus(r["cpus"]))
        assert all(not (mine & set(sq.parse_cpus(x["cpus"]))) for x in live)
        assert all(r["cell"] != x["cell"] for x in live)


def test_a_cell_stops_at_five_valid_runs_and_the_leftover_is_dropped():
    out, starts, q = run(cfg(), need=lambda cell: 8 * 1024)
    assert all(n >= 5 for n in out["valid"].values()) and out["short"] == {}
    assert len(starts) < len(q["jobs"]) and len(out["dropped"]) == len(q["jobs"]) - len(starts)


def test_a_cell_that_always_fails_stays_short_and_does_not_hold_the_others_back():
    out, starts, _ = run(cfg(), need=lambda cell: 8 * 1024, bad=lambda cell, rep: cell == "arm0/ds0")
    assert out["valid"]["arm0/ds0"] == 0 and out["short"]["arm0/ds0"] == 5
    assert all(n >= 5 for c, n in out["valid"].items() if c != "arm0/ds0")


def test_one_invalid_run_is_replaced_by_a_later_run():
    out, starts, _ = run(cfg(), need=lambda cell: 8 * 1024, bad=lambda cell, rep: cell == "arm1/ds1" and rep == 1)
    assert out["valid"]["arm1/ds1"] == 5


def test_the_control_is_two_cells_of_the_permutation_that_never_run_at_once_with_themselves():
    s = schedule.build_schedule(CELLS)
    q = queue_of(s, cfg())
    cells = {j["cell"] for j in q["jobs"]}
    assert s["control"]["cell"] in cells and s["control"]["copy"] in cells and len(cells) == len(CELLS) + 1
    assert sq.check_queue(q) == []


def test_each_cell_meets_many_different_neighbours():
    c = cfg()
    out, _, _ = run(c, need=lambda cell: 8 * 1024, dur=lambda cell: 10.0 + 3 * (hash(cell) % 5))
    meet = {}
    for r in out["records"]:
        for o in r["overlaps"]:
            meet.setdefault(r["cell"], set()).add(o["cell"])
    assert min(len(v) for v in meet.values()) >= 4


def test_the_permutation_is_seeded_and_differs_by_seed():
    s = schedule.build_schedule(CELLS)
    a = queue_of(s, cfg())
    assert a == queue_of(s, cfg()) and a["jobs"] != sq.build_queue(schedule.queue_cells(s), 3, needed=5, seed=1, spares=1)["jobs"]


def test_dry_run_prints_ten_starts_and_starts_no_engine(tmp_path):
    here = os.path.dirname(os.path.abspath(__file__))
    sched = tmp_path / "schedule.json"
    env = dict(os.environ, PYTHONPATH=here)
    assert subprocess.run([sys.executable, "-m", "vector_lane", "plan", "--out", str(sched)], cwd=here, env=env, capture_output=True).returncode == 0
    r = subprocess.run([sys.executable, "-m", "vector_lane", "run-plan", "--schedule", str(sched), "--out-dir", str(tmp_path / "run"), "--data-root", "/nonexistent",
                        "--phase", "queue", "--dry-run", "--workers", "0-5/6-11", "--budget-gb", "56", "--margin-mb", "512"], cwd=here, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    starts = [x for x in r.stdout.splitlines() if x.startswith("  t=")]
    assert len(starts) == 10 and "cpus 0-5" in starts[0] and "cpus 6-11" in starts[1] and not (tmp_path / "run" / "rows.jsonl").exists()
    assert json.load(open(tmp_path / "run" / "queue.json"))["needs_mb"]["pgvector/wiki768"] == 24 * 1024


def test_the_driver_refuses_to_start_without_workers_budget_and_margin(tmp_path):
    here = os.path.dirname(os.path.abspath(__file__))
    sched = tmp_path / "schedule.json"
    env = dict(os.environ, PYTHONPATH=here)
    subprocess.run([sys.executable, "-m", "vector_lane", "plan", "--out", str(sched)], cwd=here, env=env, check=True, capture_output=True)
    r = subprocess.run([sys.executable, "-m", "vector_lane", "run-plan", "--schedule", str(sched), "--out-dir", str(tmp_path / "run"), "--data-root", "/nonexistent",
                        "--phase", "queue", "--dry-run"], cwd=here, env=env, capture_output=True, text=True)
    assert r.returncode != 0 and "QUEUE_CONFIG" in r.stderr
