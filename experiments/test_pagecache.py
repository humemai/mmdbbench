"""pagecache.evict on a real ext4 directory (never /tmp: that is tmpfs, where a drop proves nothing), and the T6 refusals."""

import mmap
import os
import shutil
import subprocess
import uuid

import pytest

import pagecache

BASE = os.environ.get("MMDB_TEST_DIR", os.path.expanduser("~/build-scratch/tmp/mmdb799"))


@pytest.fixture()
def d():
    path = os.path.join(BASE, "pc-" + uuid.uuid4().hex[:8])
    os.makedirs(path)
    if pagecache.fs_type(path) in pagecache.NO_DROP_FS:
        pytest.skip(f"{BASE} is not on a real file system")
    yield path
    shutil.rmtree(path, ignore_errors=True)


def _write(path, mib=4, sync=False):
    with open(path, "wb") as fh:
        fh.write(os.urandom(mib << 20))
        if sync:
            fh.flush()
            os.fsync(fh.fileno())


def _warm(path):
    with open(path, "rb") as fh:
        while fh.read(1 << 20):
            pass


def test_evict_drops_a_warm_tree_and_reports_pages(d):
    for i in range(3):
        _write(os.path.join(d, f"f{i}"), sync=True)
        _warm(os.path.join(d, f"f{i}"))
    info = pagecache.evict(d)
    assert info["files"] == 3 and info["bytes"] == 3 * (4 << 20)
    assert info["pages_before"] >= 3 * 1024 * 0.9  # warm
    assert info["pages_after"] == 0
    assert pagecache.resident_fraction(d) == 0.0


def test_dirty_pages_are_flushed_per_file_and_never_by_os_sync(d, monkeypatch):
    def no_sync():
        raise AssertionError("os.sync() flushes every file system of the host")

    monkeypatch.setattr(os, "sync", no_sync)
    _write(os.path.join(d, "dirty"), sync=False)  # written, not yet on disk
    info = pagecache.evict(d)
    assert info["pages_before"] > 0 and info["pages_after"] == 0


def test_fsync_works_on_a_descriptor_opened_read_only(d):
    p = os.path.join(d, "f")
    _write(p)
    fd = os.open(p, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def test_a_file_held_mapped_stays_and_is_refused(d):
    p = os.path.join(d, "mapped")
    _write(p, sync=True)
    with open(p, "rb") as fh, mmap.mmap(fh.fileno(), 0, prot=mmap.PROT_READ) as mm:
        sum(mm[i] for i in range(0, len(mm), 4096))  # touch every page: now resident and mapped
        with pytest.raises(RuntimeError, match="survived eviction"):
            pagecache.evict(p)
        info = pagecache.evict(p, verify=False)
        assert info["pages_after"] > 0
    assert pagecache.evict(p)["pages_after"] == 0  # after the unmap it goes


def test_a_page_the_kernel_holds_for_a_moment_is_dropped_on_a_later_try(d, monkeypatch):
    p = os.path.join(d, "f")
    _write(p, sync=True)
    _warm(p)
    real, calls = os.posix_fadvise, []

    def first_two_do_nothing(*a):
        calls.append(a)
        if len(calls) > 2:
            real(*a)

    monkeypatch.setattr(pagecache, "DROP_RETRY_S", 0)
    monkeypatch.setattr(os, "posix_fadvise", first_two_do_nothing)
    info = pagecache.evict(p)
    assert info["pages_before"] > 0 and info["pages_after"] == 0
    assert len(calls) >= 3  # a busy host can need one more


def test_a_drop_that_never_works_is_refused_after_the_last_try(d, monkeypatch):
    p = os.path.join(d, "f")
    _write(p, sync=True)
    _warm(p)
    calls = []
    monkeypatch.setattr(pagecache, "DROP_RETRY_S", 0)
    monkeypatch.setattr(os, "posix_fadvise", lambda *a: calls.append(a))
    with pytest.raises(RuntimeError, match="survived eviction"):
        pagecache.evict(p)
    assert len(calls) == 1 + pagecache.DROP_RETRIES


def test_tolerance_is_a_small_explicit_allowance(d):
    p = os.path.join(d, "f")
    _write(p, mib=1, sync=True)
    with open(p, "rb") as fh, mmap.mmap(fh.fileno(), 0, prot=mmap.PROT_READ) as mm:
        mm[0]
        assert pagecache.evict(p, tolerance_pages=256)["pages_after"] <= 256


def test_tmpfs_is_refused():
    if pagecache.fs_type("/dev/shm") != "tmpfs":
        pytest.skip("no tmpfs at /dev/shm")
    p = f"/dev/shm/pc-{uuid.uuid4().hex[:8]}"
    open(p, "wb").write(b"x" * 8192)
    try:
        with pytest.raises(RuntimeError, match="tmpfs"):
            pagecache.evict(p)
    finally:
        os.unlink(p)


def test_overlay_is_refused(tmp_path):
    mi = tmp_path / "mountinfo"
    mi.write_text("1 0 8:1 / / rw - overlay overlay rw,lowerdir=/a\n2 1 8:2 /vol /data rw - ext4 /dev/sda2 rw\n")
    assert pagecache.fs_type("/etc/x", str(mi)) == "overlay"
    assert pagecache.fs_type("/data/db/f", str(mi)) == "ext4"


def test_a_file_that_cannot_be_opened_is_refused_not_skipped(d):
    if os.getuid() == 0:
        pytest.skip("root reads everything")
    p = os.path.join(d, "root-owned")
    _write(p)
    os.chmod(p, 0)
    with pytest.raises(RuntimeError, match="cannot open"):
        pagecache.evict(d)


def test_cold_fields_outcome():
    ok = pagecache.cold_fields({"pages_before": 10, "pages_after": 0, "bytes": 40960}, restart_done=True)
    assert (
        ok["cache_drop_outcome"] == "dropped" and ok["cache_drop_pages_before"] == 10 and ok["cache_drop_restart_done"]
    )
    bad = pagecache.cold_fields(None, error=RuntimeError("3 pages survived"), restart_done=True)
    assert bad["cache_drop_outcome"] == "drop failed" and "survived" in bad["cache_drop_error"]
    assert bad["cache_drop_pages_after"] is None


def test_drop_helper_carries_the_study_label():
    calls = []

    def helper(args, **kw):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, stdout="[]")

    pagecache.evict_volumes(["test"], run=helper)
    (args,) = calls
    assert ("--label", "mmdb.table_lanes=1") in zip(args, args[1:])


