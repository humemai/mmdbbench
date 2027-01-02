"""Shared pieces of the table-lane harness: constants, checksums, rows, statistics, answer checks, the schedule.

Stdlib only, so every engine's environment can import it. The rules are those of PREREG-pass-1.md; a constant here that
differs from that file is a bug in one of the two, and test_table_lanes_core.py pins the ones that matter.
"""

import hashlib
import argparse
import gc
import json
import math
import mmap
import os
import re
import random
import statistics
import signal
import struct
import subprocess
import sys
import threading
import time

sys.path.insert(
    0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)  # experiments/: shared_queue.py (stdlib only)
import one_container  # noqa: E402
import memory_peak  # noqa: E402
import pagecache  # noqa: E402
import time_limits  # noqa: E402
import hostjob  # noqa: E402
import shared_queue as sq  # noqa: E402

HARNESS = "table_lanes/2"

# A forked child must not collect what it inherits. The parent can have garbage whose finalizer waits for a lock, and the thread that holds it does not come
# with the fork: the child then hangs in its first collection. The collector leaves frozen objects alone. Only a process that was not forked freezes and thaws:
# a child that forks again (a server launcher does) keeps what it inherited frozen, and what it made itself stays collectible.
_forked = False


def _mark_forked():
    global _forked
    _forked = True


def _freeze_own():
    if not _forked:
        gc.freeze()


def _thaw_own():
    if not _forked:
        gc.unfreeze()


os.register_at_fork(before=_freeze_own, after_in_parent=_thaw_own, after_in_child=_mark_forked)


# ---------------------------------------------------------------- the cap seen from the driver (#725)
# The in-child cap is a threading.Timer: an embedded engine that holds the GIL for a whole call keeps it from running. So the child also writes the deadline of the
# execution it is in into a small shared-memory file (a memory store, no syscall and no fork) and the driver, a process of its own, ends a child that is past it.
CAP_SLOT_ENV = "MMDB_CAP_SLOT"
CAP_GRACE_S = float(
    os.environ.get("MMDB_CAP_GRACE_S") or 10.0
)  # the driver acts this long after the deadline: the in-child timer gets the first chance and writes the richer row
_SLOT_ENTRY = struct.Struct("dd")  # (deadline on CLOCK_MONOTONIC, cap seconds); deadline 0 = no execution running
_SLOTS = 65  # entry 0: the run itself; entry t + 1: key-value client t; the last entry: the whole cell (`CELL_SLOT`, mmdbbench#857)
CELL_SLOT = _SLOTS - 1
CAP_CLIENTS = _SLOTS - 2  # the most key-value clients one run can have a cap entry for (#732)


class CapSlot:
    """The shared-memory file of one run: `arm(i, cap_s)` before an execution, `disarm(i)` after it, `overdue(grace)` from the driver."""

    SIZE = _SLOTS * _SLOT_ENTRY.size

    def __init__(self, path, create=False):
        if create:
            with open(path, "wb") as f:
                f.write(b"\0" * self.SIZE)
        self.path = path
        self.f = open(path, "r+b")
        self.m = mmap.mmap(self.f.fileno(), self.SIZE)

    def arm(self, i, cap_s):
        _SLOT_ENTRY.pack_into(self.m, i * _SLOT_ENTRY.size, time.monotonic() + cap_s, float(cap_s))

    def disarm(self, i):
        _SLOT_ENTRY.pack_into(self.m, i * _SLOT_ENTRY.size, 0.0, 0.0)

    def overdue_entry(self, grace=0.0):
        """(entry, cap seconds) of the first execution past its deadline plus `grace`, or None. The whole-cell entry is looked at first, so a cell that is over its limit is said so."""
        now = time.monotonic()
        for i in [CELL_SLOT] + list(range(_SLOTS - 1)):
            deadline, cap = _SLOT_ENTRY.unpack_from(self.m, i * _SLOT_ENTRY.size)
            if deadline > 0.0 and now > deadline + grace:
                return i, cap
        return None

    def overdue(self, grace=0.0):
        """The cap (seconds) of the first execution past its deadline plus `grace`, or None."""
        hit = self.overdue_entry(grace)
        return None if hit is None else hit[1]

    def close(self):
        try:
            self.m.close()
            self.f.close()
        except (OSError, ValueError, BufferError):
            pass


_child = threading.local()
_slot_cache = {}


def set_slot_index(i):
    """The entry this thread arms (key-value client t uses t + 1)."""
    _child.index = i


def child_slot():
    """The run's slot in this process, or None when the driver did not give one (a run outside the driver, a unit test)."""
    path = os.environ.get(CAP_SLOT_ENV)
    if not path:
        return None
    if path not in _slot_cache:
        try:
            _slot_cache[path] = CapSlot(path)
        except (OSError, ValueError):
            _slot_cache[path] = None
    return _slot_cache[path]


def arm_cap(cap_s):
    sl = child_slot()
    if sl is not None:
        sl.arm(getattr(_child, "index", 0), cap_s)
        _child.deadline = time.monotonic() + cap_s


CELL_LIMIT_ENV = (
    "MMDB_CELL_LIMIT_S"  # a kit or a test sets the limit of a whole cell (seconds); unset, the size's own figure below
)
CELL_LIMIT_S_BY_SIZE = time_limits.CELL_LIMIT_S_BY_SIZE  # one whole query cell, in seconds, equal for every engine (small decided 2026-12-20, mmdbbench#857; large 2026-12-31, #174)


def cell_limit_s(scale=None, size=None):
    """The limit in seconds of one whole query cell at this scale (or size), or None. The variable `MMDB_CELL_LIMIT_S` replaces it (a test, a kit)."""
    env = os.environ.get(CELL_LIMIT_ENV)
    if env:
        return float(env)
    return CELL_LIMIT_S_BY_SIZE.get(size or size_of_scale(scale))


class cell_limit:
    """The limit of a whole cell, seen from outside the process that runs it: the deadline goes into the cap file's own entry and the driver, a process that opens
    no engine, ends the run, its descendants and (through the run's cleanup) its server when the deadline is past. The same file and the same driver step as the
    limit of one query. A no-op without a limit or outside the driver."""

    def __init__(self, limit_s):
        self.limit_s = limit_s

    def __enter__(self):
        sl = child_slot()
        if self.limit_s is not None and sl is not None:
            sl.arm(CELL_SLOT, self.limit_s)
            _child.cell_deadline = time.monotonic() + self.limit_s
        return self

    def passed(self):
        """True when the cell came back after its deadline but before the driver acted (the grace period): it is over its limit as well."""
        deadline = getattr(_child, "cell_deadline", None)
        return deadline is not None and time.monotonic() > deadline

    def __exit__(self, *a):
        sl = child_slot()
        if sl is not None:
            sl.disarm(CELL_SLOT)
        _child.cell_deadline = None


CHECK_LIMIT_ENV = "MMDB_CHECK_LIMIT_S"


def check_limit_s(scale=None):
    """The limit in seconds of the check of the database after a TPC-C cell: its own, the figure of a whole cell. `MMDB_CHECK_LIMIT_S` replaces it."""
    return float(os.environ.get(CHECK_LIMIT_ENV) or CELL_LIMIT_S_BY_SIZE[size_of_scale(scale)])


def over_limit_fields(limit_s):
    """The fields of a row of a cell that passed its limit: the outcome of the existing time bound, `over cap`, with the scope named."""
    cap = int(limit_s) if float(limit_s).is_integer() else limit_s
    return {
        "outcome": "over cap",
        "cap_s": cap,
        "cap_scope": "cell",
        "error": f"the cell passed its limit of {cap} s; the run was stopped",
        "valid": True,
        "metrics": {},
    }


def disarm_cap():
    sl = child_slot()
    if sl is not None:
        sl.disarm(getattr(_child, "index", 0))
    _child.deadline = None  # a disarmed step has no deadline for `exit_if_late`


def exit_if_late():
    """Called by a supervised step when its work has ended: a step that came back after its deadline but before the supervisor acted (the grace period) is over
    the cap too. A marker file tells the supervisor, and this process ends at once with the over-cap code."""
    deadline = getattr(_child, "deadline", None)
    path = os.environ.get(CAP_SLOT_ENV)
    if deadline is not None and path and time.monotonic() > deadline:
        open(path + ".late", "w").close()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(OVER_CAP_EXIT)
    _child.deadline = None


def disarm_query():
    """The end of one query of an untimed check: disarm, and end the process as over the cap when the query came back after its deadline."""
    exit_if_late()
    disarm_cap()


def publish_cap_row(row, suffix=".partial"):
    """The row so far, for the driver to complete with the over-cap fields if it has to end the run (called once, outside every timed span)."""
    path = os.environ.get(CAP_SLOT_ENV)
    if not path:
        return
    tmp = path + suffix + ".tmp"
    with open(tmp, "w") as f:
        json.dump(row, f, default=str)
    os.replace(tmp, path + suffix)


# ---------------------------------------------------------------- the limits of a step, seen from outside the process that does the work (#846)
# One mechanism for the untimed check of the queries (300 s per query) and for a load with its index build (one limit per size): the step runs in a child process
# that writes its deadline into the slot file above, and the parent, which opens no engine, ends the child when the deadline is past. Embedded SurrealDB holds
# the interpreter for a whole call, so nothing inside the child, a timer thread included, could end it.
OVER_CAP_EXIT = 3  # a query passed the cap and the check ended with it: the forms file has it, and the next start goes on with the next query
CAP_FILES = (
    "",
    ".begun",
    ".extra",
    ".partial",
    ".late",
    ".oom",
    ".opening",
)  # what the supervisor of a slot leaves in the work folder, removed when it ends
LOAD_CAP_S_BY_SIZE = time_limits.LOAD_CAP_S_BY_SIZE  # one load with its index build, in seconds, equal for every engine (small decided 2026-12-19; large 2026-12-31, #174); a query keeps 300 s at every size
RESOURCE_ATTRS = (
    "cname",
    "run_vol",
    "run_vols",
    "golden_vol",
    "volume",
)  # what an engine object calls its server container and its volumes
RUN_ATTRS = (
    "cname",
    "run_vol",
    "run_vols",
)  # the per-run ones: a query over its cap may remove only these, never the loaded store (`golden_vol`, `volume`)


def size_of_scale(scale):
    """`small` or `large` from a lane's scale name (`tpch_small`, `beir_hotpotqa_large`, `devops_small`): every lane runs the small size today, and a name that says
    `large`, `medium` or `extra` is not one of them."""
    return "large" if str(scale).rsplit("_", 1)[-1] in ("large", "medium", "extra") else "small"


def load_cap_s(scale=None, size=None):
    """The limit in seconds of one load with its index build at this scale (or size), or None."""
    return LOAD_CAP_S_BY_SIZE.get(size or size_of_scale(scale))


def write_json_atomic(path, obj, indent=1):
    """The file is replaced in one step: a process ended while it writes leaves the old file whole."""
    with open(path + ".tmp", "w") as f:
        json.dump(obj, f, indent=indent, default=str)
    os.replace(path + ".tmp", path)


_ARMED = [None]  # the kill evidence of this process as it was when its query was armed (`kill_baseline`)


def kill_baseline(names=()):
    """The kill evidence now, to compare with later: the count of this cgroup and the state of the server containers `names`. A kill that is in it already belongs
    to an earlier query, not to the one that starts (#952)."""
    return {
        "cgroup": memory_peak.oom_kill_count(),
        "servers": {n: memory_peak.container_oom_state(n) for n in names if n},
    }


def arm_kills(names=()):
    """Start the kill evidence of one query: forget the mark of an earlier one and take the baseline. Returns the baseline, for a parent that asks later."""
    if os.environ.get(CAP_SLOT_ENV):
        try:
            os.remove(os.environ[CAP_SLOT_ENV] + ".oom")
        except FileNotFoundError:
            pass
    _ARMED[0] = kill_baseline(names)
    return _ARMED[0]


