"""shared_queue: the shared queue of the parallel pass (humemai/mmdbbench#378). Fake runs on a virtual clock; no engine, no host, nothing timed.

Run with `python -m pytest test_shared_queue.py -q` from this directory.
"""
import pytest

import shared_queue as sq

CELLS = [f"c{i:02d}" for i in range(12)]


def cfg(n=3, budget=10_000, margin=100):
    ws = [f"{i * 2}-{i * 2 + 1}" for i in range(n)]
    return sq.QueueConfig(ws, budget, margin)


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
        return "bad row" if (job["cell"], job["rep"]) in bad else rec["busy_reason"]

    out = sq.run_queue(c, q, peaks, start, finish, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None)
    return out, started


# ---------------------------------------------------------------- config

def test_no_workers_is_refused_there_is_no_default():
    with pytest.raises(sq.QueueError, match="no default"):
        sq.QueueConfig.from_args(None, 56, 100)
    with pytest.raises(sq.QueueError, match="no default"):
        sq.QueueConfig.from_args("", 56, 100)
    with pytest.raises(sq.QueueError):
        sq.QueueConfig([], 1000, 0)


def test_workers_must_be_equal_and_disjoint():
    with pytest.raises(sq.QueueError, match="equal"):
        sq.QueueConfig(["0-3", "4-5"], 1000, 0)
    with pytest.raises(sq.QueueError, match="two workers"):
        sq.QueueConfig(["0-3", "3-6"], 1000, 0)
    c = sq.QueueConfig.from_args("0-3/4-7/8-11", 56, 256)
    assert c.workers == ["0-3", "4-7", "8-11"] and c.threads == 4 and c.n == 3 and c.budget_mb == 56 * 1024 and c.margin_mb == 256


def test_cpu_lists_round_trip():
    assert sq.parse_cpus("0-2,5,7-8") == [0, 1, 2, 5, 7, 8]
    assert sq.format_cpus([0, 1, 2, 5, 7, 8]) == "0-2,5,7-8"
    assert sq.QueueConfig(["4,6", "8,10"], 100, 0).workers == ["4,6", "8,10"]


def test_cell_without_a_peak_or_above_the_budget_stays_solo():
    c = cfg(budget=1000, margin=100)
    queued, solo = sq.split_by_peak(["a", "b", "c"], {"a": 100, "c": 950}, c)
    assert queued == ["a"] and set(solo) == {"b", "c"}


def test_cgroup_prefix():
    p = sq.cgroup_prefix(2048, "u1")
    assert p[:3] == ["systemd-run", "--user", "--scope"] and "MemoryMax=2048M" in p and "MemorySwapMax=0" in p


# ---------------------------------------------------------------- the queue

def test_queue_has_six_runs_per_cell_second_block_last():
    q = sq.build_queue(CELLS, 3, seed=1, tries=20)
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
            w = [j["cell"] for j in jobs[i:i + n]]
            assert len(w) == len(set(w))


def test_queue_is_a_function_of_the_seed():
    a = sq.build_queue(CELLS, 3, seed=5, tries=30)
    b = sq.build_queue(CELLS, 3, seed=5, tries=30)
    c = sq.build_queue(CELLS, 3, seed=6, tries=30)
    assert a == b and a["jobs"] != c["jobs"]


def test_more_tries_never_score_worse_and_the_best_is_kept():
    one = sq.build_queue(CELLS, 4, seed=3, tries=1)
    many = sq.build_queue(CELLS, 4, seed=3, tries=200)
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


def test_too_few_cells_for_the_workers_is_refused():
    with pytest.raises(sq.QueueError):
        sq.build_queue(["a", "b"], 3)


def test_per_cell_needed_and_spares():
    q = sq.build_queue(list("abcdef"), 2, needed={"a": 5, "b": 20, "c": 5, "d": 5, "e": 5, "f": 5}, tries=5)
    n = {c: sum(1 for j in q["jobs"] if j["cell"] == c) for c in "abcdef"}
    assert n == {"a": 6, "b": 24, "c": 6, "d": 6, "e": 6, "f": 6}


# ---------------------------------------------------------------- overlaps and validity

