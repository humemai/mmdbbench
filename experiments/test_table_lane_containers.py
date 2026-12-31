"""table_lanes: a stopped filler leaves no PostgreSQL container behind (humemai/mmdbbench#370). Docker is faked; nothing here needs a daemon."""

import os
import signal
import subprocess
import sys
import textwrap
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
TL = os.path.join(HERE, "table_lanes")
if TL not in sys.path:
    sys.path.insert(0, TL)

import table_cells as cells  # noqa: E402
import table_driver as driver  # noqa: E402
import table_engines as engines  # noqa: E402


def _pg():
    return engines.PostgresEngine(cpus="0", mem_gb=1)


def test_the_container_name_is_recorded_before_docker_run_returns(monkeypatch):
    """A stop that ends `docker run -d` early must still find the name: close() removes by name."""
    calls = []

    def run(argv, *a, **k):
        calls.append(list(argv))
        raise SystemExit(143)  # the stop arrives inside `docker run -d`

    monkeypatch.setattr(engines.subprocess, "run", run)
    monkeypatch.setattr(
        engines, "_sh", lambda *a, **k: calls.append(list(a)) or types.SimpleNamespace(stdout="", stderr="")
    )
    monkeypatch.syspath_prepend(
        os.path.join(os.path.dirname(os.path.abspath(engines.__file__)), "..", "time_series_lane")
    )
    import time_series_engines  # a PostgreSQL-based server that still runs in a container of its own

    e = time_series_engines.TsTimescale(cpus="0", mem_gb=1)
    with pytest.raises(SystemExit):
        e._start("vol")
    assert e.cname.startswith("ts-tsdb-")
    e.close()
    assert ["docker", "rm", "-f", "-v", e.cname] in calls


def test_a_stop_during_docker_run_waits_for_the_call_then_exits(tmp_path):
    """SIGTERM inside `term_deferred` is raised when the block ends, so the container's name is known; outside it ends the run through its `finally`."""
    marker = tmp_path / "log"
    script = textwrap.dedent(f"""
        import sys, time
        sys.path.insert(0, {TL!r})
        import table_engines as engines
        engines.install_term_handlers()
        log = open({str(marker)!r}, "w")
        try:
            with engines.term_deferred():
                print("ready", flush=True)
                time.sleep(1.0)                                  # the `docker run -d` call
                log.write("run returned\\n"); log.flush()
            log.write("not reached\\n")
        finally:
            log.write("finally\\n"); log.close()
    """)
    p = subprocess.Popen([sys.executable, "-c", script], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "ready"
    p.send_signal(signal.SIGTERM)
    assert p.wait(timeout=20) == 128 + signal.SIGTERM
    assert marker.read_text() == "run returned\nfinally\n"


def test_a_stopped_run_closes_its_engine(tmp_path):
    """The envelope used to re-raise SystemExit before `eng.close()`: the container of a run ended by SIGTERM stayed up."""
    closed = []

    class Eng(engines.Engine):
        def open(self, *a):
            raise SystemExit(143)

        def close(self):
            closed.append(1)

    cell = {"lane": "olap", "backend": "x", "workload": "w", "durability_class": "-"}
    with pytest.raises(SystemExit):
        cells.run_envelope(
            cell, Eng(), str(tmp_path), str(tmp_path), "0", lambda row, hard: None, False, lambda row, cap: None
        )
    assert closed == [1]


def test_kill_removes_what_the_stopped_child_started(monkeypatch):
    log = []
    monkeypatch.setattr(driver, "_docker", lambda *a: log.append(a) or [])
    r = object.__new__(driver.Run)
    r.p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    r.t1, r.run_id = None, "abc123abc123"
    r.kill()
    assert r.t1 is not None and r.p.poll() is not None
    assert ("ps", "-aq", "--filter", "label=mmdb.table_lanes.run=abc123abc123") in log
    assert "abc123abc123" in driver.ENDED


@pytest.mark.parametrize("checking", [False, True])
def test_queue_stop_discards_only_private_scratch(tmp_path, monkeypatch, checking):
    run = object.__new__(driver.Run)
    run.run_id = "private"
    copy = tmp_path / "run" / run.run_id
    copy.mkdir(parents=True)
    (copy / "db").write_bytes(b"copy")
    run.run_dir = str(copy)
    slot = tmp_path / "private.cap"
    run.slot_path = str(slot)
    handle = run.slot = driver.core.CapSlot(run.slot_path, create=True)
    retained = [tmp_path / "store" / "db", copy.parent / "other" / "db", tmp_path / "private.out"]
    retained.extend(tmp_path / ("private.cap" + ext) for ext in (".partial", ".extra", ".oom"))
    for item in retained:
        item.parent.mkdir(parents=True, exist_ok=True)
        item.write_bytes(b"keep")
    (copy / "link").symlink_to(retained[0].parent, target_is_directory=True)
    run.p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    run.t1 = None
    if checking:
        run.check = run.p
        run.p = subprocess.Popen([sys.executable, "-c", "pass"])
        assert run.p.wait(timeout=10) == 0
        run.t1 = 1
        run.check_result = {}

    def cleanup(run_id):
        assert run_id == run.run_id and (run.check if checking else run.p).poll() is not None
        assert copy.exists()

    monkeypatch.setattr(driver, "cleanup_run", cleanup)
    driver._Proc(run).kill()
    assert not copy.exists() and not slot.exists() and handle.m.closed and handle.f.closed
    assert all(item.read_bytes() == b"keep" for item in retained)


def test_two_processes_without_a_run_id_never_share_a_run_label():
    """Cleanup removes containers and volumes by the run label. With one shared id (`manual`), a test that ran `cleanup_run` on it and a later `sweep_ended` in the same
    process removed the loaded stores of a smoke that ran at the same time: `Permission denied` (SurrealDB) and `database "works" does not exist` (PostgreSQL)."""

    def label(**env):
        base = {k: v for k, v in os.environ.items() if k != "TABLELANES_RUN_ID"}
        code = "import table_engines; print(table_engines.RUN_LABEL)"
        r = subprocess.run([sys.executable, "-c", code], cwd=TL, env=dict(base, **env), capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return r.stdout.strip()

    assert label() != label()
    assert label(TABLELANES_RUN_ID="run-7") == "mmdb.table_lanes.run=run-7"


def test_sweep_removes_a_container_created_after_its_run_was_cleaned_up(monkeypatch):
    """The failure of 2026-12-04: the container appeared 9 ms after the filler ended and after `cleanup_run` had listed none."""
    state = {"containers": [], "removed": []}

    def lines(*a):
        if a[0] == "ps":
            return [f"{cid} {run}" for cid, run in state["containers"]]
        return []

    def docker(*a):
        if a[0] == "ps":
            return [cid for cid, run in state["containers"] if a[-1] == f"label=mmdb.table_lanes.run={run}"]
        if a[0] == "rm":
            state["removed"] += a[3:]
        return []

    monkeypatch.setattr(driver, "_docker", docker)
    monkeypatch.setattr(driver, "_docker_lines", lines)
    monkeypatch.setattr(driver, "ENDED", set())
    driver.cleanup_run("run-late")  # lists nothing: the container does not exist yet
    state["containers"] = [("late", "run-late"), ("live", "run-live"), ("other-study", "")]
    assert state["removed"] == []
    driver.sweep_ended()
    assert state["removed"] == ["late"]  # a live run's container and a foreign one stay
