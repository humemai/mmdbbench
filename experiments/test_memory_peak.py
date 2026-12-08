"""memory_peak: the one cell-peak measurement of the vector driver and of table_driver (humemai/mmdbbench#378), over fake cgroup files."""
import subprocess

import memory_peak as mp

MIB = 1048576


def _fake_proc(tmp_path, pid, cgpath):
    d = tmp_path / "proc" / str(pid)
    d.mkdir(parents=True)
    (d / "cgroup").write_text(f"0::{cgpath}\n")


def _fake_scope(tmp_path, rel, peak_bytes):
    d = tmp_path / "cg" / rel.lstrip("/")
    d.mkdir(parents=True, exist_ok=True)
    (d / "memory.peak").write_text(f"{peak_bytes}\n")


def test_cgroup_peak_is_the_memory_peak_of_the_scope_the_pid_is_in(tmp_path):
    _fake_proc(tmp_path, 42, "/user.slice/run-r1.scope")
    _fake_scope(tmp_path, "user.slice/run-r1.scope", 700 * MIB)
    assert mp.cgroup_peak_mib(42, str(tmp_path / "proc"), str(tmp_path / "cg")) == 700.0


def test_cgroup_peak_is_none_when_nothing_can_be_read(tmp_path):
    assert mp.cgroup_peak_mib(1, str(tmp_path / "proc"), str(tmp_path / "cg")) is None          # no /proc entry
    _fake_proc(tmp_path, 7, "/user.slice/gone.scope")
    assert mp.cgroup_peak_mib(7, str(tmp_path / "proc"), str(tmp_path / "cg")) is None          # scope has no memory.peak
    _fake_scope(tmp_path, "user.slice/gone.scope", "garbage")
    assert mp.cgroup_peak_mib(7, str(tmp_path / "proc"), str(tmp_path / "cg")) is None          # unreadable number
    d = tmp_path / "proc" / "8"
    d.mkdir()
    (d / "cgroup").write_text("12:memory:/old\n")
    assert mp.cgroup_peak_mib(8, str(tmp_path / "proc"), str(tmp_path / "cg")) is None          # cgroup v1 has no `0::` line


def test_container_peak_is_read_from_the_systemd_scope_then_the_cgroupfs_path(tmp_path):
    _fake_scope(tmp_path, "system.slice/docker-abc.scope", 3 * MIB)
    _fake_scope(tmp_path, "docker/def", 5 * MIB)
    root = str(tmp_path / "cg")
    assert mp.container_peak_mib("abc", root) == 3.0
    assert mp.container_peak_mib("def", root) == 5.0
    assert mp.container_peak_mib("none", root) is None


def test_container_peak_by_name_asks_docker_for_the_id(tmp_path):
    _fake_scope(tmp_path, "system.slice/docker-abc123.scope", 3 * MIB)
    root = str(tmp_path / "cg")
    ok = lambda args, **kw: subprocess.CompletedProcess(args, 0, "abc123\n", "")
    gone = lambda args, **kw: subprocess.CompletedProcess(args, 1, "", "No such object")
    no_docker = lambda args, **kw: (_ for _ in ()).throw(FileNotFoundError("docker"))
    assert mp.container_peak_by_name_mib("c", ok, root) == 3.0
    assert mp.container_peak_by_name_mib("c", gone, root) is None
    assert mp.container_peak_by_name_mib("c", no_docker, root) is None


def test_run_peak_is_the_cgroup_peak_plus_the_container_peak():
    assert mp.run_peak_mib(700.0, 2000.0) == 2700.0
    assert mp.run_peak_mib(700.0, None) == 700.0            # an in-process engine has no container
    assert mp.run_peak_mib(None, 2000.0) == 2000.0
    assert mp.run_peak_mib(None, None) is None              # no reading: no figure, the cell keeps the cap


def test_watch_keeps_the_highest_reading_and_ignores_unreadable_polls():
    seq = iter([100.0, 300.0, None, 250.0])
    w = mp.Watch(1, read=lambda pid: next(seq))
    assert w.peak_mib is None
    assert [w.poll() for _ in range(4)] == [100.0, 300.0, 300.0, 300.0]
    assert w.peak_mib == 300.0
