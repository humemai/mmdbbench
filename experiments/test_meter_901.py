"""One meaning for memory, disk and CPU for every kind of database (humemai/mmdbbench#901): small programs of each kind, in sizes that CI can run."""

from concurrent.futures import ThreadPoolExecutor
import mmap
import os
import shutil
import subprocess
import sys
import threading
import time

import pytest

import memory_peak as mp

MIB = 1048576
N = 64  # MiB: small, and far above the noise of the readings


def _fresh_meter():
    m = mp.Meter(
        period_s=0.05
    )  # no scope with a limit in a test run: the process's own RssAnon and RssFile are read (mem_source "proc")
    m.client_dir = None
    return m


def _peaks_after(fn):
    m = _fresh_meter()
    m.sample()
    base = m.read_now()
    m.reset()
    fn(m)
    m.sample()
    return m.owned - base[0], m.file - base[1]


def test_hold_counts_as_owned_memory():
    keep = []

    def hold(m):
        keep.append(bytearray(os.urandom(1)) * (N * MIB))  # touched: bytearray repeat writes every page

    owned, _ = _peaks_after(hold)
    assert owned >= 0.9 * N


def test_reading_a_file_is_not_owned_memory(tmp_path):
    p = tmp_path / "f"
    p.write_bytes(os.urandom(N * MIB))

    def read(m):
        with open(p, "rb") as f:
            while f.read(1 << 20):
                pass

    owned, _ = _peaks_after(read)
    assert owned < 0.25 * N