def arm_query(key, form, eng=None, tried=(), cap_s=None, deadline=True):
    """Before one query of an untimed check: the row to record if the supervisor has to end the process, the kill evidence, then the deadline. The first and the last
    are no-ops outside a supervised run. `deadline=False`: a step that has no cap, only the row for a kill."""
    cap_s = CAP_S if cap_s is None else cap_s
    resources = resources_of(eng, RUN_ATTRS)
    before = arm_kills([resources.get("cname")])
    publish_cap_row(
        {
            "key": key,
            "form": {
                "outcome": "over cap",
                "error": f"form {form} passed the cap of {cap_s} s",
                "tried": list(tried) + [{"form": form, "status": "over cap"}],
            },
            "before": before,
            **resources,
        },
        ".extra",
    )
    if deadline:
        arm_cap(cap_s)


def resources_of(eng, attrs=RESOURCE_ATTRS):
    out = {k: getattr(eng, k, None) for k in attrs} if eng is not None else {}
    if "run_vol" in out and not out["run_vol"] and getattr(eng, "own_volume", False):
        out["run_vol"] = getattr(eng, "volume", None)  # a per-run copy that the adapter keeps under `volume`
    if "run_vols" in out:  # a stack with a copy per server keeps them in a list or a dict
        vols = out["run_vols"]
        vols = vols.values() if isinstance(vols, dict) else vols
        out["run_vols"] = list(vols) if isinstance(vols, (list, tuple, type({}.values()))) else None
    return out


def track_resources(eng, every_s=2.0, begin_load=True):
    """In a supervised load: write the names of the engine's server container and volumes when they appear, so that the parent can remove them. A served engine
    holds no interpreter lock while it waits on its server, so this thread runs; an embedded engine has no container. An untimed check passes `begin_load=False`:
    it must not remove the record and `load.json` of a load that finished in a parent process (a smoke)."""
    if begin_load:
        _begin_load()
        # the containers of the engine, as the meter of a cell takes them (table_cells.py)
        memory_peak.start_stages(
            server_names=lambda: getattr(eng, "container_names", lambda: [getattr(eng, "cname", None)])(),
            # a server inside the test's one container is in the scope that the meter reads: there is no other container to wait for (#1112)
            served=getattr(eng, "klass", "in-process") != "in-process" and not getattr(eng, "server_in_scope", False),
        )
        if step_limit_mb() is not None:
            _watch_server_peak(eng)
    path = os.environ.get(CAP_SLOT_ENV)
    if not path:
        return

    def run():
        last = None
        while True:
            now = resources_of(eng)
            if now != last:
                last = now
                publish_cap_row({"key": "load", **now}, ".extra")
            time.sleep(every_s)

    threading.Thread(target=run, daemon=True).start()


def remove_server_detached(eng):
    """Remove the engine's server container and its volumes in a process of its own: the caller goes on at once, and neither a slow docker nor the query that
    ends when its server stops can hold it or change the recorded outcome."""
    names = {k: getattr(eng, k, None) for k in RESOURCE_ATTRS}
    vols = []
    for k, v in names.items():
        if k != "cname" and v:
            vols += [v] if isinstance(v, str) else list(v.values() if isinstance(v, dict) else v)
    vols = [
        v for v in vols if not os.path.isabs(v)
    ]  # a data directory is no volume (and its path must not reach docker in pieces)
    _remove_detached([names["cname"]] if names["cname"] else [], vols)


