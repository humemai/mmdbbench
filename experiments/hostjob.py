"""What a host job's containers carry (humem-ops#971). Standard library only, no other import, so every harness can use it.

Under a host job the Worker sets HUMEMOPS_JOB to the name of the job's unit. A container runs under the Docker daemon, outside
the job's unit, and the Worker counts its load as the job's own only when its label `humemops.job` names that unit; any
other container on the host reads as foreign load and voids a timed run. So every `docker run` of this harness adds
JOB_LABEL. Empty when HUMEMOPS_JOB is not set (a run by hand, a test), so nothing changes there."""

import os

JOB_LABEL = ("--label", f"humemops.job={os.environ['HUMEMOPS_JOB']}") if os.environ.get("HUMEMOPS_JOB") else ()


def cell_cores():
    """The number of cores this cell may run on: `len(os.sched_getaffinity(0))`, at least 1. A cell is pinned to its own cores, and
    `os.cpu_count()` and `nproc --all` report the host (FAIRNESS F6), so every engine that sizes a pool is told this number."""
    return max(1, len(os.sched_getaffinity(0)))


def cores_of(cpus):
    """How many cores a cpu list names: "0-1" is 2, "0-3,8" is 5, "14,15" is 2. A cell's CPU quota (`CPUQuota=`, `docker --cpus`) is this
    number of cores, the one signal every engine reads the same way (cgroup quota), next to the pin that places the cell."""
    n = 0
    for part in str(cpus).split(","):
        a, _, z = part.strip().partition("-")
        if a:
            n += int(z) - int(a) + 1 if z else 1
    return max(1, n)
