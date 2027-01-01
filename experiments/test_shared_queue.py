"""shared_queue: the shared queue of the parallel pass (humemai/mmdbbench#378). Fake runs on a virtual clock; no engine, no host, nothing timed.

Run with `python -m pytest test_shared_queue.py -q` from this directory.
"""

import pytest

import shared_queue as sq

CELLS = [f"c{i:02d}" for i in range(12)]


def cfg(n=3, budget=10_000, margin=100):
    return sq.QueueConfig(n, 2, f"0-{2 * n - 1}", budget, margin)


class Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


class FakeProc:
    def __init__(self, clock, dur):
        self.clock, self.end, self.killed = clock, clock.t + dur, False

    def poll(self):
        return 0 if self.clock.t >= self.end else None

    def kill(self):
        self.killed = True


def drive(c, q, peaks, dur=None, bad=(), check_mem=None):
    clk = Clock()
    dur = dur or {}
    started = []

    def start(job, cpus, need):
        started.append((job["job"], job["cell"], cpus, need))
        if check_mem:
            check_mem(started)
        return FakeProc(clk, dur.get(job["cell"], 1.0))

    def finish(job, proc, rec):
        return "bad row" if (job["cell"], job["rep"]) in bad else None

    out = sq.run_queue(c, q, peaks, start, finish, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None)
    return out, started


# ---------------------------------------------------------------- config


def test_no_workers_is_refused():
    with pytest.raises(sq.QueueError):
        sq.QueueConfig(0, 2, "0-3", 1000, 0)


def test_the_shares_must_fit_the_placement():
    with pytest.raises(sq.QueueError, match="no cpus"):
        sq.QueueConfig(2, 0, "0-3", 1000, 0)
    with pytest.raises(sq.QueueError, match="3 workers of 4 cpus"):
        sq.QueueConfig(3, 4, "0-7", 1000, 0)
    c = sq.QueueConfig(3, 4, "0-11", 56 * 1024, 256)
    assert c.placement == "0-11" and c.share == 4 and c.n == 3 and c.budget_mb == 56 * 1024 and c.margin_mb == 256


def test_cpu_lists_round_trip():
    assert sq.parse_cpus("0-2,5,7-8") == [0, 1, 2, 5, 7, 8]
    assert sq.format_cpus([0, 1, 2, 5, 7, 8]) == "0-2,5,7-8"
    assert sq.QueueConfig(2, 2, "4,6,8,10", 100, 0).placement == "4,6,8,10"


def test_cell_without_a_peak_or_above_the_budget_stays_solo():
    c = cfg(budget=1000, margin=100)
    queued, solo = sq.split_by_peak(["a", "b", "c"], {"a": 100, "c": 950}, c)
    assert queued == ["a"] and set(solo) == {"b", "c"}


def test_cgroup_prefix():
    p = sq.cgroup_prefix(2048, "u1")
    assert p[:3] == ["systemd-run", "--user", "--scope"] and "MemoryMax=2048M" in p and "MemorySwapMax=0" in p
    assert "--collect" in p  # a stopped or failed run leaves no failed unit behind (#603)


def test_cgroup_prefix_binds_the_scope_to_the_host_job_unit(monkeypatch):
    monkeypatch.delenv("HUMEMOPS_JOB", raising=False)
    assert not any("BindsTo" in a for a in sq.cgroup_prefix(2048, "u1", 2))  # by hand: as before
    monkeypatch.setenv("HUMEMOPS_JOB", "humem-job-x.service")
    p = sq.cgroup_prefix(2048, "u1", 2)
    assert "BindsTo=humem-job-x.service" in p and "After=humem-job-x.service" in p
    assert p[p.index("BindsTo=humem-job-x.service") - 1] == "-p" and p[p.index("After=humem-job-x.service") - 1] == "-p"


def test_stop_request_starts_no_new_cell_and_ends_running_ones(monkeypatch):
    c = cfg(n=2)
    q = sq.build_queue(CELLS[:4], 2, needed=3, seed=1, tries=5)
    peaks = {x: 100 for x in CELLS[:4]}
    clk = Clock()
    started, procs = [], []

    def start(job, cpus, need):
        started.append(job["job"])
        procs.append(FakeProc(clk, 100.0))
        return procs[-1]

    def sleep(s):
        clk.sleep(s)
        sq.STOP["requested"] = True  # what the SIGTERM handler sets

    monkeypatch.setitem(sq.STOP, "requested", False)
    with pytest.raises(SystemExit) as e:
        sq.run_queue(c, q, peaks, start, lambda *a: None, clock=clk.now, sleep=sleep, poll_s=0.01, log=lambda *_: None)
    assert e.value.code == 143 and len(started) == 2 and all(p.killed for p in procs)
    with pytest.raises(SystemExit):
        sq.cgroup_prefix(1024, "late")  # no cell scope is built after the stop


