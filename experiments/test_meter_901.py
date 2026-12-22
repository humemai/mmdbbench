"""One meaning for memory, disk and CPU for every kind of database (humemai/mmdbbench#901): small programs of each kind, in sizes that CI can run."""

import mmap
import os
import shutil
import subprocess
import sys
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
    end = time.perf_counter() + 0.2
    while time.perf_counter() < end:  # the client burns about 0.2 s of CPU
        pass
    m.mark("end")
    f = m.cpu_fields(ops=100)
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
    ok = subprocess.CompletedProcess([], 0, stdout="2048\t/v\n")
    assert mp.volume_disk_bytes("v", "img", run=lambda *a, **k: ok) == 2048 * 1024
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


def test_a_lane_that_writes_its_own_row_back_does_not_restart_the_window(tmp_path):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "table_lanes"))
    import table_cells as tc

    m = mp.start_meter()
    try:
        r = tc.MarkedRow({})
        r["exec_t0"] = time.time()
        end = time.perf_counter() + 0.1
        while time.perf_counter() < end:
            pass
        r.update(r)  # run_oltp returns its row and the caller updates the row with it
        r["exec_t1"] = time.time()
        assert m.cpu_fields(10)["cpu_window_s"] > 0.05
    finally:
        m.stop()
        mp.METER = None
