#!/usr/bin/env bash
# REMOVE WHEN: the stale NOTUNIQUE index issue is fixed and verified.
# issue-runs.sh: the runs quoted in the upstream issue (out/iss-*.txt), one after another on cores 10-11.
cd "$(dirname "$0")"
for sha in 8bebc13f6b e5040d0339; do for j in 25 21; do
  LIB=$HOME/build-scratch/jars-$sha/arcadedb-lib ./run-repro.sh repro/StaleKeyEntryMin2.java $j iss-tuned-$sha-$j 10 1 16384 0 50000 2
done; done
for j in 25 21; do
  ./run-repro.sh repro/StaleKeyEntryMin2.java $j iss-off-8bebc13f6b-$j 10 1 16384 0 50000 0
  ./run-repro.sh repro/StaleKeyEntryMin2.java $j iss-default-8bebc13f6b-$j 90 4 0 0 100000 10
done
echo ISSUE-RUNS-DONE