# ---------------------------------------------------------------- the queue


def test_queue_has_six_runs_per_cell_second_block_last():
    q = sq.build_queue(CELLS, 3, needed=5, seed=1, tries=20)
    assert sq.check_queue(q) == []
    assert len(q["jobs"]) == 12 * 6
    for c in CELLS:
        mine = [j for j in q["jobs"] if j["cell"] == c]
        assert sorted(j["rep"] for j in mine) == [1, 2, 3, 4, 5, 6] and [j["block"] for j in mine].count(2) == 1
    assert all(j["block"] == 1 for j in q["jobs"][:60]) and all(j["block"] == 2 for j in q["jobs"][60:])


def test_never_two_runs_of_one_cell_at_once_in_the_order():
    for n in (2, 3, 5):
        q = sq.build_queue(CELLS, n, seed=7, tries=50)
        assert q["conflicts"] == 0
        jobs = q["jobs"]
        for i in range(len(jobs)):
            w = [j["cell"] for j in jobs[i : i + n]]
            assert len(w) == len(set(w))


def test_queue_is_a_function_of_the_seed():
    a = sq.build_queue(CELLS, 3, needed=5, seed=5, tries=30)
    b = sq.build_queue(CELLS, 3, needed=5, seed=5, tries=30)
    c = sq.build_queue(CELLS, 3, needed=5, seed=6, tries=30)
    assert a == b and a["jobs"] != c["jobs"]


def test_more_tries_never_score_worse_and_the_best_is_kept():
    one = sq.build_queue(CELLS, 4, needed=5, seed=3, tries=1)
    many = sq.build_queue(CELLS, 4, needed=5, seed=3, tries=200)
    assert many["score"] <= one["score"]
    order = [(j["cell"], j["rep"]) for j in many["jobs"]]
    assert sq.neighbour_score(order, 4)[2] == many["score"]


def test_balance_score_prefers_spread_neighbours():
    # two orders of 4 cells x 2 runs on 2 workers: in the first every run of a meets b, in the second a meets b then c
    bad = [("a", 1), ("b", 1), ("a", 2), ("b", 2), ("c", 1), ("d", 1), ("c", 2), ("d", 2)]
    good = [("a", 1), ("b", 1), ("c", 1), ("d", 1), ("a", 2), ("c", 2), ("b", 2), ("d", 2)]
    assert sq.neighbour_score(good, 2)[1] < sq.neighbour_score(bad, 2)[1]


def test_class_balance_enters_the_score():
    classes = {"a": "x", "b": "x", "c": "y", "d": "y"}
    order = [("a", 1), ("b", 1), ("c", 1), ("d", 1)]
    assert sq.neighbour_score(order, 2, classes=classes)[1] > sq.neighbour_score(order, 2)[1]


def test_conflict_is_predicted_and_priced():
    order = [("a", 1), ("a", 2), ("b", 1), ("c", 1)]
    assert sq.neighbour_score(order, 2)[0] == 1


@pytest.mark.parametrize("cells", ["a", "abc"])
def test_a_queue_with_fewer_cells_than_workers_leaves_workers_idle(cells):
    import mixed_pass

    q = sq.build_queue(list(cells), 4, tries=5)
    assert q["n_workers"] == 4 and sq.check_queue(q) == []  # no cell twice at once, so at most one run of each
    assert "conflicts 0" in mixed_pass.balance_report(q)[0]


def test_per_cell_needed_and_spares():
    q = sq.build_queue(list("abcdef"), 2, needed={"a": 5, "b": 20, "c": 5, "d": 5, "e": 5, "f": 5}, tries=5)
    n = {c: sum(1 for j in q["jobs"] if j["cell"] == c) for c in "abcdef"}
    assert n == {"a": 6, "b": 24, "c": 6, "d": 6, "e": 6, "f": 6}


# ---------------------------------------------------------------- overlaps and validity


def test_overlap_and_busy_fraction():
    a = {"job": "a", "cell": "A", "t0": 0.0, "t1": 10.0}
    b = {"job": "b", "cell": "B", "t0": 0.0, "t1": 4.0}
    c = {"job": "c", "cell": "C", "t0": 2.0, "t1": 10.0}
    d = {"job": "d", "cell": "D", "t0": 8.0, "t1": None}  # still running
    allr = [a, b, c, d]
    ov = {o["job"]: o["seconds"] for o in sq.overlaps_of(a, allr)}
    assert ov == {"b": 4.0, "c": 8.0, "d": 2.0}
    # 3 workers: all three busy while A runs with B and C (2 to 4) and with C and D (8 to 10)
    assert sq.busy_fraction(a, allr, 3) == pytest.approx(0.4)
    assert sq.busy_fraction(a, allr, 2) == pytest.approx(1.0)
    # a window of the run: A from 2 to 4 has B and C beside it, so all three workers are busy for all of it
    assert sq.busy_fraction(a, allr, 3, 2.0, 4.0) == 1.0 and sq.busy_fraction(a, allr, 3, 4.0, 8.0) == 0.0
    assert {o["job"]: o["seconds"] for o in sq.overlaps_of(a, allr, 2.0, 4.0)} == {"b": 2.0, "c": 2.0}


