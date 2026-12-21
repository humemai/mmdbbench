"""#862: a process that forks a supervised child starts no Java VM.

A forked child inherits a Java VM without its threads, and a lock that one of them held at the fork is never released. The stand-in for the VM is a thread of
this process that holds a lock for ever: a child forked while it holds the lock never gets it. The tests give the child a timeout on the lock, so a regression
fails with an exit code instead of hanging."""

import os
import sys
import threading
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("table_lanes", ""):
    sys.path.insert(0, os.path.join(HERE, d) if d else HERE)

import table_core as core  # noqa: E402

LOCK = threading.Lock()  # what a thread of the VM holds
STOP = threading.Event()
HUNG = 7


def start_vm_thread():
    """The engine work that starts the VM: a thread that takes the lock and keeps it until `STOP`."""
    STOP.clear()
    taken = threading.Event()

    def vm():
        with LOCK:
            taken.set()
            STOP.wait(60)

    threading.Thread(target=vm, daemon=True).start()
    assert taken.wait(10)


def child_takes_the_lock():
    got = LOCK.acquire(timeout=5)  # a hung child would wait here for ever without the timeout
    return 0 if got else HUNG


@pytest.fixture(autouse=True)
def release():
    yield
    STOP.set()
    with LOCK:  # the thread of the test has let go
        pass


def test_the_stand_in_hangs_a_child_forked_while_the_process_runs_the_work(tmp_path):
    start_vm_thread()  # the case of the issue: the engine work ran in the process that forks
    rc = core.run_supervised(child_takes_the_lock, str(tmp_path / "x.cap"), lambda slot, path: "killed")
    assert rc == HUNG


def test_engine_work_in_a_child_leaves_the_next_supervised_child_free(tmp_path):
    assert core.run_in_child(start_vm_thread) == 0  # the VM lives and dies in the child
    rc = core.run_supervised(child_takes_the_lock, str(tmp_path / "x.cap"), lambda slot, path: "killed")
    assert rc == 0


def test_a_load_after_engine_work_in_a_child_is_not_hung(tmp_path):
    assert core.run_in_child(start_vm_thread) == 0
    store = tmp_path / "store" / "e"
    rc = core.load_supervised(str(tmp_path), "e", str(store), "small", child_takes_the_lock)
    assert rc == 0


def test_run_in_child_returns_the_exit_code_and_one_for_an_exception():
    assert core.run_in_child(lambda: 3) == 3
    assert core.run_in_child(lambda: None) == 0

    def boom():
        raise ValueError("x")

    assert core.run_in_child(boom) == 1


def fake_jpype(monkeypatch, started):
    monkeypatch.setitem(sys.modules, "jpype", types.SimpleNamespace(isJVMStarted=lambda: started))


def test_a_running_java_vm_refuses_the_fork_at_once(tmp_path, monkeypatch):
    fake_jpype(monkeypatch, True)
    ran = []
    with pytest.raises(RuntimeError, match="Java VM is running"):
        core.run_supervised(lambda: ran.append(1) or 0, str(tmp_path / "x.cap"), lambda slot, path: "killed")
    with pytest.raises(RuntimeError, match="Java VM is running"):
        core.run_in_child(lambda: ran.append(1) or 0)
    assert ran == [] and os.listdir(tmp_path) == []  # nothing forked, no slot file made


def test_jpype_imported_but_no_vm_started_forks(tmp_path, monkeypatch):
    fake_jpype(monkeypatch, False)
    assert core.run_supervised(lambda: 0, str(tmp_path / "x.cap"), lambda slot, path: "killed") == 0


def test_the_guard_does_not_import_jpype(monkeypatch):
    monkeypatch.delitem(sys.modules, "jpype", raising=False)
    core.refuse_fork_with_jvm()
    assert "jpype" not in sys.modules
