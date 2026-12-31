"""What a host job's containers carry (humem-ops#971). Standard library only, no other import, so every harness can use it.

Under a host job the Worker sets HUMEMOPS_JOB to the name of the job's unit. A container runs under the Docker daemon, outside
the job's unit, and the Worker counts its load as the job's own only when its label `humemops.job` names that unit; any
other container on the host reads as foreign load and voids a timed run. So every `docker run` of this harness adds
JOB_LABEL. Empty when HUMEMOPS_JOB is not set (a run by hand, a test), so nothing changes there."""

import os

DRIVER_SCOPE_ENV = "MMDB_DRIVER_SCOPE"
HELPER_CPUS_ENV = "MMDB_HELPER_CPUS"  # set by the driver for the child of a cell: the cpus it is placed on
CELL_CORES_ENV = (
    "MMDB_CELL_CORES"  # set by the shared queue for the child of a cell: its share, the number of cpus of its quota
)
NO_QUOTA_ENV = "MMDB_CELL_NO_QUOTA"  # set for a queued run without a scope (a smoke run): it has a share, but no quota holds its client
CPU_PERIOD_US = 10_000  # the period of every CPU quota of a cell (10 ms, not the default 100 ms): a held-back cell waits some milliseconds


def cpus_in(cpus):
    """How many cpus a cpu list names: "0-1" is 2, "0-3,8" is 5, "14,15" is 2."""
    n = 0
    for part in str(cpus).split(","):
        a, _, z = part.strip().partition("-")
        if a:
            n += int(z) - int(a) + 1 if z else 1
    return max(1, n)


def cell_share(placed):
    """The cell's share from `MMDB_CELL_CORES`, or None when it is not set. `placed` is the number of cpus of the cell's placement. A value that is not a
    positive integer, or is above `placed`, stops the cell: a quota or a pool sized from it would not be what the queue gave."""
    raw = os.environ.get(CELL_CORES_ENV)
    if raw is None:
        return None
    if not (raw.isascii() and raw.isdigit() and 1 <= int(raw) <= placed):
        raise SystemExit(
            f"{CELL_CORES_ENV}={raw!r}: it must be a whole number from 1 to {placed}, the number of cpus this cell is placed on"
        )
    return int(raw)


def cores_of(cpus):
    """The cores a cell placed on the cpu list `cpus` may use: its share (`MMDB_CELL_CORES`) under the shared queue, else every cpu the list names. This is
    the number of the CPU quota (`CPUQuota=`, `docker --cpu-quota`), the one signal every engine reads the same way (cgroup quota), and of the pool settings."""
    placed = cpus_in(cpus)
    share = cell_share(placed)
    return placed if share is None else share


def pg_hnsw_build(mem_gib, n_cpus):
    """How a pgvector server builds its HNSW index, one rule for the vector and the cross-model lane: `(--shm-size, ("-c", ...) flags)` for a cell of `mem_gib` GiB and `n_cpus` cores.

    Half of the memory as `maintenance_work_mem`, a build pool of the cores minus one, and `max_wal_size` 8 GB. /dev/shm of a container is 64 MB by default, and the parallel
    build asks for a shared memory segment of `maintenance_work_mem` ("DiskFull: could not resize shared memory segment"). The segment lives in the container's memory cap, so
    /dev/shm gets `maintenance_work_mem` plus 1 GiB. Resource fitting of the documented memory setting, not a tuning knob."""
    mem_gib = int(mem_gib)
    whole = mem_gib // 2
    mwm = f"{whole}GB" if whole else f"{mem_gib * 512}MB"  # PostgreSQL rejects zero
    flags = (
        f"maintenance_work_mem={mwm}",
        f"max_parallel_maintenance_workers={max(n_cpus - 1, 0)}",
        f"max_parallel_workers={n_cpus}",
        "max_wal_size=8GB",
    )
    return f"{whole + 1}g", tuple(x for flag in flags for x in ("-c", flag))


def container_cpu_flags(cpus):
    """The `docker run` arguments of a cell's CPUs: the placement (`--cpuset-cpus`) and the quota of `cores_of(cpus)` cores over `CPU_PERIOD_US`
    (Docker refuses `--cpus` together with `--cpu-period`). Every container of a cell takes them from here."""
    return (
        "--cpuset-cpus",
        str(cpus),
        "--cpu-period",
        str(CPU_PERIOD_US),
        "--cpu-quota",
        str(cores_of(cpus) * CPU_PERIOD_US),
    )


def cell_pin():
    """`container_cpu_flags` of the cell's placement for the helper containers of the harness (empty outside a cell). The helpers (the copy of a volume, the
    page-cache drop, a `chown`) run under the Docker daemon, which no `taskset` reaches: without these they ran on any core and the load they made outside
    the pass's cpus could void the cell as foreign load (#878). An engine's own `container_cpu_flags` come later in its argv and win (the last of a
    repeated flag counts), and they name the same."""
    cpus = os.environ.get(HELPER_CPUS_ENV)
    return container_cpu_flags(cpus) if cpus else ()


# What every `docker run` of the harness adds: the job label (a container the Worker counts as the job's own) and the cell's CPU flags. Both are read when this module is imported, so a child
# started with the environment of its cell has them from its first container on.
JOB_LABEL = (
    ("--label", f"humemops.job={os.environ['HUMEMOPS_JOB']}") if os.environ.get("HUMEMOPS_JOB") else ()
) + cell_pin()


def cell_cores():
    """The number of cores this cell may use: its share (`MMDB_CELL_CORES`) under the shared queue, else `len(os.sched_getaffinity(0))`. The affinity of a
    queued cell is the placement it shares with the other cells, and `os.cpu_count()` and `nproc --all` report the host (FAIRNESS F6), so every engine that
    sizes a pool is told this number."""
    placed = max(1, len(os.sched_getaffinity(0)))
    share = cell_share(placed)
    return placed if share is None else share


def cell_fields(cpus=None):
    """What a row says about its cell's CPU signals (mmdbbench#754): the cores of the cell and the CPU quota that equals them
    (`CPUQuota=<cores>00%` on the scope, `docker --cpu-quota`), None for a queued run without a scope. Without an explicit CPU list, a scoped driver
    uses the requested placement and verifies its live affinity separately. Other callers use the affinity of this process."""
    # A narrower live affinity must reach the budget check, not exit here before it can record the failure.
    if cpus is None and DRIVER_SCOPE_ENV in os.environ:
        cpus = os.environ.get(HELPER_CPUS_ENV)
    n = cores_of(cpus) if cpus else cell_cores()
    return {"cell_cores": n, "cell_cpu_quota_pct": None if os.environ.get(NO_QUOTA_ENV) else n * 100}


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