def test_a_mapped_file_is_file_memory_not_owned(tmp_path):
    p = tmp_path / "f"
    p.write_bytes(os.urandom(N * MIB))

    def touch(m):
        with open(p, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
            for i in range(0, len(mm), 4096):
                mm[i]
            m.sample()  # while it is mapped

    owned, file = _peaks_after(touch)
    assert owned < 0.25 * N
    assert file >= 0.8 * N


def test_a_copy_of_the_store_before_the_window_is_out_of_the_peaks(tmp_path):
    src = tmp_path / "a"
    src.write_bytes(os.urandom(N * MIB))
    m = _fresh_meter()
    shutil.copyfile(src, tmp_path / "b")  # the harness's own work
    m.sample()
    m.reset()  # the window starts: what was held before is a level, not a peak of the window
    m.sample()
    base = m.read_now()
    assert m.owned <= base[0] + 1 and m.file <= base[1] + 1


def test_the_sampler_takes_a_last_sample_and_states_its_cost():
    m = _fresh_meter().start()
    time.sleep(0.2)
    f = m.stop()
    assert f["mem_sampler_samples"] >= 3 and f["mem_sampler_cost_s"] < 0.05 * 0.5 + 0.05
    assert f["mem_owned_mib"] > 0 and f["mem_source"] == "proc"


def _fake_cg(root, rel, anon, file, shmem, usec=0, mx="max"):
    d = root / "cg" / rel
    d.mkdir(parents=True, exist_ok=True)
    (d / "memory.stat").write_text(f"anon {anon * MIB}\nfile {file * MIB}\nshmem {shmem * MIB}\n")
    (d / "memory.max").write_text(mx + "\n")
    (d / "cpu.stat").write_text(f"usage_usec {usec}\n")
    return d


@pytest.mark.parametrize("served", [False, True])
def test_setup_sample_finishing_after_reset_stays_out_of_the_cell(tmp_path, monkeypatch, served):
    proc = tmp_path / "proc" / "self"
    proc.mkdir(parents=True)
    (proc / "cgroup").write_text("0::/user.slice/run-1.scope\n")
    client = "user.slice/run-1.scope"
    _fake_cg(tmp_path, client, 400, 800, 0, mx="2147483648")
    meter = mp.Meter(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"))
    if served:
        _fake_cg(tmp_path, "system.slice/docker-abc.scope", 50, 30, 0)
        meter.add_container("abc")
    meter.sample()  # a completed setup reading
    read_now = meter.read_now
    ready, resume = threading.Event(), threading.Event()

    def hold_first_read():
        value = read_now()
        if not ready.is_set():
            ready.set()
            assert resume.wait(5)
        return value

    monkeypatch.setattr(meter, "read_now", hold_first_read)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(meter.sample)
        try:
            assert ready.wait(5)
            _fake_cg(tmp_path, client, 10, 20, 0, mx="2147483648")
            meter.reset()
        finally:
            resume.set()
        pending.result()
    row = meter.stop()
    assert row["mem_owned_mib"] == (60 if served else 10)
    assert row["mem_file_mib"] == (50 if served else 20)
    assert row["mem_sampler_samples"] == 2  # reset and stop


def test_client_and_container_are_added_at_the_same_tick_and_shmem_is_owned(tmp_path):
    proc = tmp_path / "proc" / "self"
    proc.mkdir(parents=True)
    (proc / "cgroup").write_text("0::/user.slice/run-1.scope\n")
    _fake_cg(tmp_path, "user.slice/run-1.scope", 100, 300, 0, mx="1073741824")
    _fake_cg(
        tmp_path, "system.slice/docker-abc.scope", 50, 400, 150
    )  # postgres: shared_buffers are shmem, also inside `file`
    m = mp.Meter(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"))
    m.add_container("abc")
    assert m.client_dir
    m.sample()
    assert m.owned == 100 + 50 + 150  # anon + shmem, both cgroups
    assert m.file == 300 + (400 - 150)  # the cache, shmem not counted twice, never added to owned
    # the container peaks later than the client: the sum of the maxima would be larger than the maximum of the sums
    _fake_cg(tmp_path, "user.slice/run-1.scope", 10, 0, 0, mx="1073741824")
    _fake_cg(tmp_path, "system.slice/docker-abc.scope", 500, 0, 0)
    m.sample()
    assert m.owned == 510


def test_cpu_window_is_client_plus_server_over_the_marks(tmp_path):
    m = mp.Meter(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"))
    m.client_dir = None
    ctr = _fake_cg(tmp_path, "system.slice/docker-abc.scope", 1, 0, 0, usec=1_000_000)
    m.add_container("abc")
    m.mark("start")
    (ctr / "cpu.stat").write_text("usage_usec 3500000\n")
    end = time.process_time() + 0.2
    while time.process_time() < end:  # the client burns 0.2 s of CPU, however long a busy machine takes for it
        pass
    m.mark("end", 100)
    f = m.cpu_fields()
    assert f["cpu_window_server_s"] == pytest.approx(2.5)
    assert 0.15 < f["cpu_window_client_s"] < 0.5
    assert f["cpu_ms_per_op"] == pytest.approx(1000 * f["cpu_window_s"] / 100)
    assert f["cores_used"] > 1


def test_disk_counts_allocated_blocks_not_length(tmp_path):
    sparse = tmp_path / "sparse"
    with open(sparse, "wb") as f:
        f.truncate(N * MIB)  # a length, nothing written
    real = tmp_path / "real"
    real.write_bytes(os.urandom(8 * MIB))
    assert os.path.getsize(sparse) == N * MIB
    assert mp.disk_bytes(str(sparse)) < MIB
    assert mp.disk_bytes(str(real)) >= 8 * MIB
    assert mp.disk_bytes(str(tmp_path)) >= 8 * MIB
    assert mp.disk_bytes(str(tmp_path / "missing")) is None
    if hasattr(os, "posix_fallocate"):
        pre = tmp_path / "pre"
        with open(pre, "wb") as f:
            os.posix_fallocate(f.fileno(), 0, 4 * MIB)  # a preallocated log that was never written is allocated
        assert mp.disk_bytes(str(pre)) >= 4 * MIB


def test_volume_disk_bytes_parses_du_and_fails_soft():
    def helper(args, **kw):
        assert ("--label", "mmdb.table_lanes=1") in zip(args, args[1:])
        return subprocess.CompletedProcess(args, 0, stdout="2048\t/v\n")

    assert mp.volume_disk_bytes("v", "img", run=helper) == 2048 * 1024
    bad = subprocess.CompletedProcess([], 1, stdout="")
    assert mp.volume_disk_bytes("v", "img", run=lambda *a, **k: bad) is None


@pytest.mark.skipif(not shutil.which("java"), reason="no JVM here")
def test_a_jvm_with_a_big_heap_and_little_in_use_is_owned_by_what_it_touched(tmp_path):
    src = tmp_path / "H.java"
    src.write_text(
        "public class H { public static void main(String[] a) throws Exception { byte[] b = new byte[8<<20]; "
        'System.out.println("up"); System.out.flush(); System.in.read(); } }'
    )
    p = subprocess.Popen(
        ["java", "-Xms512m", "-Xmx512m", str(src)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
    )
    try:
        assert p.stdout.readline().strip() == "up"
        status = open(f"/proc/{p.pid}/status").read()
        anon = int([ln for ln in status.splitlines() if ln.startswith("RssAnon")][0].split()[1]) / 1024
        assert anon < 400  # an untouched 512 MiB heap is not owned memory: only what the JVM touched counts
    finally:
        p.stdin.close()
        p.wait(timeout=20)


@pytest.mark.skipif(
    os.environ.get("MMDB_TEST_DOCKER") != "1" or not shutil.which("docker"),
    reason="set MMDB_TEST_DOCKER=1 to run a container",
)
def test_a_container_that_holds_memory_is_owned_and_its_reads_are_file():
    name = f"meter901-{os.getpid()}"
    code = "import os,time;b=bytearray(64<<20);b[::4096]=b'x'*len(b[::4096]);print('up',flush=True);time.sleep(30)"
    try:
        subprocess.run(
            ["docker", "run", "-d", "--name", name, "--memory", "256m", "python:3.12-slim", "python", "-c", code],
            check=True,
            capture_output=True,
        )
        time.sleep(2)
        m = _fresh_meter()
        assert m.add_container_name(name)
        m.sample()
        assert m.owned >= 60
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def _burn(seconds):
    """Seconds of CPU, not of the clock: on a busy machine the process gets less CPU than time passes."""
    end = time.process_time() + seconds
    while time.process_time() < end:
        pass


class _FakeEngine:
    """Point reads cost nothing; the aggregates of `state()` (before and after the timed loop) burn 1 s of CPU each, like a scan of a big table."""

    ph = "?"
    klass = "in-process"

    def client_mode(self, writes):
        return "threads"

    def client_thread_copy(self):
        return self

    def client_close(self):
        pass

    def is_conflict(self, exc):
        return False

    def fetch(self, sql, params=()):
        if "WHERE o_orderkey" in sql:
            return [(1,)]
        _burn(1.0)
        return [(1.0, 1.0, 1.0)]


def test_run_oltp_counts_only_the_timed_loop_not_the_state_scans_around_it(monkeypatch):
    # a window of 0 times one read after the warm-up pass: read from the process times, not from a cgroup that the other test workers share
    monkeypatch.setenv("MMDB_CLIENTS_RUN_S", "0")
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "table_lanes"))
    import table_cells as tc

    m = mp.start_meter()
    try:
        ws = {"point_read": ([1, 2], list(range(3, 203)))}
        row = tc.run_oltp(_FakeEngine(), {"workload": "point_read.1clients"}, ws, {})
        f = m.cpu_fields()
        assert row["ops"] == 1 and row["warm_ops"] == 2  # no measured read starts after the window
        # each scan is 1 s, before and after the marks: one of them inside would pass the limit, a slow machine (0.09 s seen in CI) does not
        assert f["cpu_window_s"] < 0.5
        assert f["cpu_ms_per_op"] == pytest.approx(f["cpu_window_s"] * 1000 / row["ops"], rel=0.01)
        assert f["cpu_window_wall_s"] < 0.9
    finally:
        m.stop()
        mp.METER = None


def test_pairs_of_marks_add_up_and_a_lane_without_marks_has_no_figure():
    m = mp.Meter()
    m.client_dir = None
    assert m.cpu_fields() == {}
    for _ in range(3):
        m.mark("start")
        _burn(0.05)
        m.mark("end", 10)
        _burn(0.05)  # between the parts: not counted
    f = m.cpu_fields()
    assert 0.12 < f["cpu_window_s"] < 0.25
    assert f["cpu_window_wall_s"] < 0.25
    assert f["cpu_ms_per_op"] == pytest.approx(1000 * f["cpu_window_s"] / 30)
    assert f["cpu_source"] == "rusage"


def test_client_cpu_comes_from_the_scope_when_it_has_one_so_child_processes_count(tmp_path):
    proc = tmp_path / "proc" / "self"
    proc.mkdir(parents=True)
    (proc / "cgroup").write_text("0::/user.slice/run-1.scope\n")
    scope = _fake_cg(tmp_path, "user.slice/run-1.scope", 1, 0, 0, usec=1_000_000, mx="1073741824")
    m = mp.Meter(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"))
    assert m.client_dir
    m.mark("start")
    child = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(0.3)"]
    )  # a live child: getrusage cannot see it until it is waited for
    (scope / "cpu.stat").write_text(
        "usage_usec 3000000\n"
    )  # the scope counted 2 s of CPU in the window, the child's included
    child.wait()  # one long part (0.3 s): the scope is the better clock
    m.mark("end", 4)
    f = m.cpu_fields()
    assert f["cpu_source"] == "cgroup"
    assert f["cpu_window_client_s"] == pytest.approx(2.0)
    assert f["cpu_ms_per_op"] == pytest.approx(500.0)


def test_one_pair_without_a_scope_reading_does_not_break_the_next_pair(tmp_path):
    proc = tmp_path / "proc" / "self"
    proc.mkdir(parents=True)
    (proc / "cgroup").write_text("0::/user.slice/run-1.scope\n")
    scope = _fake_cg(tmp_path, "user.slice/run-1.scope", 1, 0, 0, usec=1_000_000, mx="1073741824")
    m = mp.Meter(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"))
    (scope / "cpu.stat").unlink()  # the first pair has no scope reading
    m.mark("start")
    m.mark("end", 1)
    (scope / "cpu.stat").write_text("usage_usec 2000000\n")
    m.mark("start")
    m.mark("end", 1)  # must not raise
    assert m.cpu_fields()["cpu_source"] == "rusage"


def _shared_group(root):
    proc = root / "proc" / "self"
    proc.mkdir(parents=True)
    (proc / "cgroup").write_text("0::/\n")
    directory = _fake_cg(root, "", 10, 0, 0, mx="2147483648")
    counters = directory / "cpu.stat"
    counters.write_text("usage_usec 10\nuser_usec 8\nnr_periods 5\nnr_throttled 2\nthrottled_usec 8\n")
    return counters


def test_short_shared_cpu_window_counts_the_group_once(tmp_path, monkeypatch):
    counters = _shared_group(tmp_path)
    monkeypatch.setattr(mp, "cpu_self_s", lambda: pytest.fail("must not use a process clock"))
    with mp.shared_cpu_window(str(tmp_path / "proc"), str(tmp_path / "cg")) as delta:
        counters.write_text("usage_usec 25\nnr_periods 6\nnr_throttled 2\nthrottled_usec 11\n")
    assert delta == {"usage_usec": 15, "nr_periods": 1, "nr_throttled": 0, "throttled_usec": 3}


@pytest.mark.parametrize("fault", ["missing", "partial", "duplicate", "decrease", "replaced", "unlimited"])
def test_shared_cpu_window_rejects_bad_endpoints(tmp_path, fault):
    counters = _shared_group(tmp_path)
    with pytest.raises((ValueError, FileNotFoundError)):
        with mp.shared_cpu_window(str(tmp_path / "proc"), str(tmp_path / "cg")) as delta:
            text = counters.read_text()
            if fault == "missing":
                counters.unlink()
            elif fault == "partial":
                counters.write_text("usage_usec 25\n")
            elif fault == "duplicate":
                counters.write_text(text + "usage_usec 25\n")
            elif fault == "decrease":
                counters.write_text(text.replace("nr_periods 5", "nr_periods 4"))
            elif fault == "replaced":
                counters.rename(counters.with_suffix(".old"))
                counters.write_text(text)
            else:
                (counters.parent / "memory.max").write_text("max\n")
    assert not delta


def _shared_meter(root):
    return mp.Meter(proc_root=str(root / "proc"), cgroup_root=str(root / "cg"), shared_group="/")


def test_shared_meter_counts_only_marked_deltas_including_short_calls(tmp_path, monkeypatch):
    counters = _shared_group(tmp_path)
    meter = _shared_meter(tmp_path)
    clock = iter([0, 0.001, 1, 1.001])
    monkeypatch.setattr(mp.time, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(mp, "cpu_self_s", lambda: pytest.fail("unexpected process clock"))
    text = counters.read_text()
    for before, after in [(10, 15), (5000, 5010)]:
        counters.write_text(text.replace("usage_usec 10", f"usage_usec {before}"))
        meter.mark("start")
        counters.write_text(text.replace("usage_usec 10", f"usage_usec {after}"))
        meter.mark("end", 1)
    fields = meter.cpu_fields()
    assert fields["cpu_window_s"] == pytest.approx(0.000015)
    assert fields["cpu_window_wall_s"] == pytest.approx(0.002)
    assert fields["cpu_ms_per_op"] == pytest.approx(0.0075)


def test_shared_meter_cannot_read_only_a_limited_driver_subgroup(tmp_path):
    _shared_group(tmp_path)
    _fake_cg(tmp_path, "driver.scope", 1, 0, 0, mx="2147483648")
    (tmp_path / "proc/self/cgroup").write_text("0::/driver.scope\n")
    with pytest.raises(ValueError, match="directly"):
        _shared_meter(tmp_path)


def test_shared_meter_rejects_an_unlimited_group_or_an_external_container(tmp_path):
    counters = _shared_group(tmp_path)
    meter = _shared_meter(tmp_path)
    with pytest.raises(ValueError, match="separate container"):
        meter.add_container("server")
    with pytest.raises(ValueError, match="separate container"):
        meter.add_container_name("server")
    assert "separate container" in meter.cpu_fields()["cpu_meter_error"]
    (counters.parent / "memory.max").write_text("max\n")
    with pytest.raises(ValueError, match="limited cgroup"):
        _shared_meter(tmp_path)


@pytest.mark.parametrize("fault", ["start", "end", "decrease", "replaced", "unfinished", "nested", "unpaired"])
def test_failed_shared_window_discards_earlier_totals(tmp_path, fault):
    counters = _shared_group(tmp_path)
    meter = _shared_meter(tmp_path)
    meter.mark("start")
    text = counters.read_text().replace("usage_usec 10", "usage_usec 25")
    counters.write_text(text)
    meter.mark("end", 1)
    if fault == "start":
        counters.write_text("usage_usec 40\n")
    if fault == "replaced":
        counters.rename(counters.with_suffix(".old"))
        counters.write_text(text)
    if fault != "unpaired":
        meter.mark("start")
    if fault == "nested":
        meter.mark("start")
    if fault == "end":
        counters.unlink()
    if fault == "decrease":
        counters.write_text(text.replace("nr_periods 5", "nr_periods 4"))
    if fault != "unfinished":
        meter.mark("end", 1)
        counters.write_text(text)
        meter.mark("start")
        meter.mark("end", 1)
    fields = meter.cpu_fields()
    assert fields["cpu_meter_error"]
    assert fields.keys() == {"cpu_source", "cpu_meter_error"}
    stopped = meter.stop()
    assert stopped["cpu_cores_used_mean"] is None
    assert all(stopped[k] is None for k in mp.QUOTA_KEYS)


@pytest.mark.parametrize("clients,wall", [(False, 0.001), (True, 0.001), (False, 0.1)])
def test_embedded_clock_requires_one_process_and_short_parts(tmp_path, monkeypatch, clients, wall):
    counters = _shared_group(tmp_path)
    meter = _shared_meter(tmp_path)
    meter.embedded = True
    meter.live_children = clients
    clock = iter([0, wall])
    cpu = iter([0.0, 0.0007])
    monkeypatch.setattr(mp.time, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(mp, "cpu_self_s", lambda: next(cpu))
    meter.mark("start")
    counters.write_text("usage_usec 510\nnr_periods 6\nnr_throttled 2\nthrottled_usec 20\n")
    meter.mark("end", 2)
    fields = meter.cpu_fields()
    process = not clients and wall < 0.1
    used = 0.0007 if process else 0.0005
    assert fields["cpu_source"] == ("rusage" if process else "shared_cgroup")
    assert fields["cpu_window_s"] == used and fields["cores_used"] == used / wall
    assert fields["cpu_ms_per_op"] == used * 500
    assert meter.quota_parts == 1


@pytest.mark.parametrize(
    "case",
    [
        "ok",
        "container",
        "changed",
        "missing",
        "served",
        "served-change",
        "wrapper",
        "wrapper-change",
        "kv",
        "kv-change",
        "kv-lost",
        "unscoped",
        "elsewhere",
        "pair",
        "server-mask",
        "lost-limit",
        "server-group",
        "driver-change",
        "exited",
        "replaced",
    ],
)
def test_scheduled_table_scope(tmp_path, monkeypatch, case):
    monkeypatch.syspath_prepend(os.path.join(os.path.dirname(__file__), "table_lanes"))
    import table_cells as tc
    import table_driver as driver

    counters = _shared_group(tmp_path)
    monkeypatch.setattr(mp, "METER", None)
    start = mp.start_meter
    monkeypatch.setattr(
        mp, "start_meter", lambda **kw: start(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"), **kw)
    )
    events = []

    def allocation():
        events.append("check")
        if case == "unscoped":
            return {}
        if case == "missing" and "open" in events:
            raise OSError("no cpu.max")
        if case == "kv-lost" and "open" in events:
            return {}
        changed = case in ("changed", "served-change", "wrapper-change", "kv-change") and "open" in events
        return {"driver_budget": {"group": "/other" if changed or case == "elsewhere" else "/"}}

    monkeypatch.setattr(tc.cell_budget, "driver_fields", allocation)

    paired = case in ("pair", "server-mask", "server-group", "driver-change", "exited", "replaced", "lost-limit")
    member = {"pid": 42, "start_ticks": 123, "group": "/", "cpus": "0"}

    def check_driver(env, pid, *, server_pid):
        events.append("pair")
        assert pid == os.getpid() and server_pid == member["pid"]
        if case == "server-mask":
            raise tc.cell_budget.Rejected("CPU mask changed")
        if case == "exited":
            raise FileNotFoundError("server exited")
        if case == "lost-limit":
            raise FileNotFoundError("no cpu.max")
        current = dict(member)
        if case == "server-group":
            current["group"] = "/other"
        if case == "replaced":
            current["start_ticks"] += 1
        return {"group": "/other" if case == "driver-change" else "/", "server": current}

    monkeypatch.setattr(tc.cell_budget, "check_driver", check_driver)

    def live_member(proc, pid):
        assert pid == member["pid"]
        if case == "exited":
            raise FileNotFoundError("server exited")
        return member

    monkeypatch.setattr(tc.cell_budget, "_member", live_member)

    class Adapter(tc.engines.Engine):
        klass = "served" if case in ("served", "served-change") or paired else "in-process"
        server_in_scope = paired
        cname = "c1" if case == "container" else None

        def open(self, *args):
            events.append("open")
            if paired:
                self.server_member = dict(member)

        def settings_ok(self):
            if paired:
                events.append("settings")
            return super().settings_ok()

        def version(self):
            return "test"

        def close(self):
            events.append("close")

    class Wrapper(Adapter):
        pass

    def query(row, on_cap):
        events.append("query")
        mp.window_mark("start")
        counters.write_text("usage_usec 510\nnr_periods 6\nnr_throttled 2\nthrottled_usec 20\n")
        mp.window_mark("end", 1)
        row.update(outcome="answered")

    monkeypatch.setitem(tc.engines.ENGINES, "fixture", Adapter)
    lane = "key_value" if case.startswith("kv") else tc.LANE_OLTP
    cell = dict(lane=lane, backend="fixture", durability_class="-")
    engine = Wrapper() if case.startswith("wrapper") or case == "container" else Adapter()
    failed = case in (
        "changed",
        "kv-change",
        "kv-lost",
        "wrapper-change",
        "served-change",
        "missing",
        "elsewhere",
        "server-mask",
        "server-group",
        "driver-change",
        "lost-limit",
    )
    slot = str(tmp_path / "cap")
    monkeypatch.setenv(tc.core.CAP_SLOT_ENV, slot)
    monkeypatch.setattr(tc.core, "child_slot", lambda: None)
    monkeypatch.setattr(tc.core.cell_limit, "passed", lambda self: failed)
    monkeypatch.setattr(mp.Meter, "SCOPE_MIN_PART_S", 0)
    if case == "container":
        monkeypatch.setattr(mp.Meter, "add_container_name", lambda self, name: None)
    row = tc.run_limited(cell, engine, None, None, "0", lambda *a, **kw: None, False, query, cold_start=False)
    # only a verified driver scope with no database process outside it is one budget for the test (#1112)
    assert row["budget_shared"] is (case in ("ok", "pair", "kv", "wrapper"))
    if paired:
        assert row["scoped_server"] == member
        assert events[:4] == ["check", "open", "settings", "pair"]
        assert events[4:] == (["query", "close"] if case == "pair" else ["close"])
    if failed:
        if not paired:
            assert events == (["check"] if case == "elsewhere" else ["check", "open", "check", "close"])
        assert not row["valid"] and row["invalid_reason"] == tc.core.sq.DRIVER_BUDGET
        assert "cpu_window_s" not in row and "driver_budget_rechecked" not in row
        run = object.__new__(driver.Run)
        run.slot_path, run.capped, run.capped_scope = slot, 1, "cell"
        partial = run.capped_row()
        assert not partial["valid"] and driver.judge(partial, {}) == tc.core.sq.DRIVER_BUDGET
    elif case in ("exited", "replaced"):
        assert row["outcome"] == "error" and row["valid"]
        assert "driver_budget_rechecked" not in row
        assert ("server exited" if case == "exited" else "identity changed") in row["error"]
    elif case in ("served", "wrapper", "kv", "container"):
        assert events == ["check", "open", "check", "query", "close"]
        assert row["driver_budget_rechecked"] and row["cpu_source"] != "shared_cgroup"
    elif case in ("ok", "pair"):
        if not paired:
            assert events == ["check", "open", "check", "query", "close"]
        assert row["driver_budget_rechecked"] and row["valid"]
        assert row["cpu_source"] == "shared_cgroup" and row["cpu_window_s"] == 0.0005
        assert "cpu_window_client_s" not in row and "cpu_window_server_s" not in row
    else:
        assert events == ["check", "open", "query", "close"]
        assert "driver_budget_rechecked" not in row and row["cpu_source"] != "shared_cgroup"


@pytest.mark.parametrize("fault", [None, "lost", "external", "wrong", "memory", "pending-pass", "pending-fail"])
def test_shared_table_query_reports_one_total_or_rejects_the_row(tmp_path, monkeypatch, fault):
    monkeypatch.syspath_prepend(os.path.join(os.path.dirname(__file__), "table_lanes"))
    import smoke_check
    import table_cells as tc

    counters = _shared_group(tmp_path)
    monkeypatch.setattr(mp, "METER", None)
    start = mp.start_meter
    monkeypatch.setattr(
        mp, "start_meter", lambda **kw: start(proc_root=str(tmp_path / "proc"), cgroup_root=str(tmp_path / "cg"), **kw)
    )
    monkeypatch.setattr(mp, "cpu_self_s", lambda: pytest.fail("shared CPU must not use a process clock"))
    monkeypatch.setattr(tc.tpch, "apply_form", lambda stmts, form: stmts)
    monkeypatch.setattr(tc, "reference", lambda *args: ([["ok"]], "fixture"))
    monkeypatch.setattr(tc, "full_reference", lambda *args: None)

    class Engine(tc.engines.Engine):
        klass = "served"
        calls = 0
        cname = "outside" if fault == "external" else None

        def open(self, *args):
            tc.pagecache.DROPS.evict("fixture", tmp_path)

        def version(self):
            return "test"

        def script(self, stmts):
            self.calls += 1
            if self.calls == 1:
                # The cold query and its CPU are outside the timed windows.
                counters.write_text("usage_usec 10000\nnr_periods 20\nnr_throttled 2\nthrottled_usec 8\n")
            elif fault == "lost" and self.calls == 3:
                counters.write_text("usage_usec 10500\n")
            else:
                counters.write_text(
                    f"usage_usec {10000 + 250 * (self.calls - 1)}\nnr_periods {19 + self.calls}\n"
                    f"nr_throttled {1 + self.calls}\nthrottled_usec {8 + 7 * (self.calls - 1)}\n"
                )
            return [("ok",)]

    def deferred(eng, cell, ws, row):
        mp.window_mark("start")
        counters.write_text("usage_usec 10500\n")
        mp.window_mark("end", 1)
        return {"pending_check": {"transactions": 1}}

    def interrupted(*args, **kwargs):
        mp.window_mark("start")
        if fault == "wrong":
            raise tc.client_runner.WrongAnswer("missing record")
        raise MemoryError("allocation failed")

    if fault in ("wrong", "memory"):
        monkeypatch.setattr(tc, "run_olap", interrupted)
    cell = {"lane": tc.LANE_OLAP, "backend": "stub", "workload": "q01", "durability_class": "-"}
    if fault in ("pending-pass", "pending-fail"):
        cell.update(lane=tc.LANE_OLTP, workload="tpcc")
        monkeypatch.setattr(tc, "run_oltp", deferred)

    rows = []
    row = tc.execute(
        cell,
        Engine(),
        None,
        str(tmp_path),
        {"q01": {"form": "suite"}},
        {1: {"stmts": ["select 1"]}},
        None,
        None,
        None,
        "0",
        lambda row, hard: rows.append(row),
        shared_group="/",
    )
    assert rows == [row]
    assert row["cpu_source"] == "shared_cgroup", row.get("error")
    assert "cpu_window_client_s" not in row and "cpu_window_server_s" not in row
    faults = smoke_check.problems(rows, [cell], lambda r: r["workload"])
    if fault in ("wrong", "memory"):
        assert row["cpu_meter_error"] == "unfinished shared CPU window"
        assert "cpu_window_s" not in row and "invalid_reason" not in row
        if fault == "wrong":
            assert row["valid"] and row["outcome"] == "wrong" and not row["answer_ok"]
            assert not faults
            assert not smoke_check.servers_not_measured([{**row, "outcome": "cannot express"}])
        else:
            assert row["outcome"] == "error" and "allocation failed" in row["error"]
    elif fault in ("pending-pass", "pending-fail"):
        import table_driver as driver

        assert row["outcome"] == "not checked" and row["pending_check"]
        check = object.__new__(driver.Run)
        check.check_result = {"answer_ok": fault == "pending-pass"}
        check._apply_check(row)
        assert "pending_check" not in row
        if fault == "pending-pass":
            assert not row["valid"] and row["outcome"] == "error"
            assert driver.judge(row, {}) == row["cpu_meter_error"]
        else:
            assert row["valid"] and row["outcome"] == "wrong" and driver.judge(row, {}) is None
    elif fault:
        assert row["outcome"] == "error" and not row["valid"]
        assert row["cpu_meter_error"] == row["invalid_reason"]
        assert "cpu_window_s" not in row and faults
    else:
        assert row["outcome"] == "answered" and row["valid"] and not faults
        assert row["cpu_window_s"] == pytest.approx(row["iters"] * 0.00025)
        assert row["cpu_ms_per_op"] == pytest.approx(0.25)
        assert row["cores_used"] == row["cpu_cores_used_mean"] == row["cpu_window_s"] / row["cpu_window_wall_s"]
        assert row["cpu_nr_periods"] == row["cpu_nr_throttled"] == row["iters"]
        assert row["cpu_throttled_ms"] == pytest.approx(0.007 * row["iters"])
        assert row["mem_owned_mib"] == 10
        assert smoke_check.servers_not_measured([{**row, "cpu_window_server_s": 0}])