def _remove_detached(containers, vols):
    import subprocess

    if containers or vols:
        subprocess.Popen(
            [
                "sh",
                "-c",
                'for c in $1; do docker rm -f -v "$c"; done; for v in $2; do docker volume rm -f "$v"; done',
                "sh",
                " ".join(containers),
                " ".join(vols),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


def run_resources():
    """(containers, volumes) that carry this run's label now, or None when they cannot be listed. A check opens engines that no slot file names (the bulk load check and
    the durability record of a lane, a read and a write copy open at once), so what a check that was ended from outside left is what is here and was not there before."""
    tl = sys.modules.get("table_engines")
    if tl is None:
        return None
    out = []
    for cmd in (["ps", "-aq"], ["volume", "ls", "-q"]):
        try:
            r = subprocess.run(
                ["docker", *cmd, "--filter", "label=" + tl.RUN_LABEL], capture_output=True, text=True, timeout=60
            )
        except (OSError, subprocess.SubprocessError):
            return None
        if r.returncode:
            return None
        out.append(set(r.stdout.split()))
    return tuple(out)


def remove_started_since(before):
    """Remove the containers and volumes of this run that appeared since `before` (`run_resources`): never a store that was loaded before the check began."""
    now = run_resources() if before is not None else None
    if now is not None:
        _remove_detached(sorted(now[0] - before[0]), sorted(now[1] - before[1]))


def mark_server_oom(names):
    """Before the containers `names` are removed inside a supervised or driver-run step: leave word when the kernel had killed one for memory, because after the removal
    nothing says it (#952). A kill from before the armed query is not marked."""
    if not os.environ.get(CAP_SLOT_ENV):
        return
    before = (_ARMED[0] or {}).get("servers", {})
    if any(memory_peak.killed_since(before.get(n), memory_peak.container_oom_state(n)) for n in names if n):
        publish_cap_row({"server_oom_killed": True}, ".oom")


def _baseline(slot, slot_path):
    """The baseline to compare with: in the process that armed, its own; in a supervisor, the one the child published, or the count when the child was started."""
    if slot is None and _ARMED[0] is not None:
        return _ARMED[0]
    try:
        with open(slot_path + ".extra") as f:
            before = json.load(f).get("before")
    except (OSError, ValueError, TypeError):
        before = None
    return before or {"cgroup": getattr(slot, "oom_kills0", None)}


def killed_for_memory(slot=None, slot_path=None, names=(), before=None):
    """True when something of a supervised step or query was killed for memory since it started: a server it removed itself (`mark_server_oom`), one of its server
    containers (`names`, by default those of the baseline), or a process of its own (the kernel's kill count of this cgroup rose). Asked before the containers are
    removed."""
    slot_path = slot_path or os.environ.get(CAP_SLOT_ENV)
    before = before or _baseline(slot, slot_path)
    if slot_path and os.path.exists(slot_path + ".oom"):
        return True
    servers = before.get("servers") or {}
    for n in [n for n in names if n] or list(servers):
        if memory_peak.killed_since(servers.get(n), memory_peak.container_oom_state(n)):
            return True
    count0 = before.get("cgroup")
    count0 = getattr(slot, "oom_kills0", None) if count0 is None else count0
    now = None if count0 is None else memory_peak.oom_kill_count()
    return now is not None and now > count0


def stopped_outcome(killed=None, fallback="over cap", **evidence):
    """The one name of a step or query that did not answer, for everything that writes one: `out of memory` when it was killed for memory
    (`memory_peak.killed_without_answer`), else `fallback` (`over cap` for one that was stopped, `error` for one that raised). With `killed` None the evidence is
    read here (`killed_for_memory(**evidence)`). The step ran at the full cap, so there is no repeat."""
    if killed is None:
        killed = killed_for_memory(**evidence)
    return "out of memory" if memory_peak.killed_without_answer(fallback, killed) else fallback


def unanswered_form(form, outcome):
    """The forms entry of a query that was stopped, written under `outcome`: `form` is the `over cap` entry, its last tried form the one that ran."""
    if outcome == form["outcome"]:
        return form
    last = form["tried"][-1]
    return dict(
        form,
        outcome=outcome,
        error=f"form {last['form']}: the run was stopped, killed for memory",
        tried=form["tried"][:-1] + [dict(last, status=outcome)],
    )


def reopen_after_kill(entry, eng):
    """A query left its server killed for memory: every later one would be an `error` on a dead server. A supervised check ends here, and its next process skips what
    is on file and opens the engine again, as after a query over its cap."""
    served = getattr(eng, "cname", None) or getattr(
        eng, "server", None
    )  # a container, or a child in the test's container
    if entry.get("outcome") != "out of memory" or not os.environ.get(CAP_SLOT_ENV) or not served:
        return
    remove_server_detached(types_ns(resources_of(eng, RUN_ATTRS)))
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(OVER_CAP_EXIT)


def go_on_in_a_new_process(eng):
    """End this process of a supervised check: the next one skips what is on file and goes on. For a database that runs in the process, after a check that opened a
    second one beside it. The memory of a closed copy comes back late or not at all (embedded SurrealDB: 6 GB for each copy of the small cross-model database), so
    several of them in one process pass a limit that no timed cell, with its one open database, comes near. An operation that falls back to its second form still has
    three open in one process: 19 GB there, under the 24 GB of a cell."""
    if not os.environ.get(CAP_SLOT_ENV) or getattr(eng, "klass", "in-process") != "in-process":
        return
    eng.close()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(OVER_CAP_EXIT)


# An untimed step that starts a database (`UNTIMED_STEPS`: the load with its index build, qualify, the checks after a load) in a cgroup of its own, at the
# memory cap of a timed cell: a served engine's container gets that cap as `--memory`, and this is the same limit for the process of an embedded engine (and
# for the client of a served one, as in a timed run).
STEP_LIMIT_ENV = "MMDB_STEP_LIMIT_MB"  # set in the process that runs a step: the limit of its scope in MiB, or `none` when no scope could be created
UNTIMED_STEPS = frozenset(
    (
        "load",
        "qualify",
        "capabilities",
        "integrity",
        "durability",
        "readback",
        "txncheck",
        "sync-check",
        "sample-check",
        "t02-apart",
    )
)


def step_limit_mb():
    """The memory limit of the scope this step runs in, in MiB; None when it has none."""
    v = os.environ.get(STEP_LIMIT_ENV)
    return int(v) if v and v != "none" else None


def step_scope_prefix(limit_mb, name):
    """The scope of a timed run (`shared_queue.cgroup_prefix`: `MemoryMax`, no swap), with one difference: an out-of-memory kill takes the process the kernel picks and leaves
    the rest of the scope running (`OOMPolicy=continue`), so the step's supervisor stays and records the outcome."""
    # The user manager creates a sibling of the job unit, outside its CPU quota.
    cores = hostjob.cell_cores() if hostjob.CELL_CORES_ENV in os.environ else None
    return [*sq.cgroup_prefix(limit_mb, name, cores=cores), "-p", "OOMPolicy=continue"]


def can_scope(run=subprocess.run):
    """True when a step's scope can be created here (systemd with a user manager); a developer's laptop without one and a CI runner cannot. Prints what systemd said
    when it cannot."""
    try:
        p = run(
            [*step_scope_prefix(64, f"mmdb-step-probe-{os.getpid()}-{time.time_ns()}"), "true"],
            capture_output=True,
            text=True,
        )
    except OSError as e:
        print(f"no cgroup scope can be created here: {e}", flush=True)
        return False
    if p.returncode != 0:
        print(f"no cgroup scope can be created here (exit {p.returncode}): {(p.stderr or '').strip()}", flush=True)
    return p.returncode == 0


STOP_SIGNALS = (signal.SIGTERM, signal.SIGHUP)
STOP_GRACE_S = 30  # a step that was told to stop and has not ended by then is killed (an embedded engine that holds the interpreter runs no handler)
STEP_RESTART_ENV = "MMDB_STEP_RESTART"  # above 0: this start goes on with the step the start before it left (the table lane's `qualify_one`)


def _stop_signals():
    """The stop signals to take over. A SIGHUP that was ignored when the step was started (`nohup`) stays ignored."""
    return [n for n in STOP_SIGNALS if not (n == signal.SIGHUP and signal.getsignal(n) == signal.SIG_IGN)]


STEP_SCOPE_ENV = "MMDB_STEP_SCOPE_MB"  # the memory a queued load booked (`load_queue`): the limit of its scope, never above `--mem-gb`


def step_scope_mb(a):
    """The memory limit in MiB of the scope this step starts: `--mem-gb`, or what the queue booked for it when that is less. The engine's own settings stay those of `--mem-gb`,
    as in a timed run."""
    full = int(a.mem_gb * 1024)
    booked = os.environ.get(STEP_SCOPE_ENV)
    return min(full, int(booked)) if booked else full


def run_step(a, argv=None):
    """Run the command of a lane CLI (`a.f(a)`). Run as a script (`argv` None), an untimed step is started again inside its own scope with the limit `--mem-gb`,
    and `step_<command>_<engine>....json` in the work folder records the limit, whether it was enforced, the peak of the scope, and the outcome of a step that was
    killed. Where no scope can be created the step runs here, and the record says so."""
    if argv is not None:
        return a.f(a)
    # A database that has moved into one container runs every command that opens it there, at the step's limit (#1112).
    # `sync-check` does not open a server: it records that the tracer counts in-process engines only, which needs no container.
    image = one_container.image_for(sys.argv[0], getattr(a, "backend", None))
    if image and a.cmd != "sync-check" and not one_container.inside():
        return _start_in_scope(a, step_scope_mb(a), image)
    if one_container.inside():
        one_container.adopt()
    if a.cmd not in UNTIMED_STEPS:
        return a.f(a)
    if STEP_LIMIT_ENV not in os.environ:
        limit = step_scope_mb(a)
        if can_scope():
            return _start_in_scope(a, limit)
        print(f"{a.cmd}: the step has no memory limit of its own", flush=True)
        os.environ[STEP_LIMIT_ENV] = "none"
    if step_limit_mb() is not None:
        return _run_watched(a)
    rc = None
    try:
        rc = a.f(a)
        return rc
    finally:
        write_step_record(a, rc)


def step_argv(parser, cmd, values):
    """The command line of the lane command `cmd` with the values of the namespace `values`, where its parser takes them."""
    sub = next(x for x in parser._actions if isinstance(x, argparse._SubParsersAction)).choices[cmd]
    argv = [cmd]
    for action in sub._actions:
        value = getattr(values, action.dest, None)
        if not action.option_strings or value is None or value is False or value == "":  # 0 is a value, not absent
            continue
        argv += [action.option_strings[0]] if value is True else [action.option_strings[0], str(value)]
    return argv


def smoke_step(parser, sub, cmd, here):
    """One step of one backend in a lane's `smoke`: `here()` in this process, or, for a database in one container, the lane's command `cmd` in that container."""
    image = one_container.image_for(sys.argv[0], sub.backend)
    if not image:
        return here()
    argv = step_argv(parser, cmd, sub)
    a = parser.parse_args(argv)
    return _start_in_scope(a, int(a.mem_gb * 1024), image, [os.path.abspath(sys.argv[0]), *argv])


def _exit_code(code):
    return code if code >= 0 else 128 - code  # a shell's 128 + signal


# Files beside the work folder that a lane's step writes: each function takes the command's arguments and gives a path, or None.
STEP_FILES = []


def _step_container(a, limit, image, cidfile, argv):
    """The command and environment of a step as the one container of its test (`one_container`)."""
    import table_engines as engines
    from shared_queue import format_cpus

    cpus = getattr(a, "cpus", None) or format_cpus(sorted(os.sched_getaffinity(0)))  # the mask the command was given
    env = {**os.environ, STEP_LIMIT_ENV: str(limit), "TABLELANES_MEM_LIMIT_MB": str(limit)}
    ro = [p for p in (getattr(a, "data_root", None),) if p and os.path.isdir(p)]
    if getattr(a, "manifest", None):
        ro.append(os.path.dirname(os.path.abspath(a.manifest)))
    os.makedirs(a.work, exist_ok=True)
    run = os.environ.get("LIFELANE_RUN_ID")  # the lifecycle lane's runs (`adapter_ci.remove_lifecycle_containers`)
    lifecycle_label = [f"mmdb.lifecycle.run={run}"] if run else []
    cmd = one_container.command(
        [sys.executable, *argv],
        image=image,
        cidfile=cidfile,
        cpus=cpus,
        cores=hostjob.cores_of(cpus),
        memory_mib=limit,
        python=sys.executable,
        env=env,
        rw=[a.work, *(f for f in (fn(a) for fn in STEP_FILES) if f)],
        ro=ro,
        labels=(engines.LABEL, engines.RUN_LABEL, *lifecycle_label),
        shm_bytes=one_container.shm_bytes(
            sys.argv[0], getattr(a, "backend", None), getattr(a, "mem_gb", None), hostjob.cores_of(cpus)
        ),
    )
    return cmd, env


def _end_step_container(cidfile):
    """Remove the step's container. (True when the kernel had killed a process of it for memory, True when docker started it: only then was its limit on)."""
    cid = one_container.container_id(cidfile)
    if not cid:
        return False, False
    state = subprocess.run(
        ["docker", "inspect", "-f", "{{.State.OOMKilled}} {{.State.StartedAt}}", cid], capture_output=True, text=True
    )
    subprocess.run(["docker", "rm", "-f", "-v", cid], capture_output=True)
    os.remove(cidfile)
    oom, _, started = state.stdout.strip().partition(" ")
    return oom == "true", bool(started) and not started.startswith("0001-")


def _start_in_scope(a, limit, image=None, argv=None):
    """The outer process: start this command again in the step's scope (or, with `image`, in the step's container), pass a stop on to it, wait, and write the
    record when the inner one could not."""
    path = step_record_path(a)
    earlier = None
    # an earlier run's record is not this run's; the record of the start that this one goes on from is
    if os.path.exists(path):
        if int(os.environ.get(STEP_RESTART_ENV) or 0) > 0:
            with open(path) as f:
                earlier = json.load(f)
        os.remove(path)
    if image:
        cidfile = os.path.abspath(f"{path}.{os.getpid()}.cid")
        cmd, env = _step_container(a, limit, image, cidfile, argv or sys.orig_argv[1:])
    else:
        cmd = step_scope_prefix(limit, f"mmdb-step-{a.cmd}-{os.getpid()}-{time.time_ns()}")
        cmd += [sys.executable, *sys.orig_argv[1:]]
        env = {**os.environ, STEP_LIMIT_ENV: str(limit)}
    sys.stdout.flush()
    proc = subprocess.Popen(cmd, env=env)
    old = {n: signal.signal(n, lambda signum, frame: proc.send_signal(signum)) for n in _stop_signals()}
    try:
        code = proc.wait()
    finally:
        for n, handler in old.items():
            signal.signal(n, handler)
        oom, started = _end_step_container(cidfile) if image else (False, True)
    if image and code == 128 + signal.SIGKILL:  # `docker run` reports a kill as a shell does
        code = -signal.SIGKILL
    if (a.cmd in UNTIMED_STEPS) and not os.path.exists(
        path
    ):  # it died without writing: a scope is gone with its kill count, so only a container keeps evidence of a kill
        outcome = stopped_outcome(killed=False, fallback="killed") if code == -signal.SIGKILL else None
        write_step_record(a, _exit_code(code), "out of memory" if oom else outcome, limit=limit, enforced=started)
    if earlier:
        _keep_earlier_starts(path, earlier)
    return _exit_code(code)


def _keep_earlier_starts(path, earlier):
    """One record for all starts of a step: the largest peak of any of them, and `out of memory` when one of them was."""
    with open(path) as f:
        rec = json.load(f)
    peaks = [r.get("mem_peak_mib") for r in (earlier, rec)]
    rec["mem_peak_mib"] = max((x for x in peaks if x is not None), default=None)
    if earlier.get("outcome") == "out of memory":
        rec["outcome"] = "out of memory"
    write_json_atomic(path, rec)


def _descendants(root):
    """The pids below `root`, from /proc."""
    children = {}
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat") as f:
                parent = int(f.read().rpartition(")")[2].split()[1])
        except (OSError, IndexError, ValueError):
            continue
        children.setdefault(parent, []).append(int(name))
    out, todo = [], [root]
    while todo:
        found = children.get(todo.pop(), [])
        out += found
        todo += found
    return out


def _signal_descendants(signum):
    for pid in _descendants(os.getpid()):
        try:
            os.kill(pid, signum)
        except ProcessLookupError:
            pass


def _stop_step(signum, frame):
    # a second stop (systemd's and the one passed on) must not cut off the cleanup; SIGALRM's kill stays behind it
    for n in STOP_SIGNALS:
        signal.signal(n, signal.SIG_IGN)
    raise SystemExit(128 + signum)  # the `finally` blocks of the step run: its forked child and its server go with it


def _run_watched(a):
    """Inside the scope: the step runs in a forked child and this small process stays. When the kernel kills the step for memory, the scope, its kill count and its
    peak are still here to be read, for every command, supervised or not."""

    def forward(signum, frame):
        _signal_descendants(signum)
        signal.alarm(STOP_GRACE_S)

    if hostjob.CELL_CORES_ENV in os.environ:
        period = hostjob.CPU_PERIOD_US
        expected = f"{hostjob.cell_cores() * period} {period}"
        actual = memory_peak.own_cpu_max()
        if actual != expected:
            raise RuntimeError(f"step cpu.max is {actual!r}, expected {expected!r}")
    stops = _stop_signals()
    for n in stops:
        signal.signal(n, forward)
    signal.signal(signal.SIGALRM, lambda signum, frame: _signal_descendants(signal.SIGKILL))
    before = memory_peak.oom_kill_count()
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid == 0:
        for n in stops:
            signal.signal(n, _stop_step)
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        return a.f(a)  # the child goes on as the step and leaves through the CLI's own exit
    code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    signal.alarm(0)
    outcome = None
    # A kill inside the step (a supervised child, a helper) comes back as whatever code the step makes of it, so the scope's kill count is asked after every
    # failure. A table `qualify` that ends with OVER_CAP_EXIT has its query on file already.
    if code != 0 and not (a.cmd == "qualify" and code == OVER_CAP_EXIT):
        outcome = stopped_outcome(fallback="killed" if code == -signal.SIGKILL else None, before={"cgroup": before})
    write_step_record(a, _exit_code(code), outcome)
    return _exit_code(code)


def step_record_path(a):
    """One file per run: every argument that makes a run of its own is in the name."""
    keys = ("cmd", "backend", "dataset", "config", "only_class", "durability")
    parts = [getattr(a, k, None) for k in keys] + ["vectors" if getattr(a, "vectors", False) else None]
    parts.append("tpcc" if getattr(a, "tpcc", 0) else None)  # the TPC-C load of an engine can run beside its other load
    return os.path.join(a.work, "step_" + "_".join(str(x) for x in parts if x) + ".json")


def write_step_record(a, rc, outcome=None, limit=None, enforced=True):
    """`limit` is given by the outer process, which is not in the scope and so has no peak to read. `enforced` is False when what should have held that limit
    never started."""
    inside = limit is None
    limit = step_limit_mb() if inside else limit
    os.makedirs(a.work, exist_ok=True)
    copy = os.environ.get(
        "MMDB_STEP_RECORD_COPY"
    )  # a queued load reads it: the path of the record depends on the lane's arguments
    for path in filter(None, (step_record_path(a), copy)):
        write_json_atomic(
            path,
            {
                "step": a.cmd,
                "backend": getattr(a, "backend", None),
                "mem_limit_mb": limit,
                "mem_limit_enforced": limit is not None and enforced,
                "cpu_max": memory_peak.own_cpu_max() if inside and limit is not None else None,
                "mem_peak_mib": memory_peak.own_peak_mib() if inside and limit is not None else None,
                # whose out-of-memory kills name this step `out of memory` (`killed_for_memory` reads the cgroup of the process that asks): in a scope of its own, the
                # step's processes only; with no scope, everything in the cgroup the harness was started in
                "oom_kills_counted_in": "step" if limit is not None and enforced else "harness cgroup",
                "exit_code": rc,
                "outcome": outcome,  # of a step that was killed: `out of memory` with the scope's kill count as evidence, else `killed`
                "ts_utc": now_utc(),
            },
        )


_SERVER_PEAK = {
    "ids": {},
    "mib": None,
    "swap": None,
}  # the containers of this step, by name, the largest `memory.peak` read of one, and the swap one could use


def sample_server_peak(cname, run=subprocess.run):
    """Read the peak of the engine's server container while it runs (a load may remove it before its record is written); the largest figure so far, or None."""
    if cname and step_limit_mb() is not None:
        cid = _SERVER_PEAK["ids"].get(cname)
        if cid is None:  # one `docker inspect` per container, then a file read per sample
            try:
                p = run(["docker", "inspect", "-f", "{{.Id}}", cname], capture_output=True, text=True)
            except OSError:
                p = None
            if p is not None and p.returncode == 0 and p.stdout.strip():
                cid = _SERVER_PEAK["ids"][cname] = p.stdout.strip()
        v = memory_peak.container_peak_mib(cid) if cid else None
        if v is not None:
            _SERVER_PEAK["mib"] = max(v, _SERVER_PEAK["mib"] or 0.0)
        if cid:
            _SERVER_PEAK["swap"] = memory_peak.loosest_swap([_SERVER_PEAK["swap"], memory_peak.container_swap_max(cid)])
    return _SERVER_PEAK["mib"]


def _watch_server_peak(eng, every_s=0.2):
    _SERVER_PEAK.update(ids={}, mib=None, swap=None)  # an earlier load's figure is not this load's

    def run():
        while True:
            sample_server_peak(getattr(eng, "cname", None))
            time.sleep(every_s)

    threading.Thread(target=run, daemon=True).start()


def refuse_fork_with_jvm():
    """Raise at once when a Java VM runs in this process. A forked child inherits the VM without its threads, and a lock that one of them held at the fork is never
    released: the child hangs for ever (#862). JPype is not imported to ask: a process that never imported it has no VM through it."""
    jpype = sys.modules.get("jpype")
    if jpype is not None and jpype.isJVMStarted():
        raise RuntimeError(
            "a Java VM is running in this process (JPype), and a forked child would inherit it without its threads and could hang on a lock. "
            "Run the engine work that needs the VM in a child (`run_in_child`) or in a fresh process, so that this process starts none (#862)."
        )


def run_in_child(target):
    """Run `target()` in a forked child and return its exit code (1 when it raised). Engine work that starts a Java VM (embedded ArcadeDB through JPype) goes here
    when the same process forks later (`run_supervised`, `load_supervised`): the VM lives and dies in the child, and this process starts none."""
    import multiprocessing
    import traceback

    refuse_fork_with_jvm()

    def child_main():
        rc = 1
        try:
            rc = target() or 0
        except BaseException:  # noqa: BLE001 - the exit code is what the parent reads
            traceback.print_exc()
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            os._exit(rc)

    child = multiprocessing.get_context("fork").Process(target=child_main)
    child.start()
    child.join()
    return child.exitcode


def run_supervised(target, slot_path, on_kill, grace_s=None, poll_s=0.5, on_fail=None, limit_s=None, on_limit=None):
    """Run `target()` in a forked child of its own process group and end it when a deadline in its slot is past by `grace_s`. Returns the child's exit code (a
    shell's 128 + signal after a signal), or what `on_kill(slot, slot_path)` returns after the child was ended. This process opens no engine, so the fork copies none:
    a Java VM that runs here is refused (`refuse_fork_with_jvm`). A child that failed by itself is given to `on_fail(slot, slot_path)`, while the slot files still
    stand: what it returns, when it is not None, is the result. `limit_s` bounds the whole child, counted here from its start, whatever it arms or disarms itself:
    a child that is past it is ended and `on_limit(slot, slot_path)` is returned."""
    import multiprocessing

    refuse_fork_with_jvm()
    grace_s = CAP_GRACE_S if grace_s is None else grace_s

    def child_main():
        os.setpgrp()  # a child of the engine (a server process, a JVM) goes with it
        os.environ[CAP_SLOT_ENV] = slot_path
        sys.exit(target() or 0)

    _clear_slot_files(slot_path)  # a supervisor that was itself killed left its marks: none of them is this run's
    slot = CapSlot(slot_path, create=True)
    slot.oom_kills0 = memory_peak.oom_kill_count()
    child = None
    succeeded = False
    try:
        child = multiprocessing.get_context("fork").Process(target=child_main)
        child.start()
        started = time.monotonic()
        slot.child_pid = child.pid  # `on_kill` finds what the ended child left, by its owner label
        while child.exitcode is None:
            child.join(poll_s)
            if child.exitcode is None and slot.overdue(grace_s) is not None:
                _kill_group(child)
                return on_kill(slot, slot_path)
            if child.exitcode is None and limit_s is not None and time.monotonic() - started > limit_s:
                _kill_group(child)
                return on_limit(slot, slot_path)
        # A child that failed, or came back late, can leave processes of its group running, and what follows may delete the store they write: end the group
        # first, and read the kill evidence after it (their last marks are written then; our SIGKILL raises no kill count and sets no `OOMKilled`).
        late = os.path.exists(slot_path + ".late")
        if child.exitcode or late:
            _kill_group(child)
        if late:  # the step came back after its deadline, inside the grace period: over the cap as well
            return on_kill(slot, slot_path)
        if child.exitcode and on_fail is not None:
            handled = on_fail(slot, slot_path)
            if handled is not None:
                return handled
        succeeded = child.exitcode == 0
        return child.exitcode if child.exitcode >= 0 else 128 - child.exitcode
    finally:
        if (
            child is not None and child.is_alive()
        ):  # this process was interrupted: nothing goes on without its limit, and its server goes with it
            _kill_group(child)
            try:
                remove_server_detached(types_ns(json.load(open(slot_path + ".extra"))))
            except (OSError, ValueError):
                pass
        slot.close()
        if not succeeded:  # the processes are gone and no `close` ran to remove the run's copy of the store
            _remove_run_dirs(slot_path)
        _clear_slot_files(slot_path)


def _remove_run_dirs(slot_path):
    """Remove the data directories that the slot files name as this run's own copies (`RUN_ATTRS`; a volume name is no path, and the loaded store is never
    among them)."""
    import shutil

    for suffix in (".opening", ".extra"):
        try:
            with open(slot_path + suffix) as f:
                note = json.load(f)
        except (OSError, ValueError):
            continue
        for key in ("run_vol", "run_vols"):
            for path in [note.get(key)] if isinstance(note.get(key), str) else note.get(key) or []:
                if path and os.path.isabs(path):
                    shutil.rmtree(path, ignore_errors=True)


def _clear_slot_files(slot_path):
    for suffix in CAP_FILES:
        try:
            os.remove(slot_path + suffix)
        except FileNotFoundError:
            pass


def _kill_group(child, wait_s=10.0):
    import signal

    below = _descendants(
        child.pid
    )  # read first: a process in a session of its own (a lifecycle worker) is in no group of ours
    try:
        os.killpg(
            child.pid, signal.SIGKILL
        )  # the child made itself the leader of a group; before it did, the pid alone is what there is
    except (ProcessLookupError, PermissionError):
        child.kill()
    child.kill()
    for pid in below:
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    child.join()
    end = time.monotonic() + wait_s
    while time.monotonic() < end:  # the signal is delivered later: wait until no process of the group is left
        try:
            os.killpg(child.pid, 0)
        except (ProcessLookupError, PermissionError):
            return
        time.sleep(0.01)


def _write_stopped(fpath, now, outcome, label):
    forms = json.load(open(fpath)) if os.path.exists(fpath) else {}
    if now["key"] not in forms:
        forms[now["key"]] = unanswered_form(now["form"], outcome)
        write_json_atomic(fpath, forms)
        print(label, now["key"], outcome, now["form"]["tried"][-1]["form"], "(ended from outside)", flush=True)


def record_killed(slot, slot_path, fpath, remove=None, label=""):
    """The check of one query was ended from outside: write that query as over the cap into the forms file, in one step. The child is dead, so the slot and its files
    stand still: when no deadline is past any more, the query had ended in the moment before the kill and nothing is written. The server of the ended child goes in
    both cases, because its `close` never ran."""
    now = json.load(open(slot_path + ".extra"))
    outcome = stopped_outcome(slot=slot, slot_path=slot_path, names=[now.get("cname")])  # before the server goes
    (remove or remove_server_detached)(types_ns(now))
    if slot.overdue(CAP_GRACE_S) is None and not os.path.exists(slot_path + ".late"):
        return OVER_CAP_EXIT
    _write_stopped(fpath, now, outcome, label)
    return OVER_CAP_EXIT


def record_failed(slot, slot_path, fpath, remove=None, label=""):
    """A check's child failed by itself. When it was killed for memory while it opened its store (`open_loaded`), that is on file for the engine and the step is
    done (0). When the query it had armed is not on file and it was killed for memory, that query is `out of memory` and the check goes on
    with the next one; else None, and the failure stands."""
    mark = slot_path + ".opening"
    if os.path.exists(mark):
        return 0 if record_unopened(mark, remove, slot_path) else None
    try:
        with open(slot_path + ".extra") as f:
            now = json.load(f)
    except (OSError, ValueError):
        return None
    forms = json.load(open(fpath)) if os.path.exists(fpath) else {}
    if "form" not in now or now["key"] in forms:
        return None
    outcome = stopped_outcome(fallback="error", slot=slot, slot_path=slot_path, names=[now.get("cname")])
    if outcome != "out of memory":
        return None
    (remove or remove_server_detached)(types_ns(now))
    _write_stopped(fpath, now, outcome, label)
    return OVER_CAP_EXIT


def types_ns(d):
    import types

    return types.SimpleNamespace(**{k: d.get(k) for k in RESOURCE_ATTRS})


def queries_on_file(fpath):
    """The queries a check has on file (a key with a leading `_` is a note about the file, not a query)."""
    try:
        with open(fpath) as f:
            return {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    except (OSError, ValueError):
        return {}


def end_check_over_limit(slot, slot_path, fpath, had, limit_s, work, name, scale, into=None, key=None, remove=None):
    """`on_limit` of a check's child (`run_supervised`): its per-run server goes, as for a query over its cap, then `check_over_limit` says how the check goes on."""
    names = {}
    for suffix in (".opening", ".extra"):  # a hang in the first open has only the mark
        try:
            with open(slot_path + suffix) as f:
                note = json.load(f)
        except (OSError, ValueError):
            continue
        names.update({k: note[k] for k in RUN_ATTRS if note.get(k)})
    outcome = stopped_outcome(slot=slot, slot_path=slot_path, names=[names.get("cname")])  # before the server goes
    (remove or remove_server_detached)(types_ns(names))
    return check_over_limit(outcome, fpath, had, limit_s, work, name, scale, into=into, key=key)


def check_over_limit(outcome, fpath, had, limit_s, work, name, scale, into=None, key=None):
    """One start of a check's child passed the step limit and was ended. When a query was put on file since it started (`had` is what was on file then), the check
    goes on in a new child (`OVER_CAP_EXIT`). Otherwise it stops here with the record of a store that could not be opened (`record_unopened`): a query with no
    answer on file is shown as over the limit, and one that has an answer keeps it. Returns 0 then."""
    if queries_on_file(fpath) != had:
        print(name, f"qualify passed the limit of {limit_s} s, it goes on in a new process", flush=True)
        return OVER_CAP_EXIT
    how = "was killed for memory" if outcome == "out of memory" else f"passed the limit of {limit_s} s"
    write_check_record(
        into or load_over_cap_path(work, name),
        key,
        {
            "name": name,
            "step": "qualify",
            "outcome": outcome,
            "cap_s": limit_s,
            "scale": scale,
            "error": f"qualify {how} with no new query on file; the run was stopped",
            "ts_utc": now_utc(),
        },
    )
    print(name, "qualify", outcome, "(no new query on file)", flush=True)
    return 0


def write_check_record(into, key, rec):
    """The record of a check that could not go on: the file `into`, or entry `key` of it."""
    if key:
        done = {}
        if os.path.exists(into):
            with open(into) as f:
                done = json.load(f)
        rec = {**done, key: rec}
    write_json_atomic(into, rec)


def qualify_supervised(work, name, fpath, body, label="", scale=None, into=None, key=None):
    """The untimed check of one engine of a lane, under the cap of one query: `body()` runs supervised, and a query that is over it is on file as `over cap` before
    the next child goes on with the next query. Every child also has the step limit of its size (`load_cap_s`), see `end_check_over_limit`; `into` and `key` say
    where its record goes when it is not the engine's. There is no limit on the whole check. Returns the code of the last child."""
    slot_path = os.path.join(work, f"qualify_{name}.cap")
    limit_s = load_cap_s(scale)
    for _ in range(10_000):
        had = queries_on_file(fpath)
        before = run_resources()

        def over_limit(slot, path):
            rc = end_check_over_limit(slot, path, fpath, had, limit_s, work, name, scale, into=into, key=key)
            remove_started_since(before)
            return rc

        rc = run_supervised(
            body,
            slot_path,
            lambda slot, path: record_killed(slot, path, fpath, label=label or name),
            on_fail=lambda slot, path: record_failed(slot, path, fpath, label=label or name),
            limit_s=limit_s,
            on_limit=over_limit,
        )
        if rc != OVER_CAP_EXIT:
            return rc
    return 1


_LOAD_START = []


def _begin_load():
    for f in _LOAD_START:
        if os.path.exists(f):
            os.remove(f)
    _LOAD_START.clear()
    publish_cap_row(
        {}, ".begun"
    )  # the store is this load's from here on: only now may a stopped or killed load delete it


def open_loaded(eng, open_it, work, name, mark=None, into=None, key=None, scale=None):
    """`open_it()`, the first open of a loaded store in an untimed check, with a mark that stands while it runs: the kill count at its start and, as they appear,
    the names of the server container and volumes. A process that is killed in it leaves the mark to its supervisor. An open that raises (the server was killed,
    the process lives) notes whether that was for memory and closes the engine (#883). `record_unopened` then writes the record of `name`: the file that
    `load_over_cap` reads, or entry `key` of the file `into`. Outside a supervised step there is no mark."""
    slot = os.environ.get(CAP_SLOT_ENV)
    mark = mark or (slot + ".opening" if slot else None)
    note = {"name": name, "into": into or (work and load_over_cap_path(work, name)), "key": key, "scale": scale}
    note["before"] = kill_baseline()
    opened = threading.Event()

    def publish(every_s=0.2):
        last = resources_of(eng, RUN_ATTRS)
        while not opened.wait(every_s):
            now = resources_of(eng, RUN_ATTRS)
            if now != last:
                last = now
                write_json_atomic(mark, dict(note, **now))

    if mark:
        write_json_atomic(mark, note)
        watch = threading.Thread(target=publish, daemon=True)
        watch.start()
    try:
        result = open_it()
    except BaseException:
        if mark:
            opened.set()
            watch.join()
            killed = killed_for_memory(names=[getattr(eng, "cname", None)], before=note["before"])
            write_json_atomic(mark, dict(note, killed=killed, **resources_of(eng, RUN_ATTRS)))
        try:  # after the evidence: the close removes the container that holds it
            eng.close()
        except Exception:  # noqa: BLE001 - the error of the open is the one that goes on
            pass
        raise
    if mark:
        opened.set()
        watch.join()
        # the server stays named after the open: a child that is ended before its first query still has one to remove
        publish_cap_row({"key": "open", **resources_of(eng, RUN_ATTRS)}, ".extra")
        os.remove(mark)
    return result


def record_unopened(mark, remove=None, slot_path=None):
    """The child of a check ended inside `open_loaded`. When it was killed for memory (it noted that itself, or the kill count rose since the open began), write
    that as the engine's result and remove its server; True then. Any other failure stands."""
    try:
        with open(mark) as f:
            note = json.load(f)
    except (OSError, ValueError):
        return False
    os.remove(mark)
    if not (note.get("killed") or killed_for_memory(slot_path=slot_path, before=note["before"])):
        return False
    (remove or remove_server_detached)(types_ns(note))
    rec = {
        "name": note["name"],
        "step": "qualify",
        "outcome": "out of memory",
        "cap_s": None,
        "scale": note["scale"],
        "error": "the database ran out of memory while qualify opened its loaded store",
        "ts_utc": now_utc(),
    }
    write_check_record(note["into"], note["key"], rec)
    print(note["name"], "out of memory while its store was opened", flush=True)
    return True


def load_over_cap_for_qualify(work, name):
    """The record of a load over its limit, which leaves `qualify` nothing to check. The record of an earlier `qualify` that could not open the store is not
    this run's and goes."""
    rec = load_over_cap(work, name)
    if rec and rec.get("step") == "qualify":
        os.remove(load_over_cap_path(work, name))
        return None
    return rec


# a load over its limit: the record, instead of a store
def load_over_cap_path(work, name):
    return os.path.join(work, f"load_over_cap_{name}.json")


def load_over_cap(work, name):
    """The record of a load that passed its limit, or None. The queries of that engine are shown as over cap for the load."""
    path = load_over_cap_path(work, name)
    return json.load(open(path)) if os.path.exists(path) else None


def over_cap_form(work, name, form=None):
    """The forms entry of every query of an engine whose load passed its limit: no `form` or `method`, so each lane writes its static row from it. A record of
    `qualify` (the store did not open) stands only for a cell without a `form` of its own: what an earlier open answered stays."""
    rec = load_over_cap(work, name)
    if rec is None or (rec.get("step") == "qualify" and form):
        return None
    outcome = rec.get("outcome", "over cap")  # `out of memory` for a load that was killed for memory (#952)
    return {"outcome": outcome, "error": rec["error"], "tried": [], "load_over_cap": True, "cap_s": rec["cap_s"]}


OLTP_LANES_WITHOUT_FORMS = ("table_oltp",)


def store_name(cell):
    """The store a cell (or a row) runs on: the engine's, or its TPC-C store of that size (another data set, `tpcc_small` or `tpcc_large`)."""
    tpcc = str(cell.get("workload", "")).split(".")[0] == "tpcc"
    return f"{cell.get('backend')}.{cell['scale']}" if tpcc else cell.get("backend")


def with_load_over_cap(work, cells_with_forms):
    """[(cell, form)] with the over-cap entry in place of the form of every cell whose engine's load passed its limit."""
    # table OLTP cells use no form of `qualify`: a store that did not open there leaves them to their own runs
    return [
        (c, over_cap_form(work, store_name(c), f or c.get("lane") in OLTP_LANES_WITHOUT_FORMS) or f)
        for c, f in cells_with_forms
    ]


def without_over_cap_loads(work, rows):
    """The rows of a plan, without the earlier solo rows of an engine whose load is now over cap (the plan must not queue its cells)."""
    import glob

    recs = [json.load(open(f)) for f in glob.glob(os.path.join(work, "load_over_cap_*.json"))]
    bad = {
        (r["name"].split(".")[0], r.get("scale") if "." in r["name"] else None)
        for r in recs
        if r.get("step") != "qualify"  # the load is whole, and the cells an earlier open answered are still to run
    }
    # a record named by a store holds for the rows of that store only; one named `backend.scale` for the rows of that backend and scale
    return [r for r in rows if (store_name(r), None) not in bad and (r.get("backend"), r.get("scale")) not in bad]


def write_load(store, info, eng):
    """The one writer of a store's `load.json`, for every lane: `store_bytes` is measured here (`memory_peak.store_disk_bytes`, #901) and nowhere else. The engine's `load` closed or
    stopped it; a length it reported itself stays under `store_apparent_bytes`."""
    info.update(memory_peak.stage_fields())  # first: the measuring of the store below is not part of the load
    volumes = memory_peak.store_volumes(store, info)
    marker = os.path.join(store, "store.json")
    image = None
    if volumes and os.path.exists(marker):
        with open(marker, encoding="utf-8") as f:
            image = json.load(f).get("image")
    images = (image, getattr(eng, "IMAGE", None), pagecache.HELPER_IMAGE)
    info["store_bytes"] = memory_peak.store_disk_bytes(store, volumes, images)
    limit = step_limit_mb()  # the load with its index build: its limit, the peak of its own scope (an embedded engine, or the client) and of a server's container
    info["mem_limit_mb"], info["mem_limit_enforced"] = limit, limit is not None
    info["load_mem_peak_mib"] = memory_peak.own_peak_mib() if limit is not None else None
    server = sample_server_peak(getattr(eng, "cname", None))
    if server is not None:
        info["load_server_mem_peak_mib"] = server
    if _SERVER_PEAK["swap"] is not None:
        info["load_server_swap_max_bytes"] = _SERVER_PEAK["swap"]
    with open(os.path.join(store, "load.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1, default=str)


LOAD_FIGURES = ("build_s", "index_s", "store_bytes", "prepare_s", "load_mem_owned_mib")


def load_samples_path(work, rel):
    """The counted loads of the store `work/store/<rel>` (`load_queue`): beside the stores, because each load replaces its store."""
    return os.path.join(work, "load_samples", rel.replace(os.sep, "__") + ".json")


def load_records(work):
    """{store folder under `work/store`: the figures of its `load.json`} for the verdict: the load with its index build (`build_s`), the index part (`index_s`) and the
    disk after it (`store_bytes`), as the lane's load recorded them, `prepare_s` where a load had to prepare its files before the clock, and the memory of the load: its peak
    (`load_mem_owned_mib`) and that of each stage (`load_stages`). A store that `load_queue` loaded several times has each figure as {median, min, max, n} over those loads, and
    `load_memory`, the same for the whole load and each stage. A load that passed its limit has no record."""
    import glob

    out, root = {}, os.path.join(work, "store")
    for path in sorted(glob.glob(os.path.join(root, "**", "load.json"), recursive=True)):
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
        rel = os.path.relpath(os.path.dirname(path), root)
        out[rel] = {k: rec.get(k) for k in ("build_s", "index_s", "store_bytes")} | {
            k: rec[k] for k in ("prepare_s", "load_mem_owned_mib", "load_stages") if k in rec
        }
        if os.path.exists(load_samples_path(work, rel)):
            from vector_lane.verdict import load_memory_figures, over_runs

            with open(load_samples_path(work, rel), encoding="utf-8") as f:
                loads = json.load(f)["loads"]
            if loads and loads[-1]["build_s"] == rec.get(
                "build_s"
            ):  # else a later load replaced the store the samples made
                out[rel] = {k: over_runs(x.get(k) for x in loads) for k in LOAD_FIGURES}
                out[rel]["load_memory"] = load_memory_figures(loads)
    return out


def over_cap_notes(work):
    """(records, markdown) of the loads of this work folder that passed their limit, for the analysis output."""
    import glob

    recs = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(work, "load_over_cap_*.json")))]
    loads = [
        f"- {r['name']}: {r.get('outcome', 'over cap')}, "
        + (
            "the load with its index build was killed for memory"
            if r.get("outcome") == "out of memory"
            else f"the load with its index build passed {r['cap_s']} s"
        )
        for r in recs
        if r.get("step") != "qualify"
    ]
    stores = [f"- {r['name']}: {r['outcome']}, {r['error']}" for r in recs if r.get("step") == "qualify"]
    text = ("\n## Loads over their limit\n\n" + "\n".join(loads) + "\n") if loads else ""
    text += ("\n## Stores with no finished check\n\n" + "\n".join(stores) + "\n") if stores else ""
    return recs, text


def load_supervised(work, name, store, scale, body, size=None, server_oom=None):
    """One load with its index build under its limit (`load_cap_s`), enforced from outside. `body()` is the lane's load and returns its exit code. A load that
    passes the limit is ended, its server container and volumes removed, its partial store deleted and one record written (`load_over_cap_<name>.json`); the
    lane's study cells then show the engine's queries as `over cap`, or as `out of memory` when its server or a process of its own was killed for memory, whether
    the limit ended it or it failed by itself (#952). `server_oom()` asks for a server that the body does not name in the slot files. No limit for the size: the
    body runs here, as before. The store is deleted only when the load had begun (`_begin_load`)."""
    cap = load_cap_s(scale, size)
    rec_path = load_over_cap_path(work, name)
    # an earlier load's outcome is not this load's, and a load that is running is not a finished one: both go when the load starts (`track_resources`, after the
    # inputs were checked), so a load that stops at a failed check leaves the earlier store and record as they were
    _LOAD_START[:] = [rec_path, os.path.join(store, "load.json")]
    if cap is None:
        return body()

    def end(slot, slot_path, stopped):
        try:
            names = json.load(open(slot_path + ".extra"))
        except (OSError, ValueError):
            names = {}
        killed = killed_for_memory(slot, slot_path, [names.get("cname")]) or bool(
            server_oom and server_oom(slot.child_pid)
        )
        begun = os.path.exists(slot_path + ".begun")
        if not (stopped or (killed and begun)):
            return None  # it failed by itself, not for memory or before it touched the store: the step fails and nothing changes
        outcome = stopped_outcome(killed)
        remove_server_detached(types_ns(names))
        import shutil

        if begun:
            shutil.rmtree(store, ignore_errors=True)
        rec = {
            "name": name,
            "outcome": outcome,
            "cap_s": cap,
            "scale": scale,
            "error": "the load with its index build ran out of memory"
            if killed
            else f"the load with its index build passed the cap of {cap} s; the run was stopped",
            "ts_utc": now_utc(),
        }
        write_json_atomic(rec_path, rec)
        print(name, "load", outcome, "(store removed)" if begun else "(store untouched)", flush=True)
        return 0

    def child():
        arm_cap(cap)
        rc = body()
        exit_if_late()  # a load that returned after the limit is over it, whatever the supervisor had not yet done
        return rc

    return run_supervised(
        child,
        os.path.join(work, f"load_{name}.cap"),
        lambda slot, path: end(slot, path, True),
        on_fail=lambda slot, path: end(slot, path, False),
    )


def check_over_cap_path(work, step, name):
    return os.path.join(work, f"check_over_cap_{step}_{name}.json")


def tracked(eng):
    """`eng`, its server container and volumes named to the supervisor of the check that is about to open it."""
    track_resources(eng, begin_load=False)
    return eng


def check_supervised(work, step, name, scale, body, size=None):
    """An untimed step of a lane that starts a database (`capabilities`, `integrity`, `readback` and so on) under the load limit of its size (`load_cap_s`), enforced from outside like a
    load: `body()` runs in a forked child of its own process group. A step that passes the limit is ended with everything it started (its server container and
    volumes removed), one record written (`check_over_cap_<step>_<name>.json`) and a line printed, and the step returns 0 so that the data phase goes on, as an
    over-cap load does. No limit for the size: the body runs here. Callers that already run in a forked child (a smoke) call the body, not this: it forks once."""
    cap = load_cap_s(scale, size)
    if cap is None:
        return body()
    rec_path = check_over_cap_path(work, step, name)
    if os.path.exists(rec_path):  # an earlier run's outcome is not this run's
        os.remove(rec_path)

    def end(slot, slot_path, stopped):
        try:
            names = json.load(open(slot_path + ".extra"))
        except (OSError, ValueError):
            names = {}
        killed = killed_for_memory(slot, slot_path, [names.get("cname")])
        if not (stopped or killed):
            return None
        outcome = stopped_outcome(killed)
        # the per-run resources only: a check works on a loaded store, and its end must never remove that store (`golden_vol`, `volume`), as for a query
        remove_server_detached(types_ns({k: v for k, v in names.items() if k in RUN_ATTRS}))
        remove_started_since(before)
        write_json_atomic(
            rec_path,
            {
                "name": name,
                "step": step,
                "outcome": outcome,
                "cap_s": cap,
                "scale": scale,
                "error": f"the {step} check was killed for memory"
                if killed
                else f"the {step} check passed the cap of {cap} s; the run was stopped",
                "ts_utc": now_utc(),
            },
        )
        print(name, step, outcome, flush=True)
        return 0

    def child():
        arm_cap(cap)
        rc = body()
        exit_if_late()
        return rc

    before = run_resources()
    return run_supervised(
        child,
        os.path.join(work, f"check_{step}_{name}.cap"),
        lambda slot, path: end(slot, path, True),
        on_fail=lambda slot, path: end(slot, path, False),
    )


SEED = 20261203
CAP_S = int(
    os.environ.get("TABLELANES_SMOKE_CAP_S") or 300
)  # one execution of one query; only the adapter smoke in CI sets the variable (a runner must not wait 300 s for a query that is over cap on a tiny scale)
COLD_REDUCE_S = 60  # a cold execution above this leaves one timed execution
W_TIMED = 3  # timed executions after the cold one
OPS = {"point_read": 1000, "insert": 1000, "update": 1000, "delete": 1000, "read_modify_write": 500}
WARM_SHARE = 0.10
BOUND_MIN, BOUND_MAX, K_BOUND = 0.03, 0.10, 3.2
MIN_PAR, MIN_SOLO = 4, 3
AA_BAND = 0.03
BOOT, BOOT_SEED = 10000, 1
FOREIGN_CORES = sq.FOREIGN_MAX_CORES  # the one threshold of every lane lives in shared_queue (#878)
OVERLAP_MIN = 0.9  # all workers busy for at least this share of a parallel run (shared_queue.BUSY_MIN, #378)
# Constants of the two-slot registrations (PREREG-pass-2 and the lane PREREGs, whose tests pin them). The shared queue does not use them; they go with the
# dated amendment of each registration, in the pull request that schedules that lane's parallel pass (#378).
START_GAP_S = 5.0
FILLER_GAP_MAX_S = 0.015
MAX_TOPUP = 2
CLASSES = ("memory", "disk", "compute", "heat", "light")
HIGHER_IS_BETTER = ("ops_per_s",)
N_RUNS = 5
CHECK_RUNS = 3  # repetitions of the strict check cell under the `solo` command; the mixed pass runs it like every other cell (design 3.0)
OLTP_HALF = 0.10
# The lanes of the study. The table lanes are the default; another lane family (experiments/document_lanes) sets its own with `use_lanes` before it
# builds a schedule or reads a verdict. A cell id has the form backend/lane/scale/workload@durability.
LANES = ["table_olap", "table_oltp"]
OLTP_LANES = ["table_oltp"]
DEFAULTS = (
    HARNESS,
    tuple(LANES),
    tuple(OLTP_LANES),
)  # the table lanes' own registration, for `table_cli.setup` when other lane families share the process


def use_lanes(lanes, oltp_lanes):
    LANES[:] = list(lanes)
    OLTP_LANES[:] = list(oltp_lanes)


def is_oltp(cell_id):
    return any(f"/{lane}/" in cell_id for lane in OLTP_LANES)


def is_check_cell(cell_id):
    """The `strict` check cell of a write lane (a registered cell like the others: the parallel pass runs it, #878; the `solo` command still runs it n=3 for a kit that has one)."""
    return cell_id.endswith("@strict")


# ---------------------------------------------------------------- files and rows


def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def verify_inputs(root, manifest):
    """Check every file of `manifest` ({"files": {relpath: {"sha256", "bytes"}}}) under `root`; return the list of problems (empty = fine)."""
    problems = []
    for rel, want in sorted(manifest["files"].items()):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            problems.append(f"missing {rel}")
        elif os.path.getsize(p) != want["bytes"]:
            problems.append(f"{rel}: {os.path.getsize(p)} bytes, expected {want['bytes']}")
        elif sha256_file(p) != want["sha256"]:
            problems.append(f"{rel}: SHA-256 differs")
    return problems


def make_manifest(root, rels):
    return {
        "files": {
            r: {"bytes": os.path.getsize(os.path.join(root, r)), "sha256": sha256_file(os.path.join(root, r))}
            for r in sorted(rels)
        }
    }


def append_row(path, row):
    """One row, one write, one fsync, never edited (docs/results-schema.md)."""
    line = json.dumps(row, sort_keys=True, default=str) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)


def read_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def now_utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def cell_id(row):
    """backend/lane/scale/workload@durability: the key of a cell in every file of the harness."""
    return f"{row['backend']}/{row['lane']}/{row['scale']}/{row['workload']}@{row.get('durability_class') or '-'}"


# ---------------------------------------------------------------- statistics


def bootstrap_median(values, resamples=BOOT, seed=BOOT_SEED, alpha=0.05):
    """Median and the (alpha/2, 1 - alpha/2) points of `resamples` resampled medians from random.Random(seed)."""
    v = list(values)
    if not v:
        return None, None, None
    rng = random.Random(seed)
    n = len(v)
    meds = sorted(statistics.median([v[rng.randrange(n)] for _ in range(n)]) for _ in range(resamples))
    lo = meds[int(resamples * alpha / 2)]
    hi = meds[min(resamples - 1, int(resamples * (1 - alpha / 2)))]
    return statistics.median(v), lo, hi


def _betacf(a, b, x):
    tiny, qab, qap, qam = 1e-30, a + b, a + 1, a - 1
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 3e-16:
            break
    return h


def _t_cdf(t, df):
    x = df / (df + t * t)
    lb = math.lgamma(df / 2) + math.lgamma(0.5) - math.lgamma(df / 2 + 0.5)
    bt = math.exp(df / 2 * math.log(x) + 0.5 * math.log(1 - x) - lb) if 0 < x < 1 else 0.0
    ib = (
        bt * _betacf(df / 2, 0.5, x) / (df / 2)
        if x < (df / 2 + 1) / (df / 2 + 1.5 + 0.5)
        else 1 - bt * _betacf(0.5, df / 2, 1 - x) / 0.5
    )
    p = 0.5 * ib
    return 1 - p if t > 0 else p


def t_quantile(p, df):
    """Student t quantile by bisection on the exact CDF (no scipy)."""
    lo, hi = 0.0, 1e3
    for _ in range(200):
        mid = (lo + hi) / 2
        if _t_cdf(mid, df) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def welch(par, solo, level):
    """(difference of means, low, high) of a Welch t interval; the inputs are indexes (log scale)."""
    d = statistics.mean(par) - statistics.mean(solo)
    vp, vs = statistics.variance(par) / len(par), statistics.variance(solo) / len(solo)
    se = math.sqrt(vp + vs)
    if se == 0:
        return d, d, d
    df = (vp + vs) ** 2 / (vp**2 / (len(par) - 1) + vs**2 / (len(solo) - 1))
    h = t_quantile(0.5 + level / 2, df) * se
    return d, d - h, d + h


def sign(metric):
    return -1.0 if metric in HIGHER_IS_BETTER else 1.0


def run_index(metrics):
    """Mean over the decision metrics of the log of the value, sign turned for a throughput. None if a metric is missing or not positive."""
    vals = []
    for m, v in sorted(metrics.items()):
        if v is None or not v > 0:
            return None
        vals.append(sign(m) * math.log(v))
    return statistics.mean(vals) if vals else None


def metric_series(runs):
    """{metric: [signed log value per run]} over runs that all carry the metric."""
    names = sorted({m for r in runs for m in r["metrics"]})
    return {m: [sign(m) * math.log(r["metrics"][m]) for r in runs if r["metrics"].get(m)] for m in names}


def sd(values):
    return statistics.stdev(values) if len(values) > 1 else None


def bounds(cells):
    """cells: {cell: {"family": f, "solo": [runs]}}. Returns {cell: {"s", "index", "metrics": {m: B}} or None}."""
    own, own_m = {}, {}
    for c, v in cells.items():
        idx = [run_index(r["metrics"]) for r in v["solo"]]
        idx = [x for x in idx if x is not None]
        own[c] = sd(idx)
        own_m[c] = {m: sd(s) for m, s in metric_series(v["solo"]).items()}
    fam, fam_m = {}, {}
    for c, v in cells.items():
        if own[c] is not None:
            fam.setdefault(v["family"], []).append(own[c])
            for m, s in own_m[c].items():
                if s is not None:
                    fam_m.setdefault((v["family"], m), []).append(s)
    out = {}
    for c, v in cells.items():
        if own[c] is None:
            out[c] = None
            continue
        s = max(own[c], statistics.median(fam[v["family"]]))
        mets = {
            m: max(BOUND_MIN, math.exp(K_BOUND * max(x, statistics.median(fam_m[(v["family"], m)]))) - 1)
            for m, x in own_m[c].items()
            if x is not None
        }
        out[c] = {"s": s, "index": max(BOUND_MIN, math.exp(K_BOUND * s) - 1), "metrics": mets}
    return out


def verdict(par, solo, b, caps, per_metric):
    """par, solo: indexes per valid run; per_metric {m: (par, solo, bound)}. Returns (verdict, ratio, (lo90, hi90) as ratios, why)."""

    def ratio(x):
        return math.exp(x)

    if b is None or len(solo) < 2:
        return "UNDECIDED", None, None, "no bound: fewer than two solo runs"
    if b > BOUND_MAX:
        d = statistics.mean(par) - statistics.mean(solo) if par else None
        return (
            "NOT-DECIDABLE",
            None if d is None else ratio(d),
            None,
            f"the solo spread gives a bound of {b:.1%}, above {BOUND_MAX:.0%}",
        )
    if caps >= 2:
        return "FAIL", None, None, f"{caps} data runs ended at their cap"
    if len(par) < 2:
        return "UNDECIDED", None, None, f"{len(par)} valid parallel runs"
    d, lo90, hi90 = welch(par, solo, 0.90)
    iv = (ratio(lo90), ratio(hi90))
    lim = math.log1p(b)
    if len(par) >= MIN_PAR and len(solo) >= MIN_SOLO:
        _, lo, hi = welch(par, solo, 0.95)
        if lo > lim or hi < -lim:
            return "FAIL", ratio(d), iv, "the index is outside the bound"
        for m, (p, s, bm) in sorted(per_metric.items()):
            if len(p) >= 2 and len(s) >= 2:
                _, lo, hi = welch(p, s, 0.95)
                if lo > math.log1p(bm) or hi < -math.log1p(bm):
                    return "FAIL", ratio(d), iv, f"metric {m} is outside its bound"
    if len(par) < MIN_PAR or len(solo) < MIN_SOLO or caps:
        return "UNDECIDED", ratio(d), iv, f"{len(par)} valid parallel runs, {len(solo)} solo runs, {caps} at the cap"
    if -lim <= lo90 and hi90 <= lim:
        return "PASS", ratio(d), iv, ""
    return "UNDECIDED", ratio(d), iv, "the interval reaches over the bound"


def verdict_oltp(par, base, caps):
    """PREREG-pass-2 section 6: a table OLTP cell is decided by the interval of its ratio (parallel runs against the cell's anchors), not by the
    solo-spread bound. Returns (verdict, ratio, (lo90, hi90) as ratios, why)."""
    lim = math.log1p(OLTP_HALF)
    if len(base) < MIN_SOLO or len(par) < MIN_PAR:
        return "UNDECIDED", None, None, f"{len(par)} valid parallel runs, {len(base)} anchor runs"
    d, lo, hi = welch(par, base, 0.95)
    d9, lo90, hi90 = welch(par, base, 0.90)
    iv = (math.exp(lo90), math.exp(hi90))
    if caps >= 2:
        return "FAIL", math.exp(d), iv, f"{caps} data runs ended at their cap"
    if lo > lim or hi < -lim:
        return "FAIL", math.exp(d), iv, "the 95 percent interval of the ratio is outside plus or minus 10 percent"
    if (hi - lo) / 2 > lim:
        return (
            "NOT-DECIDABLE",
            math.exp(d),
            iv,
            f"the 95 percent interval of the ratio is wider than plus or minus {OLTP_HALF:.0%}",
        )
    if not caps and -lim <= lo90 and hi90 <= lim:
        return "PASS", math.exp(d), iv, ""
    return "UNDECIDED", math.exp(d), iv, "the 90 percent interval reaches over the limit"


def class_verdict(verdicts):
    """verdicts: list of cell verdict strings of one neighbour class."""
    dec = [v for v in verdicts if v in ("PASS", "FAIL", "UNDECIDED")]
    if not dec:
        return "UNDECIDED"
    fail = sum(v == "FAIL" for v in dec)
    if fail / len(dec) >= 0.2:
        return "FAIL"
    if fail == 0 and sum(v == "PASS" for v in dec) / len(dec) >= 0.8:
        return "PASS"
    return "UNDECIDED"


def aa_control(ratios):
    """Pooled A/A control over drift-check ratios (check index minus solo mean index, as ratios). Clean when the bootstrap interval contains 1 or lies inside 1 -+ AA_BAND."""
    if len(ratios) < 3:
        return {"clean": False, "n": len(ratios), "why": "fewer than 3 checks"}
    med, lo, hi = bootstrap_median(ratios)
    clean = (lo <= 1.0 <= hi) or (lo >= 1 - AA_BAND and hi <= 1 + AA_BAND)
    return {"clean": bool(clean), "n": len(ratios), "median": med, "lo": lo, "hi": hi}


# ---------------------------------------------------------------- answers


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def cell_equal(a, b):
    """Integer, text and date values exactly; other numbers within 0.0051 absolute or 1e-9 relative (PREREG section 11)."""
    if a is None or b is None:
        return a is None and b is None
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        if _is_int(a) and _is_int(b):
            return int(float(a)) == int(float(b))
        d = abs(na - nb)
        return d <= 0.0051 or d <= 1e-9 * max(abs(na), abs(nb))
    return str(a).strip() == str(b).strip()


def _is_int(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    if isinstance(x, float):
        return False
    s = str(x).strip()
    return s.lstrip("+-").isdigit()


RATIO_REL = (
    1e-6  # relative bound of a ratio or average column against the full-precision reference (humemai/mmdbbench#880)
)


class _Rel:
    """A reference value that is compared by a relative bound: the full-precision value of a ratio or average column."""

    def __init__(self, v):
        self.v = v


def _cmp(x, y):
    if isinstance(y, _Rel):
        nx, ny = _num(x), _num(y.v)
        if nx is None or ny is None:
            return cell_equal(x, y.v)  # a NULL answer (no row matched) is checked as before
        return abs(nx - ny) <= RATIO_REL * max(abs(nx), abs(ny)) or abs(nx - ny) <= 1e-12
    return cell_equal(x, y)


def _with_full(want, full, ratio_cols):
    """`want` with the ratio and average columns replaced by their full-precision values (from `full`, the rows of the full-precision reference, matched by the other columns of the row,
    so a tie that a reference sorted differently still finds its row). None when a row has no match: the check then stays at the printed reference for that query."""
    left, out = list(full), []
    for w in want:
        for i, f in enumerate(left):
            if len(f) == len(w) and all(cell_equal(a, b) for j, (a, b) in enumerate(zip(w, f)) if j not in ratio_cols):
                out.append([_Rel(f[j]) if j in ratio_cols else w[j] for j in range(len(w))])
                del left[i]
                break
        else:
            return None
    return out


def rows_equal(got, want, order_cols=None, full=None, ratio_cols=()):
    """(ok, note). `got` and `want` are lists of row sequences. Same order is `ok`; same multiset in another order is `order_tied`.

    `order_cols`: the positions of the query's ORDER BY columns. A different order is accepted as a tie only when those columns are equal row by row (a reversed or mis-sorted answer
    is `wrong`); without it any order of the same rows is accepted, as before (a caller that does not know the query).
    `full`, `ratio_cols`: the rows of a full-precision reference and the positions of the ratio and average columns. The printed reference holds them rounded (0.05 for an average
    discount), where 0.0051 absolute is 10 percent; against the full-precision value they are compared within `RATIO_REL` relative. The note says when no full-precision row was there."""
    if len(got) != len(want):
        return False, f"{len(got)} rows, expected {len(want)}"
    if any(len(g) != len(w) for g, w in zip(got, want)):
        return False, "column count differs"
    coarse = ""
    if ratio_cols:
        eff = _with_full(want, full, ratio_cols) if full else None
        if eff is None:
            coarse = "ratio columns checked against the printed reference only"
        else:
            want = eff
    if all(all(_cmp(x, y) for x, y in zip(g, w)) for g, w in zip(got, want)):
        return True, coarse
    if order_cols is not None and not all(all(_cmp(g[c], w[c]) for c in order_cols) for g, w in zip(got, want)):
        return False, "the rows are not in the order of the query's ORDER BY"
    rest = list(want)
    for g in got:
        for i, w in enumerate(rest):
            if all(_cmp(x, y) for x, y in zip(g, w)):
                del rest[i]
                break
        else:
            return False, "a row differs"
    return True, "order_tied" + (f"; {coarse}" if coarse else "")


def digest_rows(rows):
    """Order-sensitive digest of a result, taken outside the clock from the timed execution's own rows."""
    h = hashlib.sha256()
    for r in rows:
        h.update(
            ("|".join("" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v)) for v in r) + "\n").encode(
                "utf-8"
            )
        )
    return h.hexdigest()[:16]