def test_overlap_and_busy_fraction():
    a = {"job": "a", "cell": "A", "t0": 0.0, "t1": 10.0}
    b = {"job": "b", "cell": "B", "t0": 0.0, "t1": 4.0}
    c = {"job": "c", "cell": "C", "t0": 2.0, "t1": 10.0}
    d = {"job": "d", "cell": "D", "t0": 8.0, "t1": None}          # still running
    allr = [a, b, c, d]
    ov = {o["job"]: o["seconds"] for o in sq.overlaps_of(a, allr)}
    assert ov == {"b": 4.0, "c": 8.0, "d": 2.0}
    # 3 workers: all three busy while A runs with B and C (2 to 4) and with C and D (8 to 10)
    assert sq.busy_fraction(a, allr, 3) == pytest.approx(0.4)
    assert sq.busy_fraction(a, allr, 2) == pytest.approx(1.0)
    assert sq.busy_reason(0.89, 3) and sq.busy_reason(0.9, 3) is None
    # a window of the run: A from 2 to 4 has B and C beside it, so all three workers are busy for all of it
    assert sq.busy_fraction(a, allr, 3, 2.0, 4.0) == 1.0 and sq.busy_fraction(a, allr, 3, 4.0, 8.0) == 0.0
    assert {o["job"]: o["seconds"] for o in sq.overlaps_of(a, allr, 2.0, 4.0)} == {"b": 2.0, "c": 2.0}


# ---------------------------------------------------------------- the runner

def test_every_cell_gets_needed_valid_runs_and_the_rest_is_dropped():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, seed=2, tries=20)
    out, started = drive(c, q, {x: 100 for x in CELLS})
    assert all(v >= 5 for v in out["valid"].values()) and out["short"] == {}
    assert out["dropped"], "once every cell has its five, the rest of the queue is never started"
    assert len(started) + len(out["dropped"]) == 72


def test_never_two_runs_of_one_cell_at_once_when_running():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, seed=2, tries=1)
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
    q = {"n_workers": 3, "needed": {x: 1 for x in cells}, "jobs": [
        {"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(["big1", "big2", "s1", "s2", "s3", "s4"])]}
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
    q = sq.build_queue(CELLS, 3, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 3)
    out, _ = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1)})
    assert out["valid"][cell] >= 5 and cell not in out["short"]
    bad = [r for r in out["records"] if not r["valid"] and r["cell"] == cell]
    assert bad and bad[0]["invalid_reason"] == "bad row"


def test_a_cell_short_after_the_six_queued_is_topped_up_until_it_has_five():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 3)
    out, started = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1), (cell, 2)})
    assert out["short"] == {} and out["valid"][cell] >= 5 and out["broken"] == {} and out["stopped"] == {}
    assert out["topups"] and all(j["block"] >= 3 for j in out["topups"]) and len(started) > 6 * 12 - len(out["dropped"]) - 1
    assert {j["cell"] for j in out["topups"] if not j["filler"]} == {cell}
    # the fillers are runs of cells that were already complete, and they are logged extra
    by_job = {r["job"]: r for r in out["records"]}
    for j in out["topups"]:
        if j["filler"] and j["job"] in by_job:
            assert by_job[j["job"]]["extra"] and j["cell"] != cell


def test_topup_blocks_are_a_function_of_the_seed():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, seed=9, tries=10)
    cell = _cell_with_spare_outside_the_tail(q, 3)
    out1, _ = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1), (cell, 2)})
    out2, _ = drive(c, q, {x: 10 for x in CELLS}, bad={(cell, 1), (cell, 2)})
    assert [(j["job"], j["cell"], j["rep"]) for j in out1["topups"]] == [(j["job"], j["cell"], j["rep"]) for j in out2["topups"]]


def test_a_cell_that_crashes_three_times_is_broken_and_the_pass_goes_on():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, seed=9, tries=10)
    cell = CELLS[4]
    clk = Clock()
    seen = []

    def start(job, cpus, need):
        seen.append(job["cell"])
        return FakeProc(clk, 1.0)

    def finish(job, proc, rec):
        return "exit 1" if job["cell"] == cell else rec["busy_reason"]

    out = sq.run_queue(c, q, {x: 100 for x in CELLS}, start, finish, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None)
    assert out["broken"] == {cell: ["exit 1"] * sq.MAX_OWN_INVALID} and seen.count(cell) == sq.MAX_OWN_INVALID
    assert out["short"] == {cell: 5}
    assert all(out["valid"][x] >= 5 for x in CELLS if x != cell) and out["stopped"] == {}
    assert not any(r["job"] in out["dropped"] for r in out["records"])


