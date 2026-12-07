#!/usr/bin/env python3
"""llc.py --cpus LIST --seconds S : the L3 cell of the lane layout study (PREREG.md), a paired A/B/A2 probe.

The two kernels are the ones of the Humem Ops qualification probes (probes.py, a byte copy in this folder): arm A is the cpu kernel, arm B the same kernel plus a walk
over a 16 MiB table (larger than an L2 cache, so a neighbour that shares the L3 cache moves arm B more than arm A), arm A2 is the code of A. Same protocol and the same
JSON keys as kprobe.c: "ready" on standard error, one "go" line on standard input, one JSON line on standard output.
Exit: 0 a result, 2 usage, 3 the pin did not hold, 4 setup or go failed, 5 no round finished. Standard library only.
"""

import json
import os
import resource
import signal
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import probes  # noqa: E402  (the vendored qualification probes, covered by SHA256SUMS)

ORDERS = (("A", "B", "A2"), ("B", "A2", "A"), ("A2", "A", "B"), ("A", "A2", "B"), ("A2", "B", "A"), ("B", "A", "A2"))
MIN_ROUNDS = 8
STOP = False


def on_term(signum, frame):  # noqa: ARG001
    global STOP
    STOP = True


def self_counters():
    delay = read = written = 0
    try:
        delay = int(Path("/proc/self/schedstat").read_text().split()[1])
        for line in Path("/proc/self/io").read_text().splitlines():
            key, _, value = line.partition(": ")
            if key == "read_bytes":
                read = int(value)
            elif key == "write_bytes":
                written = int(value)
    except (OSError, ValueError, IndexError):
        pass
    return delay, read, written


def quantile(values, q):
    ordered = sorted(values)
    pos = q * (len(ordered) - 1)
    low = int(pos)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def main(argv):
    args = dict(zip(argv[::2], argv[1::2]))
    if set(args) != {"--cpus", "--seconds"}:
        print("usage: llc.py --cpus LIST --seconds S", file=sys.stderr)
        return 2
    seconds = float(args["--seconds"])
    try:
        allowed = probes.pin(args["--cpus"])
    except probes.ProbeError as exc:
        print(exc, file=sys.stderr)
        return exc.code
    table = probes.setup_ab()["table"]
    signal.signal(signal.SIGTERM, on_term)
    signal.signal(signal.SIGINT, on_term)
    print("ready", file=sys.stderr, flush=True)
    if sys.stdin.readline().strip() != "go":
        print("no go line", file=sys.stderr)
        return 4
    usage0, counters0 = resource.getrusage(resource.RUSAGE_SELF), self_counters()
    wall0, begin = time.time(), time.perf_counter()
    end = begin + seconds
    ba, aa, ta, tb, seen = [], [], [], [], set()
    total = moves = 0
    last_cpu = first_done = None
    getcpu = getattr(os, "sched_getcpu", None)
    while not STOP:
        times = {}
        for arm in ORDERS[total % 6]:
            started = time.perf_counter()
            probes.kernel(probes.AB_STEPS)
            if arm == "B":
                probes.table_walk(table, probes.AB_STEPS)
            times[arm] = time.perf_counter() - started
        try:
            cpu = getcpu() if getcpu else int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[36])
            seen.add(cpu)
            moves += last_cpu is not None and cpu != last_cpu
            last_cpu = cpu
        except (OSError, ValueError, IndexError):
            pass
        if total == 0:
            first_done = time.perf_counter()
        else:
            ba.append(times["B"] / times["A"])
            aa.append(times["A2"] / times["A"])
            ta.append(times["A"] * 1e9)
            tb.append(times["B"] * 1e9)
        total += 1
        if time.perf_counter() >= end and len(ba) >= MIN_ROUNDS:
            break
    done, wall1 = time.perf_counter(), time.time()
    usage1, counters1 = resource.getrusage(resource.RUSAGE_SELF), self_counters()
    if not ba:
        print("no round finished", file=sys.stderr)
        return 5
    elapsed = done - first_done
    print(
        json.dumps(
            {
                "cell": "llc", "cpus_allowed": allowed, "rounds": len(ba), "elapsed_s": elapsed, "rounds_per_s": len(ba) / elapsed,
                "ba": statistics.median(ba), "aa": statistics.median(aa), "aa_p10": quantile(aa, 0.1), "aa_p90": quantile(aa, 0.9),
                "a_ns": statistics.median(ta), "b_ns": statistics.median(tb), "t_start": wall0, "t_end": wall1,
                "utime_s": usage1.ru_utime - usage0.ru_utime, "stime_s": usage1.ru_stime - usage0.ru_stime, "maxrss_kb": usage1.ru_maxrss,
                "minflt": usage1.ru_minflt - usage0.ru_minflt, "majflt": usage1.ru_majflt - usage0.ru_majflt,
                "nvcsw": usage1.ru_nvcsw - usage0.ru_nvcsw, "nivcsw": usage1.ru_nivcsw - usage0.ru_nivcsw,
                "run_delay_ns": counters1[0] - counters0[0], "read_bytes": counters1[1] - counters0[1], "write_bytes": counters1[2] - counters0[2],
                "cpus_seen": ",".join(str(c) for c in sorted(seen)), "cpu_moves": int(moves), "partial": STOP,
            },
            separators=(",", ":"),
        ),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