def parse_answer_file(text):
    """The kit's `answers/qN.out`: a header line, then rows `a|b|c` (some end with `|`), padded with spaces."""
    lines = [x for x in text.splitlines() if x.strip()]
    rows = []
    for ln in lines[1:]:
        parts = [p.strip() for p in ln.split("|")]
        if parts and parts[-1] == "":
            parts = parts[:-1]
        rows.append(parts)
    return rows


# ---------------------------------------------------------------- classes and the schedule


def assign_classes(stats):
    """stats: list of {"id", "rss", "io_rate", "cores", "heat"}. The top fifth by each criterion in the order memory, disk, compute, heat; the rest is light."""
    n = len(stats)
    base, extra = divmod(n, 5)
    sizes = [base + (1 if i < extra else 0) for i in range(5)]
    keys = ["rss", "io_rate", "cores", "heat"]
    left = {s["id"]: s for s in stats}
    out = {}
    for cls, key, size in zip(CLASSES[:4], keys, sizes):
        pick = sorted(left, key=lambda i: (-(left[i].get(key) or 0.0), i))[:size]
        for i in pick:
            out[i] = cls
            del left[i]
    for i in left:
        out[i] = "light"
    return out


def runs_per_side(cell_id):
    """Solo target. Parallel studies read the target from their saved schedule (three by default)."""
    return N_RUNS


