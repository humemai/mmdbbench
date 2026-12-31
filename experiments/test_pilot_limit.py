"""The query limit of the multi-client pilots, with a short limit (`pilot_limit`)."""

import json
from pathlib import Path
import signal
import subprocess
import sys
import time

import pytest

HERE = Path(__file__).resolve().parent
TRIAL = """
import contextlib, ctypes, sys, threading, time
sys.path.insert(0, {here!r})
import multi_client, pilot_limit

pilot_limit.GRACE_S = 0.5

# Set when the other client has left the limit of its one request. The stalled request waits for it: once the interpreter is held below,
# that client could not leave its limit, and its request would be the one out longest.
other_done = threading.Event()
real_limit = pilot_limit.limit


@contextlib.contextmanager
def limit(*args, **facts):
    if facts.get("key") == "stall":
        other_done.wait()  # before the limit is armed, so that the wait itself can never be what the watcher ends
    with real_limit(*args, **facts):
        yield
    if facts.get("key") == "b":
        other_done.set()


pilot_limit.limit = limit


class Session:
    def all_rows(self):
        yield "a", 1
        yield "b", 1

    def read(self, key):
        if key == "stall":
            # PyDLL keeps the GIL through the call, as a stalled engine can: no thread of this process runs again.
            ctypes.{library}(None).sleep(600)
        return 1


@contextlib.contextmanager
def connect():
    session = Session()
    yield session, session


print("started", flush=True)
rows = {{"a": 1, "b": 1}}
multi_client.run_trial(connect, "read", rows, [[("a", 1), ("stall", 1)], [("b", 1)]], rows, deadline_s=2)
print("returned")
"""


@pytest.mark.parametrize("library", ["CDLL", "PyDLL"])
def test_a_stalled_query_ends_the_pilot_and_is_recorded(library):
    code = TRIAL.format(here=str(HERE), library=library)
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert done.returncode == -signal.SIGKILL, done.stderr
    started, line = done.stdout.splitlines()
    record = json.loads(line)
    assert started == "started"
    assert record["over_limit"] is True and record["ok"] is False and record["limit_s"] == 2
    assert (record["clients"], record["client"], record["key"]) == (2, 0, "stall")


def test_a_returning_query_is_not_recorded():
    code = TRIAL.format(here=str(HERE), library="CDLL").replace('("stall", 1)', '("a", 1)')
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == ["started", "returned"]


def test_a_stalled_client_process_ends_the_whole_pilot():
    """The transaction pilot's clients can be processes: `ROOT_ENV` names the process to end."""
    code = f"""
import os, subprocess, sys, time
sys.path.insert(0, {str(HERE)!r})
import pilot_limit

os.environ[pilot_limit.ROOT_ENV] = str(os.getpid())
client = '''
import sys, time
sys.path.insert(0, {str(HERE)!r})
import client_runner, pilot_limit
pilot_limit.GRACE_S, pilot_limit.time_limits.QUERY_LIMIT_S = 0.5, 0.5
with client_runner._pilot_guard():
    time.sleep(600)
'''
subprocess.run([sys.executable, "-I", "-c", client])
time.sleep(600)
"""
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert done.returncode == -signal.SIGKILL, done.stderr
    assert json.loads(done.stdout)["query"] == "operation"


def test_a_closed_output_does_not_keep_the_pilot_alive_and_cleanup_runs(tmp_path):
    mark = tmp_path / "cleaned"
    code = TRIAL.format(here=str(HERE), library="CDLL").replace(
        'print("started", flush=True)', f'pilot_limit.on_kill(["touch", {str(mark)!r}])'
    )
    child = subprocess.Popen([sys.executable, "-I", "-c", code], stdout=subprocess.PIPE)
    child.stdout.close()
    assert child.wait(timeout=60) == -signal.SIGKILL
    deadline = time.monotonic() + 10
    while not mark.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert mark.exists()


def test_other_queries_do_not_postpone_a_deadline():
    code = f"""
import sys, time
sys.path.insert(0, {str(HERE)!r})
import pilot_limit

pilot_limit.GRACE_S = 0.5
with pilot_limit.limit(0.5, query="stalled"):
    end = time.monotonic() + 20
    while time.monotonic() < end:
        with pilot_limit.limit(0.5):
            pass
print("returned")
"""
    done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, timeout=60)
    assert done.returncode == -signal.SIGKILL, done.stdout + done.stderr
    assert json.loads(done.stdout)["query"] == "stalled"