def _docker_ok():
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "image", "inspect", pagecache.HELPER_IMAGE], capture_output=True).returncode == 0


@pytest.mark.skipif(not _docker_ok(), reason="the helper image is not built here")
def test_volume_drop_from_a_helper_container():
    vol = "pc-test-" + uuid.uuid4().hex[:8]
    subprocess.run(["docker", "volume", "create", vol], check=True, capture_output=True)
    try:
        # a root-owned 0600 file, written and read back in a container, so the host user cannot read it
        subprocess.run(
            ["docker", "run", "--rm", "-v", f"{vol}:/v", "--entrypoint", "python3", pagecache.HELPER_IMAGE, "-c",
             "import os;p='/v/f';open(p,'wb').write(os.urandom(4<<20));os.chmod(p,0o600);open(p,'rb').read()"],
            check=True, capture_output=True,
        )  # fmt: skip
        info = pagecache.evict_volumes([vol])
        # pages_before is not asserted: a busy host may evict a warm page before the helper counts it
        assert info["files"] == 1 and info["bytes"] == 4 << 20 and info["pages_after"] == 0
        assert info["fs"] != "overlay"
    finally:
        subprocess.run(["docker", "volume", "rm", "-f", vol], capture_output=True)


# ---------------------------------------------------------------- the run envelope (T6)


def _envelope(tmp_dir, engine, store, writable=True):
    import table_cells as tc

    rows, ran = [], []

    def body(row, on_cap):
        ran.append(1)
        row.update({"outcome": "answered", "metrics": {}})

    cell = {"backend": "x", "lane": "t", "scale": "s", "workload": "w", "durability_class": "bounded"}
    out = tc.run_envelope(cell, engine, store, tmp_dir, "0", lambda r, hard=False: rows.append(r), writable, body)
    return out, ran


class _FakeEngine:
    klass = "in-process"
    name = "fake"

    def __init__(self, fn):
        self.fn = fn

    def open(self, store, run_dir, writable):
        self.fn(store, run_dir)

    def version(self):
        return "0"

    def settings(self):
        return {}

    def settings_ok(self):
        return True, {}

    def declares_durability(self):
        return False

    def run_stats(self):
        return {}

    def close(self):
        pass

    def is_syntax_error(self, e):
        return False


def test_envelope_records_the_drop_and_runs_the_queries(d):
    store = os.path.join(d, "store")
    os.makedirs(store)
    _write(os.path.join(store, "db"), sync=True)

    def fn(store_, run_dir):
        os.makedirs(run_dir, exist_ok=True)
        pagecache.copyfile(os.path.join(store_, "db"), os.path.join(run_dir, "db"))

    row, ran = _envelope(os.path.join(d, "run"), _FakeEngine(fn), store)
    assert ran and row["outcome"] == "answered"
    assert row["cache_drop_outcome"] == "dropped" and row["cache_drop_restart_done"] is True
    assert row["cache_drop_pages_after"] == 0 and row["cache_drop_bytes"] == 4 << 20


def test_envelope_runs_no_query_when_the_drop_failed(d):
    store = os.path.join(d, "store")
    os.makedirs(store)

    def fn(store_, run_dir):
        pagecache.DROPS.evict("copy", "/dev/shm")  # tmpfs: refused, recorded, not raised

    row, ran = _envelope(os.path.join(d, "run"), _FakeEngine(fn), store)
    assert not ran and row["outcome"] == "cache drop failed" and row["metrics"] == {}
    assert row["cache_drop_outcome"] == "drop failed" and "tmpfs" in row["error"]


def test_envelope_refuses_a_cell_whose_engine_dropped_nothing(d):
    store = os.path.join(d, "store")
    os.makedirs(store)
    row, ran = _envelope(os.path.join(d, "run"), _FakeEngine(lambda s, r: None), store)
    assert not ran and row["outcome"] == "cache drop failed" and row["cache_drop_outcome"] == "none"


def test_a_missing_path_is_refused_not_counted_as_dropped(d):
    with pytest.raises(RuntimeError, match="does not exist"):
        pagecache.evict(os.path.join(d, "nope"))
