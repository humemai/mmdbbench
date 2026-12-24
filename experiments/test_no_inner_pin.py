"""A cell is not pinned to cores of its own (2026-12-24): a worker of the queue is a slot with a share, every run is placed on the same cpus, the share
reaches the cell as `MMDB_CELL_CORES`, the quota has a 10 ms period, and every row says how long the quota held the cell back."""

import os
import subprocess
import sys

import pytest

import hostjob
import memory_peak as mp
import shared_queue as sq

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.fixture(autouse=True)
def no_share(monkeypatch):
    monkeypatch.delenv(hostjob.CELL_CORES_ENV, raising=False)


def test_without_the_variable_the_cores_are_the_cpus_of_the_list():
    assert hostjob.cores_of("0-11") == 12
    assert hostjob.cell_cores() == len(os.sched_getaffinity(0))


def test_the_share_is_the_cores_of_the_cell(monkeypatch):
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "1")
    assert hostjob.cores_of("0-11") == 1 and hostjob.cell_cores() == 1
    assert hostjob.cell_fields() == {"cell_cores": 1, "cell_cpu_quota_pct": 100}
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "2")
    assert hostjob.cell_fields("0-11") == {"cell_cores": 2, "cell_cpu_quota_pct": 200}


@pytest.mark.parametrize("bad", ["", "0", "-2", "2.0", "two", " 2", "13"])
def test_a_bad_share_stops_the_cell_with_a_message(monkeypatch, bad):
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, bad)
    with pytest.raises(SystemExit, match="MMDB_CELL_CORES.*from 1 to 12"):
        hostjob.cores_of("0-11")


def test_container_flags_are_the_placement_and_a_quota_over_10_ms(monkeypatch):
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "2")
    assert hostjob.container_cpu_flags("0-11") == (
        "--cpuset-cpus",
        "0-11",
        "--cpu-period",
        "10000",
        "--cpu-quota",
        "20000",
    )


