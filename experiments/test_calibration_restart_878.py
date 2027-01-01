"""humemai/mmdbbench#878, calibration, restart and provenance: peaks saved as each run ends, wall times kept, one queue over all lanes with the largest first,
the vector lane's first limit, a served cell charged twice, a restart that repeats no finished run, rows that carry their producer and a refusal to mix. Every test
here fails on the code before the fix. No engine, no docker."""

import json
import os
import sys
import time
from types import SimpleNamespace

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for _d in ("table_lanes", "time_series_lane"):
    if os.path.join(HERE, _d) not in sys.path:
        sys.path.insert(0, os.path.join(HERE, _d))

import mixed_pass as mp  # noqa: E402
import row_provenance as rp  # noqa: E402
import shared_queue as sq  # noqa: E402
import table_analyze as analyze  # noqa: E402
import table_core as core  # noqa: E402
import table_driver as driver  # noqa: E402

CELL = "sqlite/table_olap/tpch_small/q01@-"


class Proc:
    def poll(self):
        return 0

    def kill(self):
        pass


def cfg(n=2, budget=10_000):
    return sq.QueueConfig(n, 2, f"0-{2 * n - 1}", budget, 100)


# ---------------------------------------------------------------- restart


def test_a_restart_starts_no_run_of_a_cell_that_is_finished_and_only_the_missing_runs_of_the_others():
    q = sq.build_queue(["a", "b", "c"], 2, needed=3, seed=1, spares=0)
    started = []

    def start(job, cpus, need):
        started.append(job["cell"])
        return Proc()

    sq.run_queue(
        cfg(),
        q,
        {"a": 100, "b": 100, "c": 100},
        start,
        lambda *a: None,
        have={"a": 3, "b": 1, "c": 0},
        poll_s=0.001,
        log=lambda *_: None,
    )
    assert started.count("a") == 0 and started.count("b") == 2 and started.count("c") == 3


# ---------------------------------------------------------------- peaks saved as each run ends


def _calibration_finish(tmp_path):
    sch = {"classes": {CELL: "light"}, "peaks_mb": {CELL: 8000}}
    ctx = {"work": str(tmp_path), "claim_cpus": "0-3", "run_name": "r", "no_cgroup": True, "mem_gb": 24}
    start, finish = driver.lane_hooks(
        ctx, cfg(), sch, {CELL: {"backend": "sqlite"}}, {CELL: 8000}, calibration=True, log=lambda *_: None
    )
    return sch, finish


def test_the_peak_of_a_calibration_run_is_on_disk_when_the_run_ends(tmp_path):
    sch, finish = _calibration_finish(tmp_path)
    row = {
        "backend": "sqlite",
        "lane": "table_olap",
        "scale": "tpch_small",
        "workload": "q01",
        "durability_class": "-",
        "outcome": "answered",
        "valid": True,
        "metrics": {"median_ms": 1.0},
        "cgroup_peak_mib": 700.0,
        "run": "r",
        "mode": "calibration",
        "role": "calibration",
        "wall_s": 3.0,
    }
    rec = {
        "worker": 0,
        "extra": False,
        "need_mb": 8100,
        "overlaps": [],
        "busy_fraction": 0.0,
        "window": lambda a, b: ([], 0.0),
        "throttle_reason": None,
    }
    proc = SimpleNamespace(run=SimpleNamespace(finish=lambda ctx: dict(row), limit_mb=8100))
    finish({"job": "c1", "cell": CELL, "rep": 1, "block": 1}, proc, rec)
    saved = json.load(open(tmp_path / "peaks.json"))  # before any block ends
    assert saved[CELL] == pytest.approx(700.0, abs=1)


# ---------------------------------------------------------------- wall times of the calibration runs


def test_a_cell_with_only_a_calibration_run_is_planned_from_its_wall_time_not_the_default():
    rows = [
        {
            "backend": b,
            "lane": "l",
            "scale": "s",
            "workload": w,
            "durability_class": "-",
            "mode": "calibration",
            "valid": True,
            "wall_s": wall,
            "cpu_s": wall,
            "io_blocks": 0,
        }
        for b, w, wall in (("sqlite", "q1", 40.0), ("duckdb", "q2", 4.0))
    ]
    ids = [core.cell_id(r) for r in rows]
    stats = core.plan_stats([], ids, 1.0, calibration=core.calibration_stats(rows))
    walls = {s["id"]: s["wall"] for s in stats}
    assert walls[ids[0]] == 40.0 and walls[ids[1]] == 4.0
    sched = core.build_schedule(stats)
    assert sched["aa"]["cell"] == ids[1]  # the control is the cell with the shortest wall time


