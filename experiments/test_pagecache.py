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
    mi.write_text(
        "1 0 8:1 / / rw - overlay overlay rw,lowerdir=/a\n2 1 8:2 /vol /data rw - ext4 /dev/sda2 rw\n"
    )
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
    assert ok["cache_drop_outcome"] == "dropped" and ok["cache_drop_pages_before"] == 10 and ok["cache_drop_restart_done"]
    bad = pagecache.cold_fields(None, error=RuntimeError("3 pages survived"), restart_done=True)
    assert bad["cache_drop_outcome"] == "drop failed" and "survived" in bad["cache_drop_error"]
    assert bad["cache_drop_pages_after"] is None


def _docker_ok():
    r = subprocess.run(["docker", "image", "inspect", pagecache.HELPER_IMAGE], capture_output=True)
    return r.returncode == 0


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
        assert info["files"] == 1 and info["pages_before"] > 0 and info["pages_after"] == 0
        assert info["fs"] != "overlay"
    finally:
        subprocess.run(["docker", "volume", "rm", "-f", vol], capture_output=True)
