#!/usr/bin/env bash
# REMOVE WHEN: the self-loop-weighted view fuzz on ea180479d7 (2026-10-20, shapes of #10369/#10376) is read.
cd "$(dirname "$0")"; S=ea180479d7
JX=-Dselfloops=0.3 CPUS=8-9 ./run.sh $S 25 SYNCHRONOUS 300 399 30 1; mv out/$S-25-SYNCHRONOUS-300-399.txt out/$S-25-SYNCHRONOUS-300-399-self.txt
JX=-Dselfloops=0.3 CPUS=8-9 ./run.sh $S 25 ASYNCHRONOUS 300 399 30 1; mv out/$S-25-ASYNCHRONOUS-300-399.txt out/$S-25-ASYNCHRONOUS-300-399-self.txt
echo SELF-FUZZ-DONE
