"""What a host job's containers carry (humem-ops#971). Standard library only, no other import, so every harness can use it.

Under a host job the Worker sets HUMEMOPS_JOB to the name of the job's unit. A container runs under the Docker daemon, outside
the job's unit, and the Worker counts its load as the job's own only when its label `humemops.job` names that unit; any
other container on the host reads as foreign load and voids a timed run. So every `docker run` of this harness adds
JOB_LABEL. Empty when HUMEMOPS_JOB is not set (a run by hand, a test), so nothing changes there."""

import os

HELPER_CPUS_ENV = "MMDB_HELPER_CPUS"  # set by the driver for the child of a pinned cell: its cpu list


def cores_of(cpus):
    """How many cores a cpu list names: "0-1" is 2, "0-3,8" is 5, "14,15" is 2. A cell's CPU quota (`CPUQuota=`, `docker --cpus`) is this
    number of cores, the one signal every engine reads the same way (cgroup quota), next to the pin that places the cell."""
    n = 0
    for part in str(cpus).split(","):
        a, _, z = part.strip().partition("-")
        if a:
            n += int(z) - int(a) + 1 if z else 1
    return max(1, n)


def cell_pin():
    """`docker run` arguments that put a container on the cell's own cpus with the cell's quota (empty outside a pinned cell). The helper containers of the
    harness (the copy of a volume, the page-cache drop, a `chown`) run under the Docker daemon, which no `taskset` reaches: without these they ran on any
    core and the load they made outside the cell's cpus could void the cell as foreign load (#878). An engine's own `--cpuset-cpus` and `--cpus` come
    later in its argv and win (the last of a repeated flag counts), and they name the same cpus."""
    cpus = os.environ.get(HELPER_CPUS_ENV)
    return ("--cpuset-cpus", cpus, "--cpus", str(cores_of(cpus))) if cpus else ()


# What every `docker run` of the harness adds: the job label (a container the Worker counts as the job's own) and the cell's pin. Both are read when this module is imported, so a child
# started with the environment of its cell has them from its first container on.
JOB_LABEL = (
    ("--label", f"humemops.job={os.environ['HUMEMOPS_JOB']}") if os.environ.get("HUMEMOPS_JOB") else ()
) + cell_pin()


def cell_cores():
    """The number of cores this cell may run on: `len(os.sched_getaffinity(0))`, at least 1. A cell is pinned to its own cores, and
    `os.cpu_count()` and `nproc --all` report the host (FAIRNESS F6), so every engine that sizes a pool is told this number."""
    return max(1, len(os.sched_getaffinity(0)))


def cell_fields(cpus=None):
    """What a row says about its cell's CPU signals (mmdbbench#754): the cores of the cell and the CPU quota that equals them
    (`CPUQuota=<cores>00%` on the scope, `docker --cpus`). `cpus` is the cell's cpu list; None reads the affinity of this process."""
    n = cores_of(cpus) if cpus else cell_cores()
    return {"cell_cores": n, "cell_cpu_quota_pct": n * 100}


def emit_with_cell_fields(emit, cpus):
    """`emit` with the cell's cores and quota added to every row it receives (a lane's `execute(..., claim_cpus, emit)`)."""
    fields = cell_fields(cpus)

    def wrapped(row, *a, **k):
        for key, v in fields.items():
            row.setdefault(key, v)
        return emit(row, *a, **k)

    return wrapped


def job_unit():
    """The systemd unit of the host job this process runs in (the Worker's HUMEMOPS_JOB), or None when run by hand or in a test."""
    return os.environ.get("HUMEMOPS_JOB") or None


def scope_job_properties():
    """`systemd-run -p` arguments that tie a cell's scope to the job's unit: `BindsTo=<unit>` stops the scope when the unit stops (the scope is a child of the
    user manager, not of the unit, so a stop of the job would leave the cell running), `After=<unit>` orders it behind the unit. Empty outside a host job."""
    unit = job_unit()
    return ["-p", f"BindsTo={unit}", "-p", f"After={unit}"] if unit else []


def memory_flags(limit):
    """The memory limit of a `docker run`, with no swap. `--memory` alone lets the container swap as much again as its limit on a host with swap, while the scope
    of an embedded database has `MemorySwapMax=0`; `--memory-swap` equal to `--memory` gives a served database the same rule (mmdbbench#794). Every `docker run`
    of the harness that sets a memory limit takes it from here (`test_docker_run_memory_cap.py`)."""
    return ("--memory", str(limit), "--memory-swap", str(limit))
