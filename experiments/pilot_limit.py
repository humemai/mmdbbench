"""The query limit of the multi-client pilots (humemai/mmdbbench#1065), enforced from outside the process that sends the query.

An embedded call that stalls cannot be interrupted from a thread of its process, and it may hold the GIL. Each process therefore starts one small
watcher process. Every query is announced to it and withdrawn when it returns. When a query is still out after its limit and the grace period, the
watcher writes the record (`over_limit`) on the pilot's standard output and kills the pilot with all its processes. The rest of that run is not sent.
A call that returns within the grace period is counted as late by the driver, as before. Stdlib only.
"""

from contextlib import contextmanager
import itertools
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import time_limits  # noqa: E402

# A server ends a query at the limit and a served client gives up at CLIENT_WAIT_S. Both get to report before the pilot is killed.
GRACE_S = time_limits.CLIENT_WAIT_S - time_limits.QUERY_LIMIT_S + 10
# The process to kill, when queries are sent from its child processes (the transaction pilot).
ROOT_ENV = "MMDB_PILOT_ROOT"
_tokens = itertools.count()
_lock = threading.Lock()
_watcher = None


def _command():
    python = [sys.executable]
    # The musl server images run Python through a glibc loader, which the watcher needs as well.
    if os.path.basename(os.path.realpath("/proc/self/exe")).startswith("ld-"):
        argv = Path("/proc/self/cmdline").read_bytes().decode().split("\0")
        python = argv[: next(i for i, a in enumerate(argv) if "python" in os.path.basename(a)) + 1]
    return [*python, "-I", "-B", str(Path(__file__).resolve())]


def _send(message):
    global _watcher
    with _lock:
        if _watcher is None or _watcher[0] != os.getpid():
            out = sys.stdout.fileno()
            child = subprocess.Popen(
                [*_command(), os.environ.get(ROOT_ENV) or str(os.getpid()), str(out)],
                stdin=subprocess.PIPE,
                pass_fds=(out,) if out > 2 else (),
                start_new_session=True,
            )
            _watcher = os.getpid(), child
        pipe = _watcher[1].stdin
        pipe.write((json.dumps(message, default=repr) + "\n").encode())
        pipe.flush()


@contextmanager
def limit(seconds=None, grace_s=None, **facts):
    """One query, or one check that reads the store. `facts` go into the record of a run that the limit ends."""
    seconds = time_limits.QUERY_LIMIT_S if seconds is None else seconds
    token = f"{os.getpid()}-{next(_tokens)}"
    record = dict(
        facts,
        ok=False,
        over_limit=True,
        limit_s=seconds,
        argv=sys.argv[1:],
        errors=[f"over the {seconds} s limit: the call did not return and the run was ended"],
    )
    wait = seconds + (GRACE_S if grace_s is None else grace_s)
    _send({"arm": token, "deadline": time.monotonic() + wait, "record": record})
    try:
        yield
    finally:
        _send({"disarm": token})


def on_kill(command):
    """A command for the watcher to run when it has killed the pilot, such as the removal of a server that is not one of its processes."""
    _send({"on_kill": command})


def _below(root):
    """`root` and every process under it, parents first."""
    children = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            parent = int(stat.read_text().rsplit(")", 1)[1].split()[1])
        except OSError:
            continue
        children.setdefault(parent, []).append(int(stat.parent.name))
    found = [root]
    for pid in found:
        found.extend(children.get(pid, ()))
    return found


def watch(root, out):
    """Follow the announcements on standard input until it closes or a deadline passes."""
    armed, cleanup, pending = {}, [], b""
    while True:
        wait = None if not armed else max(0.0, min(d for d, _ in armed.values()) - time.monotonic())
        ready = select.select([0], [], [], wait)[0]
        # Taken before the read: one read takes all that the pipe holds, so a call that had returned by now is withdrawn before it is judged.
        now = time.monotonic()
        if ready:
            chunk = os.read(0, 65536)
            if not chunk:
                return
            *lines, pending = (pending + chunk).split(b"\n")
            for line in lines:
                message = json.loads(line)
                if "arm" in message:
                    armed[message["arm"]] = message["deadline"], message["record"]
                elif "on_kill" in message:
                    cleanup.append(message["on_kill"])
                else:
                    armed.pop(message["disarm"], None)
        for deadline, record in armed.values():
            if deadline <= now:
                # The record first: in a container, the end of the driver ends the watcher too. A reader that is gone or stuck does
                # not keep the pilot alive.
                try:
                    if select.select([], [out], [], 5)[1]:
                        os.write(out, (json.dumps(record) + "\n").encode())
                except OSError:
                    pass
                for pid in _below(root):
                    if pid != os.getpid():
                        try:
                            os.kill(pid, signal.SIGKILL)
                        except (ProcessLookupError, PermissionError):
                            pass
                for command in cleanup:
                    subprocess.run(
                        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=False
                    )
                return


if __name__ == "__main__":
    watch(int(sys.argv[1]), int(sys.argv[2]))
