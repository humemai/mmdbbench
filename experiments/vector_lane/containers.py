"""Containers of the vector lane: how a cell's container is labelled, and how it is removed on every exit path (humemai/mmdbbench#265).

A cell that runs in a container (pgvector) is a child process of the study driver, and the driver stops a `repeat` run of the two-slot pass with SIGTERM
when the other slot ends (PREREG-vector-lane.md section 5). Python's default action for SIGTERM ends the process at once: no `finally` runs, so the
container of a stopped cell stayed up and idle with its shared memory, and the Worker's lane admission then held the next claim (the 2026-12-04 night:
five containers after the pairs-r1 and pairs-r2 claims, one for each `repeat` run that got rc 143). The removal therefore does not rest on the cell's
own cleanup alone. Three layers, each enough for the one before it to fail:

1. `install_term_handlers()`: SIGTERM, SIGINT and SIGHUP end the cell with SystemExit, so the `finally` of `run_cell` closes the engine.
2. Every container carries the label `vector_lane=1` and the pid and start time of the process that made it. `sweep_dead_owners()` removes the labelled
   containers whose owner process is gone, whatever way it went (SIGKILL, the Worker ending the unit, a crash). It runs at the start and the end of every
   cell and after every pair and every phase of the driver. A container whose owner still lives is never touched, so the two cells of a pair do not
   remove each other's container, and a container without the label (another study's, a table lane's, a person's) is never listed.
3. The driver ends a repeat by signalling the process group of the cell, so the python process gets the signal also when `uv run` does not forward it.

The sweep reads the owner's pid in this host's /proc, so a harness that runs inside a container must not use it. A cell of an arm that has moved into one
container (`contained.py`, #1112) runs inside one: it has no docker, so every listing here is empty there, and the process that launched it does the sweeps.
"""

import os
import signal
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # experiments/: memory_peak.py
import memory_peak  # noqa: E402
import one_container  # noqa: E402

LABEL_KEY = "vector_lane"
LABEL = f"{LABEL_KEY}=1"
STUDY_LABEL = "mmdb.table_lanes=1"  # the label the table driver reads (`table_driver.foreign_containers`): in a mixed pass (mixed_pass.py) a table run does not count a vector container as foreign and void
PID_KEY = "vector_lane.pid"
START_KEY = "vector_lane.pid_start"