def test_a_calibration_row_is_never_data(tmp_path):
    cal = {
        "backend": "sqlite",
        "lane": "table_olap",
        "scale": "tpch_small",
        "workload": "q01",
        "durability_class": "-",
        "mode": "calibration",
        "role": "calibration",
        "valid": True,
        "outcome": "answered",
        "metrics": {"median_ms": 1.0},
    }
    v = analyze.verdicts([cal], None, {"needed": {core.cell_id(cal): 3}})
    assert v["cells"][core.cell_id(cal)]["n"] == 0 and v["cells"][core.cell_id(cal)]["outcome"] == "not run"


# ---------------------------------------------------------------- the vector lane


def test_a_vector_calibration_run_that_filled_its_first_limit_gives_no_peak_and_goes_to_the_cap():
    from vector_lane import queue_run

    qlog = [
        {"job": "c1", "cell": "x/d", "need_mb": 8300, "memory_peak_mib": 8200.0, "rc": 0, "exec_id": "e1"},
        {"job": "c2", "cell": "y/d", "need_mb": 8300, "memory_peak_mib": 2000.0, "rc": 0, "exec_id": "e2"},
    ]
    rows = [
        {"exec_id": "e1", "outcome": "reached", "container_peak_mib": None},
        {"exec_id": "e2", "outcome": "reached", "container_peak_mib": None},
    ]
    learned = queue_run.learn_peaks(qlog, rows, full_mb=24576)
    assert "x/d" not in learned and learned["y/d"] == pytest.approx(2000.0, abs=1)
    from vector_lane import __main__ as vm

    import tempfile

    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "q.jsonl")
        open(p, "w").write("".join(json.dumps(r) + "\n" for r in qlog))
        assert vm.cells_over_first_limit(p, ["x/d", "y/d"], 24576) == ["x/d"]


def test_a_vector_served_cell_is_charged_twice_in_calibration():
    from vector_lane import __main__ as vm
    from vector_lane import engines

    served = [a for a, e in engines.ENGINES.items() if e.COPY_KIND is None and not e.in_test_container]
    own = [a for a, e in engines.ENGINES.items() if e.COPY_KIND is not None]
    assert served and own
    # a server in one container with its client is one budget, charged once (#1112)
    w = vm.calibration_weights([f"{served[0]}/sift1m", f"{own[0]}/sift1m", "pgvector/sift1m", "qdrant/sift1m"])
    assert w == {f"{served[0]}/sift1m": 2}


def test_the_vector_calibration_hook_reports_each_run_as_it_ends(tmp_path, monkeypatch):
    from vector_lane import containers, queue_run

    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: [])
    seen = []
    start, finish = queue_run.queue_hooks(
        cfg(),
        lambda job: [sys.executable, "-c", "pass"],
        lambda: [],
        str(tmp_path / "q.jsonl"),
        gate=lambda: (True, 50.0),
        taskset=False,
        read_stat=lambda: "cpu0 1 0 0 1\n",
        after_run=lambda job, record: seen.append(job["job"]),
    )
    job = {"job": "c1", "cell": "a/b", "rep": 1, "block": 1, "worker": 0}
    child = start(job, "0-1", 600)
    child.p.wait()
    finish(
        job,
        child,
        {
            "worker": 0,
            "cpus": "0-1",
            "need_mb": 600,
            "extra": False,
            "t0": time.time() - 1,
            "t1": time.time(),
            "overlaps": [],
            "busy_fraction": 0.0,
            "throttle_ms": None,
            "throttle_share": None,
        },
    )
    assert seen == ["c1"]


# ---------------------------------------------------------------- one calibration queue over all lanes, the largest first


class FakeLane:
    def __init__(self, name, plan, over=()):
        self.name, self.plan, self._over, self.runs, self.peaks = name, plan, set(over), [], {}

    def setup(self):
        pass

    def calibration_plan(self, cfg, exclude=()):
        return self.plan

    def calibration_hooks(self, cfg, caps, log):
        def start(job, cpus, need):
            self.runs.append((job["cell"], need))
            if job["cell"] not in self._over or need > self.plan[job["cell"]]["full"]:
                self.peaks[job["cell"]] = 1.0  # measured (a cell that reached its first limit has no peak yet)
            return Proc()

        return start, lambda job, proc, rec: None

    def calibration_over(self, small):
        return self._over & set(small)

    def read_peaks(self):
        return dict(self.peaks)


