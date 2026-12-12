#!/usr/bin/env python3
"""score_outliers.py FILE [FILE ...]: every row of an ab-score.md verdict table whose median B/A is above 1.10 or below 0.90, whatever its role
(target, guard, control) and whatever its verdict (a WEAK verdict is a statement about interval width, not about size: memory
read-the-control-rows-weak-hides-a-big-ratio). Run: uv run --no-project python -I tools/score_outliers.py <ab-score.md>...
Reads the table that score.py writes (figure | role | PR | A | B | Z | B/A [CI] | pairs | A/A [CI] | verdict | note). Prints SLOWER rows first."""

import re
import sys


def rows(path):
    out = []
    for line in open(path):
        if not (line.startswith("| n_") or line.startswith("| j_")):
            continue
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(c) < 10:
            continue
        m = re.match(r"([0-9.]+)", c[6])
        if m:
            out.append((float(m.group(1)), c))
    return out


def main(paths):
    assert paths, "usage: score_outliers.py FILE [FILE ...]"
    for path in paths:
        table = rows(path)
        assert table, f"no verdict rows found in {path}: is it an ab-score.md?"
        slow = sorted((r, c) for r, c in table if r > 1.10)[::-1]
        fast = sorted((r, c) for r, c in table if r < 0.90)
        print(f"== {path}: {len(table)} rows, {len(slow)} above 1.10, {len(fast)} below 0.90")
        for r, c in slow:
            print(f"  ABOVE 1.10  {c[0]:36s} {c[1]:8s} B/A {c[6]:24s} {c[9]:11s} pairs {c[7]}")
        for r, c in fast:
            print(f"  BELOW 0.90  {c[0]:36s} {c[1]:8s} B/A {c[6]:24s} {c[9]:11s} pairs {c[7]}")


main(sys.argv[1:])