def run_figure(row):
    """The figure of one valid run for the spread rule: the geometric run index the analysis reads (`run_index`), as a ratio. None when the row has none."""
    ix = run_index(row.get("metrics") or {})
    return None if ix is None else math.exp(ix)


AA_SUFFIX = "~aa"  # the id of the copy of the control cell: the same cell, run in the same permutation


def row_key(row):
    """The key of a row's cell in the parallel pass: the cell id, with the suffix for a row of the A/A copy."""
    return cell_id(row) + (AA_SUFFIX if row.get("aa_copy") else "")


CLIENT_CELL_SUFFIX = re.compile(
    r"\.\d+clients$"
)  # the end of the workload name of a cell that names its number of clients, 1 included: all counts of a test need the same CPU quota (#1065)


def client_count(cid):
    """The number of clients the id of a cell, or of its A/A copy, names; None when it names none."""
    m = CLIENT_CELL_SUFFIX.search(cid.removesuffix(AA_SUFFIX).split("@")[0])
    return int(re.search(r"\d+", m[0])[0]) if m else None


def is_client_cell(cid):
    """True for the id of a cell that names its number of clients (`backend/lane/scale/<workload>.<n>clients@durability`, `.1clients` included) and for its
    A/A copy: a mixed pass runs these apart, as `--part clients`."""
    return client_count(cid) is not None