def test_calibration_is_one_queue_over_all_lanes_with_the_largest_limit_first_and_a_second_step_at_the_cap(monkeypatch):
    monkeypatch.setattr(mp.driver, "QUEUE_POLL_S", 0.001)
    big = FakeLane(
        "t",
        {"c1": {"full": 4000.0, "first": 1000.0, "weight": 1}, "c2": {"full": 4000.0, "first": 1000.0, "weight": 1}},
        over=["c2"],
    )
    vec = FakeLane("v", {"x/d": {"full": 4000.0, "first": None, "weight": 2}})
    log = []
    mp.calibrate_together([big, vec], cfg(1, 20_000), log.append)
    order = [(lane, c) for lane, ln in (("v", vec), ("t", big)) for c, _ in ln.runs]
    assert vec.runs[0] == ("x/d", 4100)  # the largest limit starts first, the lane that came second in the list
    assert [c for c, _ in big.runs] == ["c1", "c2", "c2"] and [n for _, n in big.runs][
        -1
    ] == 4100  # step 2: c2 again at its cap
    assert any("one queue" in x for x in log) and order


# ---------------------------------------------------------------- provenance


def test_a_row_carries_the_commit_of_the_harness_and_the_image(monkeypatch):
    monkeypatch.setenv(rp.ENV, "abc123")
    row = rp.stamp({"backend": "pg"}, image="pg@sha256:1")
    assert row["harness_commit"] == "abc123" and row["image"] == "pg@sha256:1"


def test_analysis_and_resume_refuse_a_mix_and_say_what_to_do(monkeypatch):
    rows = [
        {
            "backend": "pg",
            "harness_commit": "a",
            "engine_version": "16",
            "image": "i1",
            "mode": "parallel",
            "role": "data",
        },
        {
            "backend": "pg",
            "harness_commit": "b",
            "engine_version": "16",
            "image": "i1",
            "mode": "parallel",
            "role": "data",
        },
    ]
    with pytest.raises(SystemExit) as e:
        analyze.verdicts(rows, None, {"needed": {}})
    msg = str(e.value)
    assert "MIXED_PROVENANCE" in msg and "--run-name" in msg and "harness commits" in msg
    with pytest.raises(SystemExit):
        rp.refuse_mix(rows[:1], "resume the pass", current="b")
    other = [dict(rows[0], image="i2")]
    assert rp.problems(rows[:1] + other)  # one engine, two images
    assert not rp.problems(rows[:1] + [dict(rows[0])])


# ---------------------------------------------------------------- the place for an engine's smallest limit (#883)


def test_a_stated_memory_floor_raises_the_first_limit_and_the_run_limit_of_that_engine_only():
    ctx = {"memory_floor": lambda backend: 2048 if backend == "pg" else 0, "no_cgroup": False}
    assert driver.memory_floor_mb(ctx, "pg/l/s/w@-") == 2048 and driver.memory_floor_mb(ctx, {"backend": "sqlite"}) == 0
    sch = {"calibration_first_mb": 512, "peaks_mb": {"pg/l/s/w@-": 8000.0, "sqlite/l/s/w@-": 8000.0}}
    import shutil

    if shutil.which("systemd-run"):
        got = driver.calibration_first_caps(ctx, sch, list(sch["peaks_mb"]))
        assert got == {"pg/l/s/w@-": 2048.0, "sqlite/l/s/w@-": 512.0}


def test_the_vector_calibration_starts_at_the_first_limit_of_8_gib_by_default(tmp_path):
    from test_vector_lane_parallel import _run_plan

    r = _run_plan(tmp_path, "calibrate", "--dry-run", "--budget-gb", "56", "--margin-mb", "512", cpus="0-5")
    assert r.returncode == 0, r.stderr
    starts = [x for x in r.stdout.splitlines() if x.startswith("  t=")]
    assert starts and all("need   8704 MiB" in x for x in starts)  # 8 GiB and the margin, not the 24 GiB cap


