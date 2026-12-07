#!/usr/bin/env bash
# REMOVE WHEN: see GavOverlayCost.java. Waits for the merge verifications, then 2 runs of each cell, cores 6-7, nothing else timed.
H=$(cd "$(dirname "$0")" && pwd)
until grep -q VERIFY-MERGES-DONE "$H/../verify-merges-20261020.log"; do sleep 20; done
for rep in 1 2; do for S in a759246daa 00b5c25608; do for M in ASYNCHRONOUS SYNCHRONOUS; do for K in 1 1000; do "$H/run.sh" $S $M $K 6-7; done; done; done; done
echo MATRIX-DONE
