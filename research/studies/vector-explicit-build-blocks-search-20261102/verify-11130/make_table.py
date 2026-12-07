#!/usr/bin/env python3
"""make_table.py OUT_FILE... (2026-11-03): the #11130 verification table from the issue repro's outputs
(~/build-scratch/vebbs-issue/verify-<sha10>.out, one result line per JDK, written by ../issue/run.sh).
Prints one markdown row per (commit, JDK): searches completed during the rebuild, rebuild seconds, how long a search was
still waiting when the rebuild returned, longest completed search. Numbers are copied from the lines, never retyped."""
import re
import sys

LINE = re.compile(r"engine \S+ ([0-9a-f]{40}), java (\S+): (\d+) searches completed during a ([\d.]+) s rebuild; "
                  r"a search was waiting for ([\d.]+) s of it when it returned; longest completed search ([\d.]+) s")


def main(paths):
    print("| commit | JDK | searches completed during the rebuild | rebuild | a search still waiting at its end | longest completed search |")
    print("|---|---|---|---|---|---|")
    n = 0
    for p in paths:
        for line in open(p):
            m = LINE.search(line)
            if m:
                sha, java, done, build, waiting, longest = m.groups()
                print(f"| `{sha[:10]}` | {java} | {int(done):,} | {build} s | {waiting} s | {longest} s |")
                n += 1
    if n == 0:
        print("make_table: no result line found", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
