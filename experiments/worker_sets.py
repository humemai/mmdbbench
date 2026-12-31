#!/usr/bin/env python3
"""The workers of the shared queue (humemai/mmdbbench#934). Nobody types them: they follow from the cores the job was given and the CPU topology.

* The cores given are `HUMEM_HOST_CPUS`, else the affinity of this process.
* A worker is a slot. Its CPU quota covers the hardware threads of whole physical cores (`thread_siblings_list`).
  The mixed pass with `--part one` (cells without a client count) uses two cores per slot. Standalone lanes retain one. A slot of `--part clients`
  (every cell that names its number of clients, 1 included, so that all counts have one quota) needs two three-core shares (its clients and its server
  are busy at once), at least one slot.
* One kind of core, read as Linux shows it (`cpu_core` and `cpu_atom` on a hybrid x86 machine, neither on a machine with one kind): the performance cores
  when the job holds any.
* Every slot is placed on all whole cores of that kind. The cores of the other kind, and a core of which the job holds only some threads, stay idle, and
  the output says so.

usage: worker_sets.py    prints the cpus the one-client workers are placed on, and the workers on stderr
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import shared_queue as sq

SYSFS = "/sys/devices"  # the tests point this at a fake tree
KINDS = {"cpu_core": "performance cores", "cpu_atom": "efficiency cores"}  # in the order they are preferred
ONE_KIND = "cores of one kind"
STANDALONE_CORES = 1
MIXED_ONE_CLIENT_CORES = 2  # mixed_pass --part one, including calibration and planning
CLIENT_COUNT_CORES = 3  # mixed_pass --part clients: the same at 1, 2 and 4 clients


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


def worker_sets(cores_per_worker):
    """(slots, share, placement, kind, idle): how many runs go at once, the cpus each one's quota has, the cpus every run is placed on, the kind of
    their cores, and {why: cpus} of the given cpus that stay idle."""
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
    threads = {len(t) for t in cores}
    if len(threads) != 1:
        raise sq.QueueError(f"the {kind} have different numbers of threads {sorted(threads)}: no one share fits them")
    placement = sorted(c for t in cores for c in t)
    share = cores_per_worker * threads.pop()
    if (
        cores_per_worker == CLIENT_COUNT_CORES
    ):  # the clients and the server of a cell with a client count each have a quota of the share, and both are busy at once: the two together fill the placement
        n = max(1, len(placement) // (2 * share))
    idle = {}
    for c in given:
        if c in placement:
            continue
        core, k = topo[c]
        why = "only part of the core given" if not core <= set(given) else k
        idle.setdefault(why, []).append(c)
    return n, share, placement, kind, idle


def describe(cores_per_worker, slots, share, placement, kind, idle):
    rest = "; ".join(f"{sq.format_cpus(c)} ({why})" for why, c in idle.items()) or "none"
    return (
        f"workers: {slots} of {share} cpus each, all placed on cpus {sq.format_cpus(placement)} "
        f"(physical cores per worker: {cores_per_worker}, {kind}); idle cpus: {rest}"
    )


def queue_config(budget_gb, margin_mb, cores_per_worker=STANDALONE_CORES):
    """The `QueueConfig` of a pass on the workers of this job. The budget and the margin have no default."""
    if budget_gb is None or margin_mb is None:
        raise sq.QueueError("the queue driver needs --budget-gb and --margin-mb; there is no default")
    slots, share, placement, kind, idle = worker_sets(cores_per_worker)
    print(describe(cores_per_worker, slots, share, placement, kind, idle), flush=True)
    return sq.QueueConfig(slots, share, sq.format_cpus(placement), int(round(float(budget_gb) * 1024)), margin_mb)


def main():
    try:
        slots, share, placement, kind, idle = worker_sets(STANDALONE_CORES)
    except sq.QueueError as e:
        print(f"QUEUE_CONFIG: {e}", file=sys.stderr)
        return 1
    print(describe(STANDALONE_CORES, slots, share, placement, kind, idle), file=sys.stderr)
    print(sq.format_cpus(placement))
    return 0


if __name__ == "__main__":
    sys.exit(main())