def test_a_restart_starts_no_spare_job_of_a_complete_cell():
    q = sq.build_queue(["a", "b"], 2, needed=3, seed=1, spares=1)
    assert len([j for j in q["jobs"] if j["cell"] == "a"]) == 4  # three needed and one spare
    started = []

    def start(job, cpus, need):
        started.append(job["cell"])
        return Proc()

    sq.run_queue(
        cfg(), q, {"a": 100, "b": 100}, start, lambda *a: None, have={"a": 3, "b": 0}, poll_s=0.001, log=lambda *_: None
    )
    assert "a" not in started and started.count("b") >= 3


def test_a_restart_counts_the_runs_that_were_invalid_for_their_own_reason_toward_the_three_that_break_a_cell():
    q = sq.build_queue(["a", "b"], 2, needed=3, seed=1, spares=0)
    started = []

    def start(job, cpus, need):
        started.append(job["cell"])
        return Proc()

    res = sq.run_queue(
        cfg(),
        q,
        {"a": 100, "b": 100},
        start,
        lambda *x: None,
        have={"a": 0, "b": 0},
        have_bad={"a": ["wrong answer"] * 3},
        poll_s=0.001,
        log=lambda *_: None,
    )
    assert "a" not in started and list(res["broken"]) == ["a"]


def test_a_cell_with_no_peak_after_the_first_step_runs_at_its_cap_in_every_lane(monkeypatch):
    monkeypatch.setattr(mp.driver, "QUEUE_POLL_S", 0.001)

    class Lane(FakeLane):
        def __init__(self, name, plan, written):
            super().__init__(name, plan)
            self.written, self.peaks = written, {}

        def calibration_hooks(self, cfg, caps, log):
            def start(job, cpus, need):
                self.runs.append((job["cell"], need))
                if need < 3000 and job["cell"] in self.written:
                    self.peaks[job["cell"]] = 500.0  # the first step measured this one
                return Proc()

            return start, lambda job, proc, rec: None

        def read_peaks(self):
            return dict(self.peaks)

    plan = {"a": {"full": 4000.0, "first": 1000.0, "weight": 1}, "b": {"full": 4000.0, "first": 1000.0, "weight": 1}}
    t = Lane("t", plan, written={"a"})  # b got no peak at the first limit, for no reason the lane names
    v = Lane("v", {"x": {"full": 4000.0, "first": 1000.0, "weight": 1}}, written=set())
    mp.calibrate_together([t, v], cfg(1, 20_000), lambda *_: None)
    assert [c for c, _ in t.runs] == ["a", "b", "b"] and t.runs[-1][1] > 3000  # a done at 1000, b again at its cap
    assert [c for c, _ in v.runs] == ["x", "x"] and v.runs[-1][1] > 3000


def test_the_timed_queue_admits_an_engine_at_its_stated_floor_not_below_it():
    ctx = {"memory_floor": lambda backend: 2048 if backend == "pg" else 0}
    cbid = {"pg/c": {"backend": "pg"}, "sqlite/c": {"backend": "sqlite"}}
    sch = {"peaks_mb": {"pg/c": 8000.0, "sqlite/c": 8000.0}, "peak_source": {"pg/c": "cap", "sqlite/c": "cap"}}
    learned = {"pg/c": 100.0, "sqlite/c": 100.0}
    assert driver.timed_needs(sch, learned) == {
        "pg/c": 120,
        "sqlite/c": 120,
    }  # without the floor the queue admits 120 MiB
    assert driver.timed_needs(sch, learned, ctx, cbid) == {"pg/c": 2048, "sqlite/c": 120}


def test_a_harness_commit_is_read_only_from_the_harness_own_root(tmp_path, monkeypatch):
    monkeypatch.delenv(rp.ENV, raising=False)
    outer = tmp_path / "other-repo"
    (outer / ".git").mkdir(parents=True)
    (outer / ".git" / "HEAD").write_text("f" * 40 + "\n")
    copy = outer / "kit" / "harness"  # a copy of the harness without .git, inside another repository
    (copy / "experiments").mkdir(parents=True)
    assert rp._read_head(str(copy)) is None  # never the parent's commit
    assert rp._read_head(str(outer)) == "f" * 40
    assert rp.harness_root() == os.path.dirname(HERE)