# ---------------------------------------------------------------- the runner


def test_every_cell_gets_needed_valid_runs_and_the_rest_is_dropped():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=2, tries=20)
    out, started = drive(c, q, {x: 100 for x in CELLS})
    assert all(v >= 5 for v in out["valid"].values()) and out["short"] == {}
    assert out["dropped"], "once every cell has its five, the rest of the queue is never started"
    assert len(started) + len(out["dropped"]) == 72


def test_never_two_runs_of_one_cell_at_once_when_running():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=2, tries=1)
    out, _ = drive(c, q, {x: 100 for x in CELLS}, dur={x: 1.0 + i * 0.37 for i, x in enumerate(CELLS)})
    recs = out["records"]
    for a in recs:
        for b in recs:
            if a is not b and a["cell"] == b["cell"]:
                assert a["t1"] <= b["t0"] or b["t1"] <= a["t0"]


def test_memory_is_admitted_at_start_and_the_first_later_job_that_fits_is_taken():
    cells = ["big1", "big2", "s1", "s2", "s3", "s4"]
    peaks = {"big1": 6000, "big2": 6000, "s1": 100, "s2": 100, "s3": 100, "s4": 100}
    c = cfg(3, budget=8000, margin=0)
    q = {
        "n_workers": 3,
        "needed": {x: 1 for x in cells},
        "jobs": [
            {"job": f"q{i}", "cell": x, "rep": 1, "block": 1}
            for i, x in enumerate(["big1", "big2", "s1", "s2", "s3", "s4"])
        ],
    }
    seen = []

    def check(started):
        seen.append(len(started))

    out, started = drive(c, q, peaks, dur={"big1": 5.0, "big2": 1.0}, check_mem=check)
    first = [s[1] for s in started[:3]]
    assert first == ["big1", "s1", "s2"], "big2 does not fit beside big1, so the first later jobs that do are taken"
    # at no time does the sum of running needs exceed the budget
    recs = out["records"]
    for r in recs:
        at = [o for o in recs if o["t0"] <= r["t0"] < o["t1"]]
        assert sum(o["need_mb"] for o in at) <= 8000


def _cell_with_spare_outside_the_tail(q, n):
    tail = {j["cell"] for j in q["jobs"][-n:]}
    return next(c for c in CELLS if c not in tail)


def test_an_invalid_run_is_replaced_by_the_spare():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 3)
    out, _ = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1)})
    assert out["valid"][cell] >= 5 and cell not in out["short"]
    bad = [r for r in out["records"] if not r["valid"] and r["cell"] == cell]
    assert bad and bad[0]["invalid_reason"] == "bad row"


def test_a_cell_short_after_the_six_queued_is_topped_up_until_it_has_five():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 3)
    out, started = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1), (cell, 2)})
    assert out["short"] == {} and out["valid"][cell] >= 5 and out["broken"] == {} and out["stopped"] == {}
    assert (
        out["topups"]
        and all(j["block"] >= 3 for j in out["topups"])
        and len(started) > 6 * 12 - len(out["dropped"]) - 1
    )
    assert {j["cell"] for j in out["topups"]} == {cell}  # a top-up block has no filler runs (#587)


def test_topup_blocks_are_a_function_of_the_seed():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 3)
    out1, _ = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1), (cell, 2)})
    out2, _ = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1), (cell, 2)})
    assert [(j["job"], j["cell"], j["rep"]) for j in out1["topups"]] == [
        (j["job"], j["cell"], j["rep"]) for j in out2["topups"]
    ]


def test_a_cell_that_crashes_three_times_is_broken_and_the_pass_goes_on():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=9, tries=10)
    cell = CELLS[4]
    clk = Clock()
    seen = []

    def start(job, cpus, need):
        seen.append(job["cell"])
        return FakeProc(clk, 1.0)

    def finish(job, proc, rec):
        return "exit 1" if job["cell"] == cell else None

    out = sq.run_queue(
        c, q, {x: 100 for x in CELLS}, start, finish, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None
    )
    assert out["broken"] == {cell: ["exit 1"] * sq.MAX_OWN_INVALID} and seen.count(cell) == sq.MAX_OWN_INVALID
    assert out["short"] == {cell: 5}
    assert all(out["valid"][x] >= 5 for x in CELLS if x != cell) and out["stopped"] == {}
    assert not any(r["job"] in out["dropped"] for r in out["records"])