def pid_start(pid):
    """The start time of a process in clock ticks since boot (field 22 of /proc/<pid>/stat), None if there is no such process."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            data = f.read()
    except OSError:
        return None
    # The command name is in parentheses and may hold spaces: the fields after it start behind the last ")".
    return data[data.rindex(")") + 2 :].split()[19]


def owner_labels(pid=None):
    """The `--label` arguments of `docker run` that name the process that owns the container."""
    pid = pid or os.getpid()
    return [
        "--label",
        LABEL,
        "--label",
        STUDY_LABEL,
        "--label",
        f"{PID_KEY}={pid}",
        "--label",
        f"{START_KEY}={pid_start(pid)}",
    ]


def owner_alive(pid, start):
    """True while the process that has this pid and this start time exists (a pid that was given out again has another start time)."""
    return pid_start(pid) == start


def _docker(run, *args):
    r = run(["docker", *args], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def labelled(run=subprocess.run):
    """[(container id, owner pid, owner start)] of every container, running or not, that has the label of this harness."""
    if one_container.inside():
        return []
    rc, out, _ = _docker(
        run,
        "ps",
        "-a",
        "--no-trunc",
        "--filter",
        f"label={LABEL}",
        "--format",
        '{{.ID}}\t{{.Label "' + PID_KEY + '"}}\t{{.Label "' + START_KEY + '"}}',
    )
    if rc:
        return []
    rows = []
    for ln in out.splitlines():
        parts = ln.split("\t")
        if len(parts) == 3 and parts[0]:
            rows.append(tuple(parts))
    return rows


def note_oom_of(pid, run=subprocess.run):
    """`note_oom` for every container that the process `pid` owns: for a process that was ended from outside, before a sweep removes its containers (#952)."""
    for cid, owner, _ in labelled(run):
        if owner == str(pid):
            note_oom(cid, run)


def _parent_of(pid):
    """The parent pid of `pid` from /proc, or None when it is gone."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            data = f.read()
    except OSError:
        return None
    return int(data[data.rindex(")") + 2 :].split()[1])


def group_of(pid):
    """The process group of `pid` from /proc, or None when it is gone."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            data = f.read()
    except OSError:
        return None
    return int(data[data.rindex(")") + 2 :].split()[2])


def oom_under(pid, run=subprocess.run):
    """True when a container owned by `pid`, or by a process below it, ran out of memory: asked before that run is stopped, while the container exists (#952)."""
    for cid, owner, _ in labelled(run):
        p = int(owner) if owner.isdigit() else None
        while p and p > 1 and p != pid:
            p = _parent_of(p)
        if p == pid and oomed(cid, run):
            return True
    return False


def labelled_volumes(run=subprocess.run):
    """[(volume name, owner pid, owner start)] of every named volume that has the label of this harness."""
    if one_container.inside():
        return []
    rc, out, _ = _docker(
        run,
        "volume",
        "ls",
        "--filter",
        f"label={LABEL}",
        "--format",
        '{{.Name}}\t{{.Label "' + PID_KEY + '"}}\t{{.Label "' + START_KEY + '"}}',
    )
    if rc:
        return []
    rows = []
    for ln in out.splitlines():
        parts = ln.split("\t")
        if len(parts) == 3 and parts[0]:
            rows.append(tuple(parts))
    return rows


def sweep_dead_owners(run=subprocess.run, alive=owner_alive):
    """Remove every labelled container whose owner process is gone. Returns the ids removed. Never raises: a sweep is cleanup, not a result."""
    try:
        dead = [cid for cid, pid, start in labelled(run) if not (pid.isdigit() and alive(int(pid), start))]
        if dead:
            _docker(run, "rm", "-f", "-v", *dead)
        vols = [n for n, pid, start in labelled_volumes(run) if not (pid.isdigit() and alive(int(pid), start))]
        if vols:  # the named data volumes of served cells (`ServedEngine.volume_args`) that a killed cell left
            _docker(run, "volume", "rm", "-f", *vols)
        return dead
    except Exception as e:  # a daemon that does not answer must not turn a good cell into an error row
        print(f"container sweep skipped: {type(e).__name__}: {e}", file=sys.stderr)
        return []


PEAKS_MIB = {}  # container name -> its peak memory in MiB, read just before it is stopped (see memory_peak.container_peak_by_name_mib)


def recorded_peak_mib():
    """The highest peak among the containers this process has removed (None when none was read)."""
    vals = [v for v in PEAKS_MIB.values() if v is not None]
    return max(vals) if vals else None


OOM_KILLED = set()  # names of this process's containers that ran out of memory (`oomed`)


def oomed(name, run=subprocess.run):
    """True when the container `name` ran out of memory: killed for it (`State.OOMKilled`), or its log says its Java heap ran out (#1296)."""
    if _docker(run, "inspect", "-f", "{{.State.OOMKilled}}", name)[1].strip() == "true":
        return True
    return memory_peak.container_java_oom(name, run)


def note_oom(name, run=subprocess.run):
    """Read whether a container that is about to go ran out of memory (`oomed`)."""
    if oomed(name, run):
        OOM_KILLED.add(name)
        from . import limits  # here: `limits` imports this module

        limits.core.publish_cap_row(
            {"server_oom_killed": True}, ".oom"
        )  # a supervised build removes its container itself (#952)


def keep_evidence(name, run, *command):
    """With VECLANE_SERVER_LOG set, append what docker says about this container to that file, because the removal takes the server's log and exit state with it."""
    path = os.environ.get("VECLANE_SERVER_LOG")
    if path:
        got = run(["docker", *command, name], capture_output=True, text=True)
        with open(path, "a") as f:
            f.write(f"--- docker {command[0]} {name}\n{got.stdout or ''}{got.stderr or ''}")


def remove(name, run=subprocess.run):
    """Stop and remove one container by name, the way the cell that made it ends it. Errors are ignored: it may be gone already."""
    PEAKS_MIB[name] = memory_peak.container_peak_by_name_mib(name, run)
    keep_evidence(name, run, "inspect", "--format", "{{json .State}}")  # before the stop: did it end by itself?
    _docker(run, "stop", "-t", "5", name)
    note_oom(name, run)
    keep_evidence(name, run, "logs", "--tail", "4000")
    _docker(run, "rm", "-f", "-v", name)


def install_term_handlers():
    """Turn SIGTERM, SIGINT and SIGHUP into SystemExit once, so that `finally` blocks (the engine's close) run. A second signal while the cleanup
    runs is ignored, so that the cleanup is not cut short."""

    def handler(signum, frame):
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(s, signal.SIG_IGN)
        raise SystemExit(128 + signum)

    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, handler)