def test_busy_invalid_runs_never_count_toward_broken():
    assert sq.is_busy_reason(sq.busy_reason(0.1, 3)) and not sq.is_busy_reason("exit 1") and not sq.is_busy_reason(None)
    cells = ["a", "b", "c", "d"]
    q = {"seed": 1, "n_workers": 2, "needed": {x: 1 for x in cells}, "jobs": [{"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)]}
    clk = Clock()
    calls = []

    def finish(job, proc, rec):
        if job["cell"] == "d":
            calls.append(1)
            return sq.busy_reason(0.0, 2) if len(calls) <= sq.MAX_OWN_INVALID else None
        return None

    out = sq.run_queue(cfg(2), q, {x: 10 for x in cells}, lambda j, cpus, need: FakeProc(clk, 1.0), finish, clock=clk.now, sleep=clk.sleep, poll_s=0.01,
                       log=lambda *_: None)
    assert out["broken"] == {} and out["short"] == {} and out["valid"]["d"] == 1 and len(calls) == sq.MAX_OWN_INVALID + 1


def test_valid_runs_already_on_disk_count(tmp_path):
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, seed=9, tries=10)
    clk = Clock()
    n = []
    out = sq.run_queue(c, q, {x: 10 for x in CELLS}, lambda j, cpus, need: n.append(j) or FakeProc(clk, 1.0), lambda j, p, r: None,
                       clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None, have={x: 5 for x in CELLS[:6]})
    assert out["short"] == {} and all(r["extra"] for r in out["records"] if r["cell"] in CELLS[:6])
    assert out["valid"]["c11"] >= 5 and len(n) < 72


def test_idle_tail_runs_are_invalid_and_the_overlap_is_logged():
    # one long run at the end of the queue has no neighbours for most of its time
    cells = ["a", "b", "c", "d"]
    q = {"n_workers": 2, "needed": {x: 1 for x in cells}, "jobs": [{"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)]}
    out, _ = drive(cfg(2), q, {x: 10 for x in cells}, dur={"a": 1.0, "b": 1.0, "c": 1.0, "d": 10.0})
    by = {r["cell"]: r for r in out["records"]}
    assert by["a"]["valid"]
    assert by["a"]["overlaps"]
    assert all("overlaps" in r and "busy_fraction" in r and "cpus" in r and "worker" in r for r in out["records"])
    # the idle tail is not data: filler runs of complete cells are queued beside d (extra, never analysed) so that d is busy all the way
    assert out["short"] == {} and by["d"]["valid"] and by["d"]["busy_fraction"] >= 0.9
    fill = [r for r in out["records"] if r["job"].startswith("t")]
    assert fill and all(r["extra"] and r["cell"] != "d" for r in fill) and len(fill) <= len(out["topups"])
    assert all(r["busy_fraction"] >= 0.9 for r in out["records"] if r["cell"] == "d")


def test_a_run_that_lost_its_neighbours_is_invalid_and_topped_up_with_fillers():
    cells = ["a", "b", "d"]
    q = {"seed": 3, "n_workers": 2, "needed": {x: 1 for x in cells}, "jobs": [{"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)]}
    out, _ = drive(cfg(2), q, {x: 10 for x in cells}, dur={"a": 1.0, "b": 1.0, "d": 10.0})
    bad = [r for r in out["records"] if not r["valid"]]
    assert out["short"] == {} and out["broken"] == {}
    assert all(sq.is_busy_reason(r["invalid_reason"]) for r in bad)


def test_a_lone_cell_with_no_fillable_neighbours_stops_short_with_the_reason():
    q = {"seed": 1, "n_workers": 2, "needed": {"a": 2}, "jobs": [{"job": f"q{i}", "cell": "a", "rep": i + 1, "block": 1} for i in range(3)]}
    out, _ = drive(cfg(2), q, {"a": 10})
    assert out["short"] == {"a": 2} and "no fillable neighbours" in out["stopped"]["a"] and out["broken"] == {}
    assert out["topups"] == []


def test_a_lone_cell_on_one_worker_needs_no_neighbours():
    q = {"seed": 1, "n_workers": 1, "needed": {"a": 2}, "jobs": [{"job": "q0", "cell": "a", "rep": 1, "block": 1}]}
    out, _ = drive(cfg(1), q, {"a": 10})
    assert out["short"] == {} and out["valid"]["a"] == 2 and len(out["topups"]) == 1


def test_blocks_without_a_new_valid_run_stop_the_pass():
    # every run of d ends invalid by the busy rule whatever the fillers do, so the pass must not loop for ever
    cells = ["a", "b", "d"]
    q = {"seed": 1, "n_workers": 2, "needed": {x: 1 for x in cells}, "jobs": [{"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)]}
    clk = Clock()

    def finish(job, proc, rec):
        return sq.busy_reason(0.0, 2) if job["cell"] == "d" else None

    out = sq.run_queue(cfg(2), q, {x: 10 for x in cells}, lambda j, cpus, need: FakeProc(clk, 1.0), finish, clock=clk.now, sleep=clk.sleep,
                       poll_s=0.01, log=lambda *_: None)
    assert out["short"] == {"d": 1} and "no new valid run" in out["stopped"]["d"] and out["broken"] == {}


def test_a_job_above_the_budget_is_refused_before_anything_starts():
    q = {"n_workers": 2, "needed": {"a": 1}, "jobs": [{"job": "q0", "cell": "a", "rep": 1, "block": 1}]}
    with pytest.raises(sq.QueueError, match="stays solo"):
        drive(cfg(2, budget=100, margin=0), q, {"a": 200})


def test_workers_get_their_own_cpus():
    c = cfg(3)
    q = sq.build_queue(CELLS, 3, seed=2, tries=5)
    _, started = drive(c, q, {x: 10 for x in CELLS})
    assert {s[2] for s in started} == {"0-1", "2-3", "4-5"}


def test_a_calibration_pass_adds_no_fillers_and_stops_a_failing_cell_after_max_own_invalid():
    # a calibration run is never data: retries of the failing cell need no busy neighbours, so the top-up block is one run per short cell
    cells = ["a", "b", "c", "d"]
    q = {"seed": 1, "n_workers": 2, "calibration": True, "needed": {x: 1 for x in cells},
         "jobs": [{"job": f"c{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)]}
    clk = Clock()
    seen = []

    def start(job, cpus, need):
        seen.append(job["cell"])
        return FakeProc(clk, 1.0)

    out = sq.run_queue(cfg(2), q, {x: 10 for x in cells}, start, lambda job, proc, rec: "exit 1" if job["cell"] == "d" else None,
                       clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None)
    assert out["topups"] and not any(j["filler"] for j in out["topups"]) and {j["cell"] for j in out["topups"]} == {"d"}
    assert seen.count("d") == sq.MAX_OWN_INVALID and sorted(set(seen)) == cells and len(seen) == 3 + sq.MAX_OWN_INVALID
    assert out["broken"] == {"d": ["exit 1"] * sq.MAX_OWN_INVALID} and out["short"] == {"d": 1} and out["stopped"] == {}


@pytest.mark.parametrize("seed", range(8))
def test_topup_fillers_fit_the_memory_beside_a_heavy_short_cell(seed):
    # humemai/mmdbbench#585: the cell that is short is a heavy one, and two heavy runs do not fit the budget at once. A filler list that ignored memory left
    # workers idle for the whole of the top-up run, which then failed the busy rule. The block must keep every worker busy beside the heavy run.
    heavy = ["h0", "h1", "h2", "h3"]
    light = [f"l{i}" for i in range(6)]
    cells = heavy + light
    peaks = {c: 60 if c in heavy else 10 for c in cells}
    q = {"seed": seed, "n_workers": 3, "needed": {c: 1 for c in cells}, "jobs": [{"job": f"q{i}", "cell": c, "rep": 1, "block": 1} for i, c in enumerate(cells)]}
    clk = Clock()
    first = {}

    def finish(job, proc, rec):
        if job["cell"] == "h0" and job["rep"] == 1:      # the first run of h0 is lost for its own reason of being at the wrong time: it is topped up
            return sq.busy_reason(0.0, 3)
        return rec["busy_reason"]

    def start(job, cpus, need):
        first.setdefault(job["cell"], clk.t)
        return FakeProc(clk, 10.0 if job["cell"] in heavy else 4.0)

    out = sq.run_queue(cfg(3, budget=100, margin=0), q, peaks, start, finish, clock=clk.now, sleep=clk.sleep, poll_s=0.01, log=lambda *_: None)
    assert out["topups"] and out["short"] == {} and out["stopped"] == {}
    top = [r for r in out["records"] if r["block"] > 2 and r["cell"] == "h0"]
    assert top and all(r["valid"] and r["busy_fraction"] >= 0.9 for r in top), [(r["job"], r["busy_fraction"]) for r in top]


def test_a_filler_cells_own_invalid_run_does_not_reset_the_busy_stall():
    # humemai/mmdbbench#589: the stall reset on any cell's own-invalid run, so a filler failing (foreign CPU) every few blocks kept a pass of
    # hopeless short cells running for 22 blocks. Only the short cells' own failures count as progress.
    cells = ["a", "b", "c", "e", "f", "d"]
    q = {"seed": 1, "n_workers": 2, "needed": {x: 1 for x in cells}, "jobs": [{"job": f"q{i}", "cell": x, "rep": 1, "block": 1} for i, x in enumerate(cells)]}
    clk = Clock()
    fails = {}

    def finish(job, proc, rec):
        if job["cell"] == "d":
            return sq.busy_reason(0.0, 2)
        if job["block"] > 1 and fails.get(job["cell"], 0) < sq.MAX_OWN_INVALID - 1:
            fails[job["cell"]] = fails.get(job["cell"], 0) + 1
            return "foreign CPU 0.55 cores"
        return None

    out = sq.run_queue(cfg(2), q, {x: 10 for x in cells}, lambda j, cpus, need: FakeProc(clk, 1.0), finish, clock=clk.now, sleep=clk.sleep,
                       poll_s=0.01, log=lambda *_: None)
    assert out["short"] == {"d": 1} and "no new valid run" in out["stopped"]["d"] and out["broken"] == {}
    assert len({j["job"].split("-")[0] for j in out["topups"]}) <= sq.MAX_BUSY_STALL