def test_valid_runs_already_on_disk_count(tmp_path):
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=9, tries=10)
    clk = Clock()
    n = []
    out = sq.run_queue(
        c,
        q,
        {x: 10 for x in CELLS},
        lambda j, cpus, need: n.append(j) or FakeProc(clk, 1.0),
        lambda j, p, r: None,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
        have={x: 5 for x in CELLS[:6]},
    )
    assert out["short"] == {} and all(r["extra"] for r in out["records"] if r["cell"] in CELLS[:6])
    assert out["valid"]["c11"] >= 5 and len(n) < 72


def test_an_idle_tail_is_valid_and_recorded_and_adds_no_runs():
    # one long run at the end of the queue has no neighbours for most of its time: the harness decides that, so it is recorded and never a verdict
    cells = ["a", "b", "c", "d"]
    q = {
        "n_workers": 2,
        "needed": {x: 1 for x in cells},
        "jobs": [{"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)],
    }
    out, _ = drive(cfg(2), q, {x: 10 for x in cells}, dur={"a": 1.0, "b": 1.0, "c": 1.0, "d": 10.0})
    by = {r["cell"]: r for r in out["records"]}
    assert all("overlaps" in r and "busy_fraction" in r and "cpus" in r and "worker" in r for r in out["records"])
    assert (
        out["short"] == {}
        and out["topups"] == []
        and all(r["valid"] for r in out["records"])
        and by["d"]["busy_fraction"] < 0.5
    )


def test_a_lone_short_cell_is_topped_up_with_idle_workers_and_gets_valid_runs():
    q = {
        "seed": 1,
        "n_workers": 2,
        "needed": {"a": 3},
        "jobs": [{"job": f"q{i}", "cell": "a", "rep": i + 1, "block": 1} for i in range(3)],
    }
    out, _ = drive(cfg(2), q, {"a": 10}, bad={("a", 1)})
    assert out["short"] == {} and out["valid"]["a"] == 3 and out["stopped"] == {} and out["topups"]


def test_a_lone_cell_on_one_worker_needs_no_neighbours():
    q = {"seed": 1, "n_workers": 1, "needed": {"a": 2}, "jobs": [{"job": "q0", "cell": "a", "rep": 1, "block": 1}]}
    out, _ = drive(cfg(1), q, {"a": 10})
    assert out["short"] == {} and out["valid"]["a"] == 2 and len(out["topups"]) == 1


@pytest.mark.parametrize("reason", ["foreign CPU 0.55 cores", sq.DRIVER_BUDGET])
def test_blocks_without_a_new_valid_run_stop_the_pass(reason):
    # A host failure stops the pass after MAX_STALL blocks without blaming the cell.
    cells = ["a", "b", "d"]
    q = {
        "seed": 1,
        "n_workers": 2,
        "needed": {x: 1 for x in cells},
        "jobs": [{"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)],
    }
    clk = Clock()

    def finish(job, proc, rec):
        return reason if job["cell"] == "d" else None

    out = sq.run_queue(
        cfg(2),
        q,
        {x: 10 for x in cells},
        lambda j, cpus, need: FakeProc(clk, 1.0),
        finish,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
    )
    assert out["short"] == {"d": 1} and "no new valid run" in out["stopped"]["d"] and out["broken"] == {}
    assert len({j["job"].split("-")[0] for j in out["topups"]}) == sq.MAX_STALL and {
        j["cell"] for j in out["topups"]
    } == {"d"}


def test_a_slow_cell_in_flight_beside_failing_blocks_is_not_stopped_and_its_run_counts():
    # f needs 1 valid run and every run of it ends invalid (foreign load) in 1 s; s has one run in flight for 50 s. The blocks of f must not stop s (#595)
    q = {
        "seed": 1,
        "n_workers": 2,
        "needed": {"f": 1, "s": 1},
        "jobs": [{"job": "q0", "cell": "s", "rep": 1, "block": 1}, {"job": "q1", "cell": "f", "rep": 1, "block": 1}],
    }
    clk = Clock()

    def finish(job, proc, rec):
        return "foreign CPU 0.55 cores" if job["cell"] == "f" else None

    out = sq.run_queue(
        cfg(2),
        q,
        {"f": 10, "s": 10},
        lambda j, cpus, need: FakeProc(clk, 50.0 if j["cell"] == "s" else 1.0),
        finish,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
    )
    assert (
        out["valid"]["s"] == 1
        and "s" not in out["stopped"]
        and "no new valid run" in out["stopped"]["f"]
        and out["short"] == {"f": 1}
    )


def test_a_cell_needing_two_runs_is_not_stalled_by_blocks_while_its_first_run_is_in_flight():
    # s needs 2 valid runs and runs 5 s each; blocks are appended while the first run is still going, and none of them may count as a stall (#595)
    q = {
        "seed": 1,
        "n_workers": 2,
        "needed": {"s": 2, "t": 1},
        "jobs": [{"job": "q0", "cell": "s", "rep": 1, "block": 1}, {"job": "q1", "cell": "t", "rep": 1, "block": 1}],
    }
    clk = Clock()
    out = sq.run_queue(
        cfg(2),
        q,
        {"s": 10, "t": 10},
        lambda j, cpus, need: FakeProc(clk, 5.0 if j["cell"] == "s" else 1.0),
        lambda *_: None,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
    )
    assert out["short"] == {} and out["valid"]["s"] == 2 and out["stopped"] == {}


def test_alternating_completions_of_two_failing_cells_still_end_the_pass():
    # two cells whose every run is invalid for a foreign reason, completing at staggered times: the pass must still stop after MAX_STALL evaluated blocks (CodeRabbit on #608)
    q = {
        "seed": 1,
        "n_workers": 2,
        "needed": {"a": 1, "b": 1},
        "jobs": [{"job": "q0", "cell": "a", "rep": 1, "block": 1}, {"job": "q1", "cell": "b", "rep": 1, "block": 1}],
    }
    clk = Clock()
    n = {"b": 0}

    def start(j, cpus, need):
        if j["cell"] == "b":
            n["b"] += 1
            return FakeProc(clk, 1.5 if n["b"] == 1 else 1.0)
        return FakeProc(clk, 1.0)

    out = sq.run_queue(
        cfg(2),
        q,
        {"a": 10, "b": 10},
        start,
        lambda *_: "foreign CPU 0.55 cores",
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.5,
        log=lambda *_: None,
    )
    assert set(out["stopped"]) == {"a", "b"} and out["short"] == {"a": 1, "b": 1}


def test_a_job_above_the_budget_is_refused_before_anything_starts():
    q = {"n_workers": 2, "needed": {"a": 1}, "jobs": [{"job": "q0", "cell": "a", "rep": 1, "block": 1}]}
    with pytest.raises(sq.QueueError, match="stays solo"):
        drive(cfg(2, budget=100, margin=0), q, {"a": 200})


def test_every_worker_is_placed_on_the_same_cpus():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, needed=5, seed=2, tries=5)
    _, started = drive(c, q, {x: 10 for x in CELLS})
    assert {s[2] for s in started} == {"0-5"}  # every run is placed on the same cpus


def test_a_failing_cell_is_topped_up_alone_and_stops_after_max_own_invalid():
    # the top-up block is one run per short cell, with no fillers
    cells = ["a", "b", "c", "d"]
    q = {
        "seed": 1,
        "n_workers": 2,
        "needed": {x: 1 for x in cells},
        "jobs": [{"job": f"c{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)],
    }
    clk = Clock()
    seen = []

    def start(job, cpus, need):
        seen.append(job["cell"])
        return FakeProc(clk, 1.0)

    out = sq.run_queue(
        cfg(2),
        q,
        {x: 10 for x in cells},
        start,
        lambda job, proc, rec: "exit 1" if job["cell"] == "d" else None,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
    )
    assert out["topups"] and {j["cell"] for j in out["topups"]} == {"d"}
    assert seen.count("d") == sq.MAX_OWN_INVALID and sorted(set(seen)) == cells and len(seen) == 3 + sq.MAX_OWN_INVALID
    assert out["broken"] == {"d": ["exit 1"] * sq.MAX_OWN_INVALID} and out["short"] == {"d": 1} and out["stopped"] == {}


@pytest.mark.parametrize("seed", range(4))
def test_a_topup_block_of_two_short_cells_on_six_workers_gives_valid_runs(seed):
    # humemai/mmdbbench#378: a block of two runs cannot keep six workers busy. The old busy rule voided every run of such a block (443 document runs);
    # now they are valid, and the load is recorded on the row.
    cells = [f"c{i}" for i in range(8)]
    q = {
        "seed": seed,
        "n_workers": 6,
        "needed": {c: 1 for c in cells},
        "jobs": [{"job": f"q{i}", "cell": c, "rep": 1, "block": 1} for i, c in enumerate(cells)],
    }
    clk = Clock()

    def finish(job, proc, rec):
        return (
            "oom" if job["cell"] in ("c0", "c1") and job["rep"] == 1 else None
        )  # the first run of two cells is lost for its own reason

    out = sq.run_queue(
        cfg(6, budget=100_000),
        q,
        {c: 10 for c in cells},
        lambda j, cpus, need: FakeProc(clk, 5.0),
        finish,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
    )
    top = [r for r in out["records"] if r["block"] > 1]
    assert (
        {r["cell"] for r in top} == {"c0", "c1"}
        and len(top) == 2
        and all(r["valid"] and r["busy_fraction"] < 0.9 for r in top)
    )
    assert out["short"] == {} and out["stopped"] == {} and out["broken"] == {}


class HotProc(FakeProc):
    """A run whose host counter advances by `ms` while it runs (the counter moves when the run is seen finished, before the queue reads its end)."""

    def __init__(self, clock, dur, hot, ms):
        super().__init__(clock, dur)
        self.hot, self.ms, self.done = hot, ms, False

    def poll(self):
        r = super().poll()
        if r is not None and not self.done:
            self.done = True
            self.hot["ms"] += self.ms
        return r


def test_a_run_throttled_over_the_bound_is_voided_and_topped_up_an_unthrottled_one_is_not():
    c = cfg(
        1
    )  # one worker: no run overlaps another, so the host counter is the run's own (with overlap the share is an upper bound for each)
    q = sq.build_queue(CELLS, 1, needed=5, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 1)
    clk, hot = Clock(), {"ms": 0}
    seen = []

    def start(job, cpus, need):
        return HotProc(
            clk, 10.0, hot, 500 if (job["cell"], job["rep"]) == (cell, 1) else 0
        )  # 5 percent of the 10 s run, the first run of `cell` only

    def finish(job, proc, rec):
        seen.append(
            (job["cell"], job["rep"], rec["throttle_reason"])
        )  # a driver reads the decision before it persists the row
        return None

    out = sq.run_queue(
        c,
        q,
        {x: 10 for x in CELLS},
        start,
        finish,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
        throttle_read=lambda: hot["ms"],
    )
    bad = [r for r in out["records"] if not r["valid"]]
    assert [(r["cell"], r["rep"]) for r in bad] == [(cell, 1)]
    assert bad[0]["invalid_reason"].startswith("throttled") and not bad[0]["invalid_reason"].startswith("foreign")
    assert bad[0]["throttle_ms"] == 500 and all(r["throttle_ms"] == 0 for r in out["records"] if r["valid"])
    assert [x for x in seen if x[2]] == [(cell, 1, bad[0]["invalid_reason"])]
    assert (
        out["short"] == {} and out["valid"][cell] >= 5 and out["broken"] == {}
    )  # topped up (here by the spare), and a throttled run never breaks a cell


def _run_all_throttled(throttle_voids):
    c = cfg(1)
    q = sq.build_queue(CELLS, 1, needed=2, seed=9, tries=10)
    clk, hot = Clock(), {"ms": 0}
    out = sq.run_queue(
        c,
        q,
        {x: 10 for x in CELLS},
        lambda job, cpus, need: HotProc(
            clk, 10.0, hot, 1000
        ),  # every run throttled 10 percent, over the 3 percent bound
        lambda j, p, r: None,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
        throttle_read=lambda: hot["ms"],
        throttle_voids=throttle_voids,
    )
    return out


def test_a_throttled_calibration_run_is_valid_and_records_its_share_a_throttled_data_run_is_not():
    cal = _run_all_throttled(False)
    assert cal["records"] and all(r["valid"] and "invalid_reason" not in r for r in cal["records"])
    assert all(r["throttle_ms"] == 1000 and abs(r["throttle_share"] - 0.1) < 0.005 for r in cal["records"])
    assert cal["short"] == {} and cal["broken"] == {} and cal["stopped"] == {}
    data = _run_all_throttled(True)  # the default: unchanged
    bad = [r for r in data["records"] if not r["valid"]]
    assert bad and all(r["invalid_reason"].startswith("throttled") for r in bad)


def test_throttling_during_the_finish_callback_is_not_charged_to_the_run():
    c = cfg(1)
    q = sq.build_queue(CELLS, 1, needed=5, seed=9, tries=10)
    clk, hot = Clock(), {"ms": 0}

    def finish(job, proc, rec):
        hot["ms"] += 5000  # cleanup after the run ended: a counter move here is not the run's
        return None

    out = sq.run_queue(
        c,
        q,
        {x: 10 for x in CELLS},
        lambda j, cpus, need: FakeProc(clk, 10.0),
        finish,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
        throttle_read=lambda: hot["ms"],
    )
    assert all(r["valid"] for r in out["records"]) and out["short"] == {}


def test_throttled_runs_never_break_a_cell_and_no_counter_voids_nothing():
    assert (
        sq.throttle_reason(None, 10) is None
        and sq.throttle_reason(299, 10) is None
        and sq.throttle_reason(300, 10) is None
    )
    assert sq.throttle_reason(301, 10).startswith("throttled")
    c = cfg(1)
    q = sq.build_queue(CELLS, 1, needed=5, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 1)
    clk, hot = Clock(), {"ms": 0, "n": 0}

    def start(job, cpus, need):
        first_four = job["cell"] == cell and hot["n"] < 4
        hot["n"] += first_four
        return HotProc(
            clk, 10.0, hot, 1000 if first_four else 0
        )  # the first four runs of `cell` are throttled 10 percent each

    out = sq.run_queue(
        c,
        q,
        {x: 10 for x in CELLS},
        start,
        lambda j, p, r: None,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
        throttle_read=lambda: hot["ms"],
    )
    assert out["broken"] == {} and out["valid"][cell] >= 5 and sum(1 for r in out["records"] if not r["valid"]) >= 3
    clk2 = Clock()
    out2 = sq.run_queue(
        c,
        q,
        {x: 10 for x in CELLS},
        lambda j, cpus, need: FakeProc(clk2, 10.0),
        lambda j, p, r: None,
        clock=clk2.now,
        sleep=clk2.sleep,
        poll_s=0.01,
        log=lambda *_: None,
    )
    assert all(r["valid"] and r["throttle_ms"] is None for r in out2["records"])


def test_the_host_throttle_counter_is_stubbed_unless_a_test_asks_for_it():
    """conftest.py stubs shared_queue.sysfs_throttle_ms for every test, so a fake clock never meets the host's real counter (#650)."""
    assert sq.sysfs_throttle_ms() is None


@pytest.mark.real_throttle_counter
def test_a_test_can_opt_out_of_the_throttle_counter_stub(tmp_path):
    cpu = tmp_path / "cpu0" / "thermal_throttle"
    cpu.mkdir(parents=True)
    (cpu / "package_throttle_total_time_ms").write_text("126544")
    assert sq.sysfs_throttle_ms.__name__ == "sysfs_throttle_ms" and sq.sysfs_throttle_ms(str(tmp_path)) == 126544


def test_a_cell_with_two_memory_limited_consumers_is_charged_twice_against_the_budget():
    """A served cell's client scope and server container each get the need as a limit (#678): weight 2 charges both."""
    c = cfg(3, budget=1000, margin=100)
    cells = ["a", "b", "c"]
    q = sq.build_queue(cells, 3, needed=1, seed=1, spares=0)
    peaks = {x: 200 for x in cells}  # a need of 300 each: three fit side by side at weight 1, two at weight 2
    clk, live, most = Clock(), [], [0]

    def start(job, cpus, need):
        live.append(FakeProc(clk, 1.0))
        most[0] = max(most[0], sum(1 for p in live if p.poll() is None))
        return live[-1]

    sq.run_queue(c, q, peaks, start, lambda *a: None, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None)
    assert most[0] == 3
    live.clear()
    most[0] = 0
    out = sq.run_queue(
        c, q, peaks, start, lambda *a: None, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None,
        weights={x: 2 for x in cells},
    )  # fmt: skip
    assert most[0] == 1 and all(r["charge_mb"] == 600 and r["need_mb"] == 300 for r in out["records"])
    # the charge is clamped to the budget: a run whose weighted need is above it is admitted when nothing else runs
    live.clear()
    most[0] = 0
    out = sq.run_queue(
        c, q, {x: 450 for x in cells}, start, lambda *a: None, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None,
        weights={x: 2 for x in cells},
    )  # fmt: skip
    assert most[0] == 1 and all(r["charge_mb"] == 1000 and r["need_mb"] == 550 for r in out["records"])
    assert sq.split_by_peak(cells, {"a": 200, "b": 950, "c": 100}, c)[1].keys() == {"b"}  # the need itself, unweighted


# Fixed counts and compatibility with archived schedules (#689).


def drive_figures(c, q, figure, have=None, have_figures=None):
    """Run the queue with a figure per (cell, rep) set on every valid run, as the lanes' `finish` does."""
    clk = Clock()

    def finish(job, proc, rec):
        rec["figure"] = figure(job["cell"], job["rep"])
        return None

    return sq.run_queue(
        c,
        q,
        {x: 100 for x in q["needed"]},
        lambda job, cpus, need: FakeProc(clk, 1.0),
        finish,
        clock=clk.now,
        sleep=clk.sleep,
        poll_s=0.01,
        log=lambda *_: None,
        have=have,
        have_figures=have_figures,
    )


def data_runs(out, cell):
    return [r for r in out["records"] if r["cell"] == cell and r["valid"] and not r["extra"]]


def rule_queue(cells=CELLS, seed=4):
    return sq.build_queue(cells, 3, needed=sq.NEEDED, seed=seed, tries=10)


def test_wide_spread_does_not_change_repetitions_or_launch_filler():
    q = rule_queue(CELLS + ["c00~aa"])
    out = drive_figures(cfg(3), q, lambda c, r: 1.0 if r == 1 else 2.0)
    assert set(out["valid"].values()) == {3}
    assert not out["topups"] and not any(r["extra"] for r in out["records"])
    assert sq.runs_used([1.0, 9.0, 1.2, 1.1], float, q) == [1.0, 9.0, 1.2]


def test_restart_after_partial_completion_retains_all_valid_variability():
    have = dict.fromkeys(CELLS, 3)
    have["c05"] = 2
    figs = {c: [1.0, 4.0, 2.0][:n] for c, n in have.items()}
    out = drive_figures(cfg(3), rule_queue(), lambda c, r: 12.0, have=have, have_figures=figs)
    assert [r["cell"] for r in out["records"]] == ["c05"]
    assert set(out["valid"].values()) == {3}


def legacy_queue(cells=CELLS):
    return sq.build_queue(cells, 3, needed=3, needed_spread=5, seed=4, tries=10)


def test_fixed_default_and_saved_historical_rules():
    assert sq.NEEDED == 3 and sq.NEEDED_SPREAD is None
    assert sq.spread_of([1.0, 1.04, 1.02]) == pytest.approx(0.04) and sq.spread_of([1.0]) is None
    rule = {"needed": 3, "needed_spread": 5, "spread_limit": 0.05}  # archived #689 rule
    assert (
        sq.runs_owed([1.0, 1.0, 1.06], rule) == 5
        and sq.runs_owed([1.0, 1.0, 1.05], rule) == 3
        and sq.runs_owed([1.0, 1.0, 1.04], rule) == 3
        and sq.runs_owed([1.0, 1.5], rule) == 3
    )
    assert (
        sq.runs_owed([1.0, 1.0, 1.5]) == 5 and sq.runs_owed([1.0, 1.0, 1.5], {"needed": {"c": 5}}) == 5
    )  # no rule saved: 5
    assert (
        sq.aa_min_runs({"needed_spread": 5}) == 3 and sq.aa_min_runs({"needed": 5}) == 4 and sq.aa_min_runs(None) == 4
    )


def test_a_steady_cell_stops_at_3():
    out = drive_figures(cfg(3), rule_queue(), lambda c, r: 1.0 + 0.01 * (r % 2))
    assert out["short"] == {} and out["topups"] == []
    assert all(len(data_runs(out, c)) == 3 for c in CELLS) and set(out["needed"].values()) == {3}


def test_a_cell_with_10_percent_spread_in_its_first_3_gets_5():
    out = drive_figures(cfg(3), legacy_queue(), lambda c, r: 1.1 if (c, r) == ("c03", 3) else 1.0)
    assert out["short"] == {} and out["needed"]["c03"] == 5
    assert len(data_runs(out, "c03")) == 5
    assert all(len(data_runs(out, c)) == 3 for c in CELLS if c != "c03")


def test_the_spread_of_the_first_3_decides_not_a_later_one():
    out = drive_figures(cfg(3), legacy_queue(), lambda c, r: 1.5 if r == 4 else 1.0)
    assert set(out["needed"].values()) == {3}


def test_an_aa_copy_follows_the_same_rule_apart_from_its_cell():
    cells = CELLS + ["c00~aa"]
    out = drive_figures(cfg(3), legacy_queue(cells), lambda c, r: 1.1 if (c, r) == ("c00~aa", 2) else 1.0)
    assert out["needed"]["c00~aa"] == 5 and out["needed"]["c00"] == 3
    assert len(data_runs(out, "c00~aa")) == 5 and len(data_runs(out, "c00")) == 3


def test_a_restart_reads_the_figures_of_the_runs_on_disk():
    have = {c: 3 for c in CELLS}
    figs = {c: [1.0, 1.0, 1.0] for c in CELLS}
    figs["c05"] = [1.0, 1.2, 1.0]
    out = drive_figures(cfg(3), legacy_queue(), lambda c, r: 1.0, have=have, have_figures=figs)
    assert out["needed"]["c05"] == 5 and out["short"] == {} and out["valid"]["c05"] >= 5
    assert [c for c, n in out["needed"].items() if n == 5] == ["c05"]


def test_a_queue_without_the_rule_needs_what_it_says():
    q = sq.build_queue(CELLS, 3, needed=5, seed=4, tries=10)
    assert "needed_spread" not in q
    out = drive_figures(cfg(3), q, lambda c, r: 1.0 + r)  # wild spread, no rule
    assert set(out["needed"].values()) == {5} and all(len(data_runs(out, c)) == 5 for c in CELLS)
