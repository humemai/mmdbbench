"""vector_lane: a cell's container is removed on every exit path (humemai/mmdbbench#265). The first group fakes docker; the last test runs a real
container at tiny scale and is skipped where there is no docker or no image on the host."""

import os
import signal
import subprocess
import sys
import textwrap
import time
import types

import pytest

from vector_lane import containers, engines, queue_run

HERE = os.path.dirname(os.path.abspath(__file__))


def _proc_state(pid):
    """The state letter of /proc/<pid>/stat, None once the process is reaped (before the open: no such file; between the open and the read: no such process)."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            return f.read().split(")")[-1].split()[0]
    except (FileNotFoundError, ProcessLookupError):
        return None


class FakeDocker:
    """Answers `docker ps` with the rows it holds, honours the label filter, and records every other call."""

    def __init__(self, rows):
        self.rows = rows  # (id, labels dict)
        self.calls = []

    def __call__(self, argv, capture_output=True, text=True, errors=None, timeout=None):
        self.calls.append(argv)
        assert argv[0] == "docker"
        if argv[1] == "ps":
            want = argv[argv.index("--filter") + 1].removeprefix("label=")
            key, _, val = want.partition("=")
            out = [
                f"{cid}\t{lab.get(containers.PID_KEY, '')}\t{lab.get(containers.START_KEY, '')}"
                for cid, lab in self.rows
                if lab.get(key) == val
            ]
            return types.SimpleNamespace(returncode=0, stdout="\n".join(out) + "\n", stderr="")
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    def removed(self):
        return [a for c in self.calls if c[1] == "rm" for a in c[3:] if a != "-v"]


def test_the_one_container_of_a_cell_carries_the_harness_label_and_its_owner(monkeypatch, tmp_path):
    from vector_lane import contained

    seen = {}

    def command(argv, **kw):
        seen.update(kw, argv=argv)
        return ["true"]

    monkeypatch.setattr(contained.one_container, "command", command)
    monkeypatch.delenv("VECLANE_MEM_LIMIT_MB", raising=False)
    monkeypatch.delenv(contained.CIDFILE_ENV, raising=False)
    rc, oom, _ = contained.run(
        ["cell"],
        engines.PgVector,
        cpus="0-1",
        mem_gib=8,
        workdir=str(tmp_path),
        data_root=str(tmp_path),
        run_cmd=lambda a, **k: types.SimpleNamespace(returncode=0, stdout="sha256:x\n"),
    )
    assert (rc, oom) == (0, False)
    assert containers.LABEL in seen["labels"] and containers.STUDY_LABEL in seen["labels"]
    assert f"{containers.PID_KEY}={os.getpid()}" in seen["labels"]
    assert f"{containers.START_KEY}={containers.pid_start(os.getpid())}" in seen["labels"]
    assert seen["image"] == engines.PG_IMAGE and seen["memory_mib"] == 8192 and seen["shm_bytes"] == "5g"
    assert seen["env"]["VECLANE_MEM_LIMIT_MB"] == seen["env"]["TABLELANES_MEM_LIMIT_MB"] == "8192"


def test_inside_the_one_container_there_is_nothing_to_sweep(monkeypatch):
    monkeypatch.setattr(containers.one_container, "inside", lambda: True)
    fake = FakeDocker([("dead", {"vector_lane": "1"})])
    assert containers.sweep_dead_owners(run=fake) == [] and fake.calls == []


def test_only_the_server_data_of_a_launcher_that_is_gone_is_removed(tmp_path):
    from vector_lane import contained

    root = tmp_path / contained.SERVERS
    me = os.getpid()
    live = root / f"{me}-{containers.pid_start(me)}-0123abcd"
    dead = root / "2147483000-5-0123abcd"
    kept = [live, root / "server-2026-12-10", tmp_path / "server-2147483000-5-0123abcd"]
    for d in (*kept, dead):
        d.mkdir(parents=True)
    contained.sweep_server_dirs(str(tmp_path))
    assert all(d.is_dir() for d in kept) and not dead.exists()


def test_sweep_removes_only_labelled_containers_whose_owner_is_gone():
    me, start = str(os.getpid()), containers.pid_start(os.getpid())
    fake = FakeDocker(
        [
            ("live", {"vector_lane": "1", containers.PID_KEY: me, containers.START_KEY: start}),
            ("dead", {"vector_lane": "1", containers.PID_KEY: "2147483000", containers.START_KEY: "5"}),
            ("reused-pid", {"vector_lane": "1", containers.PID_KEY: me, containers.START_KEY: "1"}),
            ("no-owner-label", {"vector_lane": "1"}),
            ("foreign", {"mmdb.table_lanes": "1"}),  # another study's container: never listed, never removed
            ("bare", {}),
        ]
    )
    assert sorted(containers.sweep_dead_owners(run=fake)) == ["dead", "no-owner-label", "reused-pid"]
    assert sorted(fake.removed()) == ["dead", "no-owner-label", "reused-pid"]
    assert any("label=vector_lane=1" in c for c in fake.calls if c[1] == "ps")


def test_sweep_with_nothing_to_remove_calls_no_rm_and_a_dead_daemon_is_no_error():
    fake = FakeDocker([])
    assert containers.sweep_dead_owners(run=fake) == [] and fake.removed() == []

    def broken(argv, **kw):
        raise FileNotFoundError("docker")

    assert containers.sweep_dead_owners(run=broken) == []


def test_close_removes_the_container_even_when_the_connection_close_fails_or_open_never_finished(monkeypatch):
    calls = []
    monkeypatch.setattr(containers, "remove", lambda name, run=None: calls.append(name))
    e = engines.SurrealDBServer(engines.Config(8, "l2", 6, run_id="abc"))
    e.close()  # open() never ran: no connection, no name, nothing to do
    assert calls == []
    e.name = "vector_lane-abc"
    e.db = types.SimpleNamespace(close=lambda: (_ for _ in ()).throw(RuntimeError("connection lost")))
    with pytest.raises(RuntimeError):
        e.close()
    assert calls == ["vector_lane-abc"]


def test_remove_stops_then_removes(monkeypatch):
    monkeypatch.delenv("VECLANE_SERVER_LOG", raising=False)  # a cell run in this process by an earlier test sets it
    fake = FakeDocker([])
    containers.remove("vector_lane-abc", run=fake)
    assert [c[1] for c in fake.calls] == ["inspect", "stop", "inspect", "logs", "rm"] and fake.calls[4][-3:] == [
        "-f",
        "-v",
        "vector_lane-abc",
    ]


def test_run_cell_sweeps_at_its_start_and_its_end_and_closes_the_engine_when_the_run_is_cut_short(
    monkeypatch, tmp_path
):
    from vector_lane import cell, datasets

    order = []
    monkeypatch.setattr(containers, "sweep_dead_owners", lambda *a, **k: order.append("sweep"))

    class Cut(engines.Engine):
        arm = "cut"
        metrics = frozenset({"l2", "ip", "cosine", "l2sq"})
        breadth_kind = None

        def open(self):
            order.append("open")
            raise SystemExit(143)  # what the SIGTERM handler raises

        def close(self):
            order.append("close")

    monkeypatch.setitem(engines.ENGINES, "cut", Cut)
    monkeypatch.setattr(cell, "ENGINES", engines.ENGINES)
    monkeypatch.setattr(
        datasets,
        "load_dataset",
        lambda *a, **k: types.SimpleNamespace(
            n_base=1, queries=[], gt_ids=[], gt_scores=[], gt_source="x", files={}, base=None
        ),
    )
    with pytest.raises(SystemExit):
        cell.run_cell("cut", "sift1m", 1, "solo", str(tmp_path), str(tmp_path / "w"), None, n_base=1)
    assert order == ["sweep", "open", "close", "sweep"]


def test_sigterm_ends_a_cell_through_its_finally(tmp_path):
    """The failure of 2026-12-04: a SIGTERM ended the python process before any `finally` ran."""
    marker = tmp_path / "closed"
    script = textwrap.dedent(f"""
        import signal, sys
        sys.path.insert(0, {HERE!r})
        from vector_lane import containers
        containers.install_term_handlers()
        try:
            # The child may inherit a blocked SIGTERM from the test runner.
            signal.pthread_sigmask(signal.SIG_UNBLOCK, {{signal.SIGTERM}})
            signal.raise_signal(signal.SIGTERM)
        finally:
            open({str(marker)!r}, "w").write("closed")
    """)
    result = subprocess.run([sys.executable, "-c", script], timeout=20)
    assert result.returncode == 128 + signal.SIGTERM
    assert marker.read_text() == "closed"


def test_the_queue_driver_stops_a_run_through_its_whole_process_group(tmp_path):
    """`uv run` may not forward SIGTERM to the python below it: the driver signals the group, so a grandchild gets it too."""
    child = tmp_path / "grandchild.pid"
    code = (
        "import os, subprocess, sys, time\n"
        f"g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\nopen({str(child)!r}, 'w').write(str(g.pid))\ntime.sleep(60)"
    )
    p = subprocess.Popen([sys.executable, "-c", code], start_new_session=True)
    for _ in range(100):
        if child.exists() and child.read_text():
            break
        time.sleep(0.05)
    assert queue_run.stop_group(p, 20) == -signal.SIGTERM
    gpid = int(child.read_text())
    for _ in range(100):
        if containers.pid_start(gpid) is None or _proc_state(gpid) in (None, "Z"):
            break
        time.sleep(0.05)
    else:
        os.kill(gpid, signal.SIGKILL)
        pytest.fail("the grandchild of the stopped run is still running")


def _local_image():
    if subprocess.run(["which", "docker"], capture_output=True).returncode:
        return None
    for img in ("busybox", "alpine", "eclipse-temurin:25-jdk", "arcadedata/arcadedb:latest"):
        if subprocess.run(["docker", "image", "inspect", img], capture_output=True).returncode == 0:
            return img
    return None


@pytest.mark.skipif(_local_image() is None, reason="needs docker and a small local image")
def test_a_real_container_of_a_dead_owner_is_swept_and_a_live_one_is_not():
    img = _local_image()
    tag = f"vlt-{os.getpid()}"
    ids = []
    try:
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        for name, pid, start in (
            (f"{tag}-dead", dead.pid, "1"),
            (f"{tag}-live", os.getpid(), containers.pid_start(os.getpid())),
        ):
            r = subprocess.run(
                [
                    "docker",
                    "run",
                    "-d",
                    "--rm",
                    "--name",
                    name,
                    "--label",
                    containers.LABEL,
                    "--label",
                    f"{containers.PID_KEY}={pid}",
                    "--label",
                    f"{containers.START_KEY}={start}",
                    "--entrypoint",
                    "sleep",
                    img,
                    "60",
                ],
                capture_output=True,
                text=True,
            )
            assert r.returncode == 0, r.stderr
            ids.append(name)
        gone = containers.sweep_dead_owners()
        up = subprocess.run(
            ["docker", "ps", "-q", "--filter", f"name={tag}"], capture_output=True, text=True
        ).stdout.split()
        assert len(gone) == 1 and len(up) == 1
        assert (
            subprocess.run(
                ["docker", "ps", "-q", "--filter", f"name={tag}-live"], capture_output=True, text=True
            ).stdout.split()
            == up
        )
    finally:
        subprocess.run(["docker", "rm", "-f", *ids], capture_output=True)


def test_a_removed_server_leaves_its_state_and_log(tmp_path, monkeypatch):
    log = tmp_path / "server.log"
    monkeypatch.setenv("VECLANE_SERVER_LOG", str(log))
    done = []

    def run(command, **kwargs):
        done.append(command[1])
        return subprocess.CompletedProcess(command, 0, stdout=f"said by {command[1]}\n", stderr="")

    monkeypatch.setattr(containers.memory_peak, "container_peak_by_name_mib", lambda name, run: None)
    monkeypatch.setattr(containers, "note_oom", lambda name, run: None)
    containers.remove("server", run)
    assert done == ["inspect", "stop", "logs", "rm"]
    assert "said by inspect" in log.read_text() and "said by logs" in log.read_text()
