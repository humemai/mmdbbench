#!/usr/bin/env python3
"""lane_runner.py: starts the frozen tree's runner.main(). Named so that its command line still contains `runner.py` (runner.owner_is_alive reads it).

Only one thing is different from `python3 runner.py`: a tree older than humemai/mmdbbench#184 (PR 185) cannot read a lane cpuset that is a list
(`BENCH_CPUSET=4,6` is compare2), so split_cpuset is replaced by the same code as the PR, and only when the tree's own raises ValueError on a list.
Once the kit is built from a commit that has the PR this file does nothing but call main(). The first line it prints says which case it was.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo", "experiments"))
import runner  # noqa: E402


def _numbers(cpuset):
    cpus = set()
    for part in str(cpuset).split(","):
        part = part.strip()
        if part:
            a, _, b = part.partition("-")
            cpus.update(range(int(a), int(b or a) + 1))
    return sorted(cpus)


def _text(cpus):
    parts, i = [], 0
    while i < len(cpus):
        j = i
        while j + 1 < len(cpus) and cpus[j + 1] == cpus[j] + 1:
            j += 1
        parts.append(str(cpus[i]) if i == j else f"{cpus[i]}-{cpus[j]}")
        i = j + 1
    return ",".join(parts)


def split_cpuset(cpuset, n):
    cpus = _numbers(cpuset)
    if n > len(cpus):
        raise ValueError(f"{n} workers > {len(cpus)} cpus in {cpuset}")
    size = len(cpus) // n
    one_range = "," not in str(cpuset) and "-" in str(cpuset)
    out = []
    for w in range(n):
        chunk = cpus[w * size:(w + 1) * size] if w < n - 1 else cpus[(n - 1) * size:]
        out.append(f"{chunk[0]}-{chunk[-1]}" if one_range else _text(chunk))
    return out


try:
    runner.split_cpuset("4,6", 1)
    print("[lane_runner] the tree reads a list cpuset: no shim", flush=True)
except ValueError:
    runner.split_cpuset = split_cpuset
    print("[lane_runner] the tree cannot read a list cpuset (humemai/mmdbbench#184): split_cpuset replaced by the PR's code", flush=True)

if __name__ == "__main__":
    sys.exit(runner.main())
