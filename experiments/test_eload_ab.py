"""The helper of the kit eload_ab (humemai/mmdbbench#742): block validity, the E-core and P-core readings, the warm-up and the time limit.

The recorded values are lines of the first timed run (the load was one build in a loop: E cores busy 39 to 40%) and /proc/stat readings."""

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "eload_ab"))
import eab  # noqa: E402


def rec(arm, e_busy, pos=1, **kw):
    r = {
        "cell": "table:sqlite:q01", "arm": arm, "block": 1, "pos": pos, "attempt": 1, "valid_rows": 1, "start_c": 55.0,
        "cool_timeout": False, "e_busy": e_busy, "p_foreign_mean": 0.02, "timed_out": False,
        "load_alive_at_end": True if arm == "B" else None,
    }  # fmt: skip
    r.update(kw)
    return r


def block(**kw):
    return [rec("A", 0.004, 1), rec("B", 0.8, 2), rec("B", 0.8, 3), rec("A", 0.004, 4)] if not kw else kw["recs"]


def test_a_good_block_is_valid():
    assert eab.block_valid(block(), 5, 0.5) == (True, [])


def test_the_first_run_of_742_is_rejected_for_the_load():
    # recorded: arm B of table q01, E cores busy 0.386 and 0.393, no valid row (the harness voided it as foreign CPU)
    recs = [
        rec("A", 0.0035, 1),
        rec("B", 0.3859, 2, valid_rows=0, invalid_reason="foreign CPU 3.34 cores"),
        rec("B", 0.3926, 3, valid_rows=0, invalid_reason="foreign CPU 2.45 cores"),
        rec("A", 0.0038, 4),
    ]
    ok, why = eab.block_valid(recs, 5, 0.5)
    assert not ok and any("not loaded" in w for w in why) and any("foreign CPU" in w for w in why)


def test_arm_a_must_have_idle_e_cores_and_quiet_p_cores():
    recs = block()
    recs[0]["e_busy"] = 0.3
    assert any("not idle" in w for w in eab.block_valid(recs, 5, 0.5)[1])
    recs = block()
    recs[2]["p_foreign_mean"] = 0.9
    assert any("outside CPU on the P cores in arm B" in w for w in eab.block_valid(recs, 5, 0.5)[1])
    recs = block()
    recs[1]["p_foreign_mean"] = None  # not measured is not valid
    assert not eab.block_valid(recs, 5, 0.5)[0]


def test_a_timed_out_cell_or_a_dead_load_is_invalid():
    recs = block()
    recs[1]["timed_out"] = True
    assert any("time limit" in w for w in eab.block_valid(recs, 5, 0.5)[1])
    recs = block()
    recs[2]["load_alive_at_end"] = False
    assert any("not loaded" in w for w in eab.block_valid(recs, 5, 0.5)[1])


def test_blockok_exit_code_separates_temperature_from_repeating_reasons(tmp_path):
    def code(recs):
        f = tmp_path / "r.jsonl"
        f.write_text("".join(__import__("json").dumps(r) + "\n" for r in recs))
        argv = ["blockok", "--records", str(f), "--cell", "table:sqlite:q01", "--block", "1", "--attempt", "1"]
        return eab.main(argv)

    assert code(block()) == 0
    hot = block()
    hot[3]["start_c"] = 70.0
    assert code(hot) == 1  # temperature only: a run again can fix it
    low = block()
    low[1]["e_busy"] = 0.3
    assert code(low) == 3  # the load: repeats


def test_busy_from_recorded_proc_stat():
    # user nice system idle iowait irq softirq steal: cpu4 was idle for 90 of 100 ticks, cpu5 for 10 of 100
    a = {4: (1000, 900), 5: (1000, 100)}
    b = {4: (1100, 990), 5: (1100, 110)}
    assert abs(eab.busy(a, b, [4]) - 0.1) < 1e-9
    assert abs(eab.busy(a, b, [5]) - 0.9) < 1e-9
    assert abs(eab.busy(a, b, [4, 5]) - 0.5) < 1e-9


