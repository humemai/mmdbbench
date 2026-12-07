#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# The minimal reproduction of candidate 1 (stale index entries after background index compaction), 5 runs per JDK with a small index page, 2 runs per JDK with all-default settings. Results: out/repro-min2.log
S=$(cd "$(dirname "$0")" && pwd); cd "$S"
{ for j in 25 21; do ./repro-loop.sh repro/StaleKeyEntryMin2.java $j m2s$j 5 10 1 16384 0 50000; ./repro-loop.sh repro/StaleKeyEntryMin2.java $j m2d$j 2 90 4 0 0 100000 10; done; echo "MIN2 DONE"; } > out/repro-min2.log 2>&1