def test_a_timed_data_run_with_no_known_commit_is_refused_and_a_smoke_or_a_known_commit_is_not(monkeypatch):
    monkeypatch.delenv(rp.ENV, raising=False)
    monkeypatch.setattr(rp, "_cache", {"commit": "unknown"})
    with pytest.raises(SystemExit) as e:
        rp.require_known("start the pass")
    assert "UNKNOWN_HARNESS_COMMIT" in str(e.value) and rp.ENV in str(e.value)
    rp.require_known("start the pass", smoke=True)
    monkeypatch.setenv(rp.ENV, "abc")
    rp.require_known("start the pass")


def test_the_kit_sets_the_harness_commit_in_every_phase():
    kit = os.path.join(os.path.dirname(HERE), "research", "studies", "small-pass-20261227", "run_ab.sh")
    src = open(kit, encoding="utf-8").read()
    assert 'MMDB_HARNESS_COMMIT="$HARNESS_SHA"' in src and "export MMDB_HARNESS_COMMIT" in src
    # set before the phases are dispatched, so setup, calibrate and the pass all carry it
    assert src.index("export MMDB_HARNESS_COMMIT") < src.index("run() {")


# ---------------------------------------------------------------- CodeRabbit round 1 (2026-12-22)


def test_each_calibration_run_puts_its_own_lanes_globals_in_place_before_it_starts_and_finishes(monkeypatch):
    monkeypatch.setattr(mp.driver, "QUEUE_POLL_S", 0.001)
    calls = []

    class L(FakeLane):
        def setup(self):
            calls.append(("setup", self.name))

        def calibration_hooks(self, cfg, caps, log):
            def start(job, cpus, need):
                calls.append(("start", self.name))
                return Proc()

            return start, lambda job, proc, rec: calls.append(("finish", self.name))

    a = L("a", {"x": {"full": 4000.0, "first": None, "weight": 1}})
    b = L("b", {"y": {"full": 3000.0, "first": None, "weight": 1}})
    mp.calibrate_together([a, b], cfg(1, 20_000), lambda *_: None)
    for kind in ("start", "finish"):
        for i, (k, lane) in enumerate(calls):
            if k == kind:
                assert calls[i - 1] == ("setup", lane), calls  # the setup of the lane that runs right before its hook


def test_the_unknown_commit_refusal_comes_before_any_calibration(monkeypatch, tmp_path):
    monkeypatch.delenv(rp.ENV, raising=False)
    monkeypatch.setattr(rp, "_cache", {"commit": "unknown"})
    ran = []

    class L(FakeLane):
        ctx = {}
        run_name = "r"

        def calibration_plan(self, cfg, exclude=()):
            ran.append("plan")
            return {}

    monkeypatch.setattr(mp, "check_env", lambda lanes: None)
    monkeypatch.setattr(mp, "check_stores", lambda lanes: None)
    monkeypatch.setattr(mp, "read_excluded", lambda work: set())
    with pytest.raises(SystemExit) as e:
        mp.mixed_pass([L("a", {})], cfg(1, 20_000), str(tmp_path), log=lambda *_: None)
    assert "UNKNOWN_HARNESS_COMMIT" in str(e.value) and ran == []


def test_a_per_lane_restart_does_not_count_the_bad_rows_of_a_mixed_pass(tmp_path):
    ctx = {"work": str(tmp_path), "run_name": "r"}
    row = {
        "mode": "parallel",
        "role": "data",
        "run": "r",
        "backend": "sqlite",
        "lane": "l",
        "scale": "s",
        "workload": "w",
        "valid": False,
        "invalid_reason": "wrong answer",
    }
    rows = [dict(row, mixed_pass="p1") for _ in range(3)]
    open(os.path.join(str(tmp_path), "rows.jsonl"), "w").write("".join(json.dumps(r) + "\n" for r in rows))
    cid = core.row_key(rows[0])
    assert driver.have_bad(ctx, {cid}, mixed_pass=None) == {}  # not this pass's rows
    assert len(driver.have_bad(ctx, {cid}, mixed_pass="p1")[cid]) == 3


def test_the_foreign_window_ends_with_the_timed_part_not_the_close_of_the_engine():
    from table_cells import Cov

    cov = Cov("0-1")
    cov.th = __import__("threading").Thread(target=lambda: None)
    cov.th.start()
    cov.temp0 = cov.thr0 = None
    cov.foreign = [(10.0, 3.0), (20.0, 0.1), (21.0, 0.1), (40.0, 0.0), (41.0, 0.0)]  # open, timed part, idle close
    out = cov.end(15.0, 30.0)
    assert out["foreign_cores_mean"] == pytest.approx(0.1)