def aa_pairs(schedule):
    """Every A/A control of a schedule as {"cell", "copy"}: `aa` (the cells without a client count) and `aa_clients` (one per client count)."""
    return [a for a in (schedule.get("aa"), *schedule.get("aa_clients", ())) if a]


def aa_cell(cells, pool):
    """The cell of `pool` whose copy is an A/A control: the one with the shortest wall time, ties by id (a cheap cell, so five more runs cost little); None for an empty pool.
    A cell whose calibration runs did not answer has no figure to compare, so it is the control only when no other cell is left (#794)."""
    pool = [c for c in pool if cells[c].get("answered", True)] or pool
    return min(pool, key=lambda c: (cells[c]["wall"], c)) if pool else None


ANSWERED = (
    "answered",
    "rewrite",
)  # the outcomes of a run that has a figure; any other finished outcome censors the cell (#878)


def run_wall_s(row):
    """The wall time of a run: the child's own, else the driver's from start to end (a run that was stopped over its limit has no `wall_s`), else None."""
    if row.get("wall_s") is not None:
        return row["wall_s"]
    if row.get("t0") is not None and row.get("t1") is not None:
        return row["t1"] - row["t0"]
    return None


FALLBACK_WALL_S = (
    3600.0  # the solo wall time given to a cell that has no solo run: a long cell for the shuffle's duration estimate
)


