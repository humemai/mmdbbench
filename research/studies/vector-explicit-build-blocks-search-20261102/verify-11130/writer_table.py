#!/usr/bin/env python3
"""writer_table.py SHA10... (2026-11-03): the writer-variant rows of the #11130 verification, from the study's own output
(~/build-scratch/vector-explicit-build-blocks-search-20261102/<sha10>-sql-default-r0/jdk{21,25}.txt, ExplicitBuildBlocksSearch
with a concurrent writer, SQL search, SKIP_ASYNC=1). Numbers are copied from the CHECK lines, never retyped."""
import os
import re
import sys

D = os.path.expanduser("~/build-scratch/vector-explicit-build-blocks-search-20261102")
ENG = re.compile(r"RESULT engine .* ([0-9a-f]{40}) java (\S+)")
SRCH = re.compile(r"CHECK (ok|FAIL) search_progresses_during_explicit_build: (\d+) searches completed during a ([\d.]+) s build, longest search ([\d.]+) s")
INS = re.compile(r"CHECK (ok|FAIL) insert_progresses_during_explicit_build: (\d+) inserts completed during a ([\d.]+) s build")


def main(shas):
    print("| commit | JDK | searches completed during the build | build | longest search | inserts during the build |")
    print("|---|---|---|---|---|---|")
    n = 0
    for s in shas:
        for jdk in ("21", "25"):
            p = os.path.join(D, f"{s}-sql-default-r0", f"jdk{jdk}.txt")
            t = open(p, errors="replace").read()
            e, a, b = ENG.search(t), SRCH.search(t), INS.search(t)
            if not (e and a and b):
                print(f"writer_table: missing a line in {p}", file=sys.stderr)
                return 1
            print(f"| `{e.group(1)[:10]}` | {e.group(2)} | {int(a.group(2)):,} | {a.group(3)} s | {a.group(4)} s | {int(b.group(2)):,} |")
            n += 1
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
