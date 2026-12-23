#!/usr/bin/env python3
"""The cores of the workers of the shared queue (humemai/mmdbbench#934). Nobody types them: they follow from the cores the job was given and the CPU topology.

* The cores given are `HUMEM_HOST_CPUS`, else the affinity of this process.
* A worker is whole physical cores with all their hardware threads (`thread_siblings_list`): one core for a one-client cell, three for the 8-client cells.
* One kind of core, read as Linux shows it (`cpu_core` and `cpu_atom` on a hybrid x86 machine, neither on a machine with one kind): the performance cores when the job holds any.
* What does not fill a worker, the cores of the other kind, and a core of which the job holds only some threads stay idle, and the output says so.

usage: worker_sets.py    prints the cpus of the one-client workers as one list, and the sets on stderr
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import shared_queue as sq

SYSFS = "/sys/devices"  # the tests point this at a fake tree
KINDS = {"cpu_core": "performance cores", "cpu_atom": "efficiency cores"}  # in the order they are preferred
ONE_KIND = "cores of one kind"
ONE_CLIENT_CORES = 1
EIGHT_CLIENT_CORES = 3


def given_cpus():
    text = os.environ.get("HUMEM_HOST_CPUS")
    return sq.parse_cpus(text) if text else sorted(os.sched_getaffinity(0))


def _cpu_list(path):
    """The cpus a sysfs file lists, or None when there is no such file."""
    try:
        with open(path, encoding="ascii") as fh:
            return set(sq.parse_cpus(fh.read().strip()))
    except FileNotFoundError:
        return None


def topology(cpus):
    """{cpu: (the hardware threads of its physical core, its kind of core)}."""
    listed = {name: _cpu_list(f"{SYSFS}/{name}/cpus") for name in KINDS}
    out = {}
    for c in cpus:
        threads = _cpu_list(f"{SYSFS}/system/cpu/cpu{c}/topology/thread_siblings_list")
        if not threads:
            raise sq.QueueError(f"no CPU topology for cpu {c} under {SYSFS}: is it online?")
        kind = next((KINDS[n] for n, members in listed.items() if members and c in members), ONE_KIND)
        out[c] = (frozenset(threads), kind)
    return out


def check(workers, topo):
    """Refuse sets (lists of cpus) in which two workers share a physical core, or one worker holds two kinds of cores."""
    owner = {}
    for i, cpus in enumerate(workers):
        kinds = sorted({topo[c][1] for c in cpus})
        if len(kinds) > 1:
            raise sq.QueueError(f"worker {sq.format_cpus(cpus)} mixes {' and '.join(kinds)}")
        for c in cpus:
            if owner.setdefault(topo[c][0], i) != i:
                raise sq.QueueError(f"two workers share the physical core of cpu {c}")


def worker_sets(cores_per_worker):
    """(workers, kind, idle): the cpu list of each worker, the kind of their cores, and {why: cpus} of the given cpus that stay idle."""
    given = given_cpus()
    topo = topology(given)
    whole = sorted({t for t, _ in topo.values() if t <= set(given)}, key=min)
    kinds = {topo[min(t)][1] for t in whole}
    kind = next((k for k in (*KINDS.values(), ONE_KIND) if k in kinds), None)
    cores = [t for t in whole if topo[min(t)][1] == kind]
    n = len(cores) // cores_per_worker
    if not n:
        raise sq.QueueError(
            f"too few cores: a worker needs {cores_per_worker} whole physical core(s) of one kind, "
            f"and cpus {sq.format_cpus(given)} hold {len(cores)}"
        )
    step = cores_per_worker
    workers = [sorted(c for t in cores[i * step : (i + 1) * step] for c in t) for i in range(n)]
    check(workers, topo)
    used = {c for w in workers for c in w}
    idle = {}
    for c in given:
        if c in used:
            continue
        threads, k = topo[c]
        why = "only part of the core given" if not threads <= set(given) else k if k != kind else "left over"
        idle.setdefault(why, []).append(c)
    return workers, kind, idle


def describe(cores_per_worker, workers, kind, idle):
    rest = "; ".join(f"{sq.format_cpus(c)} ({why})" for why, c in idle.items()) or "none"
    sets = "/".join(sq.format_cpus(w) for w in workers)
    return f"workers: {sets} (physical cores per worker: {cores_per_worker}, {kind}); idle cpus: {rest}"


def queue_config(budget_gb, margin_mb, cores_per_worker=ONE_CLIENT_CORES):
    """The `QueueConfig` of a pass on the workers of this job. The budget and the margin have no default."""
    if budget_gb is None or margin_mb is None:
        raise sq.QueueError("the queue driver needs --budget-gb and --margin-mb; there is no default")
    workers, kind, idle = worker_sets(cores_per_worker)
    print(describe(cores_per_worker, workers, kind, idle), flush=True)
    return sq.QueueConfig([sq.format_cpus(w) for w in workers], int(round(float(budget_gb) * 1024)), margin_mb)


def main():
    try:
        workers, kind, idle = worker_sets(ONE_CLIENT_CORES)
    except sq.QueueError as e:
        print(f"QUEUE_CONFIG: {e}", file=sys.stderr)
        return 1
    print(describe(ONE_CLIENT_CORES, workers, kind, idle), file=sys.stderr)
    print(sq.format_cpus(c for w in workers for c in w))
    return 0


if __name__ == "__main__":
    sys.exit(main())