def cpu_and_io(rows):
    """(CPU seconds, MiB moved) of a cell: the median over its runs of each run's own figures. A server inside the driver's scope (`scoped_server`, #1112) has
    no `server_*` figures, and `cpu_s` and `io_blocks` are the driver's alone, so such a run is read from the scope's figures; a run with its own server
    container is read from the driver's and the server's. Each run chooses by itself, and CPU and disk by themselves, since a scope may have no `io.stat`.
    A scoped run without the scope's figure is left out, unless no run has one: then the driver's own figure is all there is."""

    def num(r, key):
        return r.get(key) or 0.0

    def driver_and_server_cpu(r):
        return num(r, "cpu_s") + num(r, "server_cpu_s")

    def driver_and_server_io(r):
        return num(r, "io_blocks") * 512 / 1048576 + num(r, "server_io_read_mib") + num(r, "server_io_write_mib")

    def scope_cpu(r):
        return r.get("scope_cpu_s")

    def scope_io(r):
        return (
            None if r.get("scope_io_read_mib") is None else num(r, "scope_io_read_mib") + num(r, "scope_io_write_mib")
        )

    def median(scoped, plain):
        values = [scoped(r) if r.get("scoped_server") else plain(r) for r in rows]
        values = [v for v in values if v is not None] or [plain(r) for r in rows]
        return statistics.median(values) if values else 0.0

    return median(scope_cpu, driver_and_server_cpu), median(scope_io, driver_and_server_io)