def test_the_helper_containers_of_a_cell_get_the_same_flags():
    env = dict(os.environ, MMDB_HELPER_CPUS="0-11", MMDB_CELL_CORES="2")
    env.pop("HUMEMOPS_JOB", None)
    out = subprocess.run(
        [sys.executable, "-c", "import hostjob; print(' '.join(hostjob.JOB_LABEL))"],
        cwd=HERE,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.split() == ["--cpuset-cpus", "0-11", "--cpu-period", "10000", "--cpu-quota", "20000"]


def test_the_scope_has_the_quota_and_the_period():
    cmd = sq.cgroup_prefix(100, "x", 2)
    assert cmd[cmd.index("CPUQuota=200%") - 1] == "-p" and "CPUQuotaPeriodSec=10ms" in cmd
    assert not any(a.startswith("CPUQuota") for a in sq.cgroup_prefix(100, "x"))


def test_no_harness_container_start_uses_cpus_or_names_a_cpuset_itself():
    """Every container of a cell takes placement and quota from `hostjob.container_cpu_flags`: Docker refuses `--cpus` beside `--cpu-period`, which the
    helper flags of `JOB_LABEL` carry. The old runner and the audit start no queued cell."""
    bad = []
    for root, _, files in os.walk(HERE):
        for f in files:
            if (
                f.endswith(".py")
                and not f.startswith("test_")
                and f not in ("runner.py", "audit_cell_cores.py", "hostjob.py")
            ):
                src = open(os.path.join(root, f), encoding="utf-8").read()
                if '"--cpuset-cpus"' in src or '"--cpus", str(' in src:
                    bad.append(f)
    assert bad == []


def test_a_share_above_the_placement_is_refused():
    assert sq.QueueConfig(6, 2, "0-11", 100, 0).as_dict()["share"] == 2
    with pytest.raises(sq.QueueError, match="7 workers of 2 cpus"):
        sq.QueueConfig(7, 2, "0-11", 100, 0)


def test_two_slots_run_on_one_placement_with_their_own_slot_ids():
    cfg = sq.QueueConfig(2, 2, "0-3", 10_000, 0)
    q = sq.build_queue(["a", "b", "c"], cfg.n, needed=1, spares=0, tries=5)
    now, started = [0.0], []

    class P:
        def __init__(self):
            self.end = now[0] + 1

        def poll(self):
            return 0 if now[0] >= self.end else None

    def start(job, cpus, need):
        started.append((job["worker"], cpus))
        return P()

    res = sq.run_queue(
        cfg,
        q,
        {"a": 1, "b": 1, "c": 1},
        start,
        lambda *a: None,
        clock=lambda: now[0],
        sleep=lambda s: now.__setitem__(0, now[0] + 1),
        log=lambda *a: None,
    )
    assert started[:2] == [(0, "0-3"), (1, "0-3")] and {c for _, c in started} == {"0-3"}
    assert {r["worker"] for r in res["records"]} == {0, 1} and {r["cpus"] for r in res["records"]} == {"0-3"}


def test_the_queued_child_of_a_table_lane_gets_the_share_and_a_solo_child_none(tmp_path, monkeypatch):
    sys.path.insert(0, os.path.join(HERE, "table_lanes"))
    import table_driver as driver

    seen = []

    class Popen:
        def __init__(self, cmd, env=None, **kw):
            seen.append(env)
            self.pid = 0

    monkeypatch.setattr(driver.subprocess, "Popen", Popen)
    monkeypatch.setenv(hostjob.CELL_CORES_ENV, "9")  # left in the environment of the driver: never passed on
    ctx = {"work": str(tmp_path), "data_root": "d", "mem_gb": 1, "allow_foreign": True}
    driver.Run({"backend": "x"}, "0-3", "0-3", ctx, "data", "parallel", share=2)
    driver.Run({"backend": "x"}, "0-3", "0-3", ctx, "data", "solo")
    assert seen[0][hostjob.CELL_CORES_ENV] == "2" and hostjob.CELL_CORES_ENV not in seen[1]


# ---------------------------------------------------------------- the held-back time on the row (fake cgroup folders)


def _stat(d, periods, throttled, usec):
    d.mkdir(parents=True, exist_ok=True)
    (d / "cpu.stat").write_text(
        f"usage_usec 5\nnr_periods {periods}\nnr_throttled {throttled}\nthrottled_usec {usec}\n"
    )


def _meter(tmp_path):
    m = mp.Meter(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"))
    client, server = tmp_path / "cg" / "client", tmp_path / "cg" / "docker" / "abc"
    m.client_dir = str(client)
    m.add_container("abc")
    return m, client, server


def test_the_held_back_time_is_the_difference_over_the_timed_parts_of_client_and_server(tmp_path):
    m, client, server = _meter(tmp_path)
    for start, end in ((10, 20), (50, 55)):  # two timed parts; what happens between them is not counted
        _stat(client, start, 1, 1000)
        _stat(server, start, 2, 2000)
        m.mark("start")
        _stat(client, end, 3, 4000)
        _stat(server, end, 2, 2500)
        m.mark("end", 1)
    assert m.quota_fields() == {"cpu_nr_periods": 30, "cpu_nr_throttled": 4, "cpu_throttled_ms": 7.0}
    assert m.stop()["cpu_nr_periods"] == 30


@pytest.mark.parametrize("broken", ["no window", "no scope", "no server cgroup", "no quota lines"])
def test_an_unreadable_cgroup_records_none_never_zero(tmp_path, broken):
    m, client, server = _meter(tmp_path)
    _stat(client, 1, 0, 0)
    if broken != "no server cgroup":
        _stat(server, 1, 0, 0)
    if broken == "no scope":
        m.client_dir = None
    if broken == "no quota lines":
        (client / "cpu.stat").write_text("usage_usec 5\n")
    if broken != "no window":
        m.mark("start")
        m.mark("end", 1)
    assert m.quota_fields() == {"cpu_nr_periods": None, "cpu_nr_throttled": None, "cpu_throttled_ms": None}
