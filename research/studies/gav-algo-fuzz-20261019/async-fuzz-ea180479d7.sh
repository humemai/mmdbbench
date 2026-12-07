#!/usr/bin/env bash
# REMOVE WHEN: the ASYNCHRONOUS / removal view fuzz on main ea180479d7 (after #10212's merge-instead-of-rebuild and #10366's pinned snapshots) is read.
# GavAlgoFuzz seeds 200-299, 30 txs: ASYNCHRONOUS without and with removals, SYNCHRONOUS with removals; JDK 25, cores 8-9 (correctness only).
cd "$(dirname "$0")"; S=ea180479d7
CPUS=8-9 ./run.sh $S 25 ASYNCHRONOUS 200 299 30 0
mv out/$S-25-ASYNCHRONOUS-200-299.txt out/$S-25-ASYNCHRONOUS-200-299-rm0.txt
CPUS=8-9 ./run.sh $S 25 ASYNCHRONOUS 200 299 30 1
mv out/$S-25-ASYNCHRONOUS-200-299.txt out/$S-25-ASYNCHRONOUS-200-299-rm1.txt
CPUS=8-9 ./run.sh $S 25 SYNCHRONOUS 200 299 30 1
mv out/$S-25-SYNCHRONOUS-200-299.txt out/$S-25-SYNCHRONOUS-200-299-rm1.txt
echo ASYNC-FUZZ-DONE