def calibration_stats(rows):
    """{cell: {"wall", "cores", "io_rate", "heat"}} from the valid calibration rows (medians, the same figures `solo_stats` reads from a solo run). A cell whose peak comes from the
    cap has no solo run; its calibration run is the only measurement of its wall time, so the balance, the control cell and the classes read it (#878)."""
    by = {}
    for r in rows:
        if r.get("mode") == "calibration" and r.get("valid"):
            by.setdefault(row_key(r), []).append(r)
    out = {}
    for cid, rs in by.items():

        def med(key, default=0.0):
            v = [r.get(key) for r in rs if r.get(key) is not None]
            return statistics.median(v) if v else default

        walls = [w for w in map(run_wall_s, rs) if w is not None]
        wall = max(statistics.median(walls), 1e-6) if walls else FALLBACK_WALL_S
        cpu, io = cpu_and_io(rs)
        out[cid] = {"wall": wall, "cores": cpu / wall, "io_rate": io / wall, "heat": cpu}
        if not any(r.get("outcome", "answered") in ANSWERED for r in rs):
            out[cid]["answered"] = False
    return out


def with_cap_peaks(stats, cell_ids, peak_mb, calibration=None):
    """The solo figures plus every cell of `cell_ids` that has none (or has a peak of 0) at the lane's documented memory cap `peak_mb` (MiB), so the
    shared queue admits it by its cap instead of keeping it solo only (#378, dated amendment). Every entry says where its peak came from (`peak_source`:
    `solo` or `cap`); a cap cell has no solo wall time, class figures or anchors. `peak_mb` None or 0 leaves `stats` as they are."""
    if not peak_mb:
        return [dict(s, peak_source="solo") for s in stats]
    out, seen = [], set()
    for s in stats:
        seen.add(s["id"])
        out.append(
            dict(s, peak_source="solo") if (s.get("rss") or 0) > 0 else dict(s, rss=float(peak_mb), peak_source="cap")
        )
    # only the largest client count of a test is calibrated: the other counts take its wall time and load figures
    calibration = sq.borrow_calibration(calibration or {}, list(cell_ids))
    for cid in sorted(set(cell_ids) - seen):
        cal = calibration.get(
            cid
        )  # a calibration run measured this cell: its wall time and load figures, not the long default (#878)
        out.append(
            {
                "id": cid,
                "rss": float(peak_mb),
                "io_rate": cal["io_rate"] if cal else 0.0,
                "cores": cal["cores"] if cal else 0.0,
                "heat": cal["heat"] if cal else 0.0,
                "wall": cal["wall"] if cal else FALLBACK_WALL_S,
                "unmeasured": cal is None,
                "peak_source": "cap",
                **({"answered": False} if cal and not cal.get("answered", True) else {}),
            }
        )
    return out


def plan_stats(solo, cell_ids, peak_fallback_gb=None, calibration=None):
    """What a lane's `plan` builds the schedule from: the solo figures, the cells without a peak at the fallback cap if one is given."""
    if not peak_fallback_gb:
        return with_cap_peaks(solo, [], None)
    ids = (
        cell_ids() if callable(cell_ids) else cell_ids
    )  # a callable: the study cells are read only when a fallback is asked for
    return with_cap_peaks(solo, ids, int(round(peak_fallback_gb * 1024)), calibration)


def calibration_first_mb(gb):
    """The first calibration cap in MiB from `--calibration-first-gb`, None when it is not given (humemai/mmdbbench#676)."""
    if gb is None:
        return None
    if gb <= 0:
        raise SystemExit(
            f"--calibration-first-gb must be above 0 GiB, got {gb}: a cap of 0 or less would reserve nothing in the queue (#678)"
        )
    return int(round(gb * 1024))


def calibration_first_kwargs(gb):
    """`build_schedule` keyword for `--calibration-first-gb`: empty when the flag is not given, so a plan without it is the call it was."""
    mb = calibration_first_mb(gb)
    return {"calibration_first_mb": mb} if mb else {}


def build_schedule(
    stats,
    seed=SEED,
    calibration_first_mb=None,
    needed=sq.NEEDED,
    needed_spread=sq.NEEDED_SPREAD,
    spread_limit=sq.SPREAD_LIMIT,
):
    """stats: [{"id", "rss", "io_rate", "cores", "heat", "wall"}]. Returns the schedule dict (JSON-able).

    The parallel pass is one shared queue (shared_queue.py, #378): the queue itself is built by `parallel` from this schedule and the workers config,
    which has no default. This holds what the queue is built from: every cell with its class, its wall time and its peak memory (`rss`, in MiB; see
    `peak_source`), the runs it needs (`needed`, 3 by default), the cells that stay solo because they have no peak, and the A/A control: one queued cell is queued a second
    time under the id of its copy (`aa`), permuted with the others. There are no anchors and no solo reference."""
    classes = assign_classes(stats)
    cells = [{"id": s["id"], "class": classes[s["id"]], "wall": s["wall"]} for s in stats]
    unanswered = {s["id"] for s in stats if not s.get("answered", True)}  # never the A/A control (aa_cell)
    peaks = {s["id"]: round(s.get("rss") or 0.0, 1) for s in stats}
    solo_only = {c: "no measured solo peak" for c in sorted(peaks) if peaks[c] <= 0}
    queued = [c["id"] for c in cells if c["id"] not in solo_only]
    cell_info = {
        c["id"]: {"class": c["class"], "wall": c["wall"], **({"answered": False} if c["id"] in unanswered else {})}
        for c in cells
    }
    source = {x["id"]: x.get("peak_source", "solo") for x in stats}
    need = {c: needed for c in queued}  # the first runs; `needed_spread` and `spread_limit` ride in the schedule
    # one control among the cells without a client count, and one for each client count: they run in different parts of a mixed pass, and each
    # count has neighbours of its own (#898, #1065)
    pools = {}
    for c in queued:
        pools.setdefault(client_count(c), []).append(c)
    controls = {n: aa_cell(cell_info, pool) for n, pool in pools.items()}
    for c in controls.values():
        cp = c + AA_SUFFIX
        classes[cp], cell_info[cp], peaks[cp], source[cp], need[cp] = (
            classes[c],
            dict(cell_info[c]),
            peaks[c],
            source[c],
            need[c],
        )
    pairs = {n: {"cell": c, "copy": c + AA_SUFFIX} for n, c in controls.items()}
    out = {
        "seed": seed,
        "classes": classes,
        "cells": cell_info,
        "peaks_mb": peaks,
        "peak_source": source,
        "needed": need,
        "solo_only": solo_only,
        "aa": pairs.get(None),
        "aa_clients": [pairs[n] for n in sorted(n for n in pairs if n is not None)],
        **sq.rule_of(needed, needed_spread, spread_limit),
    }
    # A solo row without RSS and a replan after calibration both use cap peaks too.
    if stats and all(s.get("unmeasured") is True for s in stats):
        out["unmeasured"] = True
    if calibration_first_mb:
        out["calibration_first_mb"] = int(
            calibration_first_mb
        )  # a cell with only the cap is first calibrated at this smaller cap (#676)
    return out


def schedule_check(sched):
    """Problems of a schedule: every queued cell has a peak and a class, needs the same runs as the others, and some cell is queued at all."""
    problems = []
    if not sched["needed"]:
        problems.append("no cell has a peak: nothing to queue")
    for c, n in sched["needed"].items():
        if c not in sched["classes"] or sched["peaks_mb"].get(c, 0) <= 0:
            problems.append(f"{c}: no class or no peak")
        if n != next(iter(sched["needed"].values())):
            problems.append(f"{c}: needs {n} runs, the first cell needs {next(iter(sched['needed'].values()))}")
    if any(a["copy"] not in sched["needed"] for a in aa_pairs(sched)):
        problems.append("an A/A copy is not queued")
    return problems