def test_min_window_busy_finds_the_dip():
    # one cpu, one reading a second: busy, busy, busy, idle, idle, busy, busy; the lowest 2 s stretch is the idle one
    ticks, idle, snaps = 0, 0, []
    for i, b in enumerate([1, 1, 1, 0, 0, 1, 1]):
        snaps.append((float(i), {0: (ticks, idle)}))
        ticks += 100
        idle += 0 if b else 100
    snaps.append((7.0, {0: (ticks, idle)}))
    assert eab.min_window_busy(snaps, [0], 2.0) == 0.0
    assert eab.min_window_busy(snaps[:2], [0], 2.0) == 1.0  # a stretch shorter than 2 s counts as it is


def test_foreign_cores_leaves_out_the_cell_and_the_kit():
    # (ppid, ticks, last cpu, session)
    prev = {10: (1, 0, 0, 10), 11: (10, 0, 1, 10), 12: (1, 100, 2, 5), 13: (1, 0, 9, 5), 99: (1, 0, 0, 5)}
    cur = {
        10: (1, 100, 0, 10), 11: (10, 100, 1, 10), 12: (1, 150, 2, 5), 13: (1, 500, 9, 5), 99: (1, 300, 0, 5),
        14: (1, 20, 3, 5), 15: (11, 40, 0, 10),
    }  # fmt: skip
    tree = eab.descendants(10, cur)
    assert tree == {10, 11, 15}
    # pid 12: 50 ticks on cpu 2; pid 14 (new): 20 ticks on cpu 3; pid 13 sits on cpu 9 (outside the P set); pid 99 is the kit;
    # pid 15 is a child of the cell that appeared after the last look: not foreign (its session is the cell's)
    f = eab.foreign_cores(prev, cur, {10}, [0, 1, 2, 3], 100, 1.0, me=99, sid=10)
    assert abs(f - 0.7) < 1e-9
    assert abs(eab.foreign_cores(prev, cur, tree, [0, 1, 2, 3], 100, 1.0, me=99) - 0.7) < 1e-9


def test_warm_up_waits_for_busy_e_cores_and_fails_clearly(monkeypatch):
    class Alive:
        def poll(self):
            return None

    cpus = [0]
    state = {"t": 0}

    def fake_stat():
        state["t"] += 1
        busy_now = state["t"] > 3  # idle for the first three windows
        return {0: (state["t"] * 100, 0 if busy_now else state["t"] * 100)}

    monkeypatch.setattr(eab, "proc_stat", fake_stat)
    monkeypatch.setattr(eab.time, "sleep", lambda s: None)
    t = iter(range(0, 10_000))
    monkeypatch.setattr(eab.time, "time", lambda: float(next(t)))
    ok, s = eab.warm_load(Alive(), cpus, 0.6, 5, 100)
    assert ok
    state["t"] = 0
    ok, why = eab.warm_load(Alive(), cpus, 0.6, 5000, 20)  # never enough windows in the time
    assert not ok and "not busy" in why


def test_cell_over_its_time_limit_is_killed_and_the_run_exits_7(tmp_path):
    samples = tmp_path / "s.jsonl"
    samples.write_text('{"pkg_c":40,"t":%s,"throttle_ms":0}\n' % time.time())
    rows = tmp_path / "rows.jsonl"
    rows.write_text("")
    cpu = (
        sorted(eab.cpulist(open("/sys/devices/cpu_core/cpus").read()))[:1]
        if os.path.exists("/sys/devices/cpu_core/cpus")
        else [0]
    )
    other = [c for c in range(os.cpu_count()) if c not in cpu][:1]
    if not other:
        return
    argv = [
        "run", "--arm", "A", "--cell", "t:t:t", "--out", str(tmp_path / "rec.jsonl"), "--samples", str(samples), "--pcpus", str(cpu[0]),
        "--ecpus", str(other[0]), "--rows", str(rows), "--backend", "b", "--workload", "w", "--cool-max-c", "200", "--cell-timeout-s", "2",
        "--", "sleep", "600.123",
    ]  # fmt: skip
    t0 = time.time()
    saved = os.sched_getaffinity(0)
    try:
        assert eab.main(argv) == 7
    finally:
        os.sched_setaffinity(0, saved)
    assert time.time() - t0 < 30
    assert subprocess.run(["pgrep", "-f", "[s]leep 600.123"], capture_output=True).returncode != 0
