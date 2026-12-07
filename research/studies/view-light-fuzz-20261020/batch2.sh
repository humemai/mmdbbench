#!/usr/bin/env bash
# REMOVE WHEN: see GavLightFuzz.java. Batch 2 (2026-10-20 evening): main 58e00054b1, seeds 151-650, the batch-1 mixes plus self-loops 0.3,
# cores 10-11 and 12-13; killed at 00:30 KST at the latest so the 01:00 timed night chain runs on a quiet machine. Correctness only.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"
J1="-Dunidir=W -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.3 -Dintx=1"; J2="-Dunidir=KLW -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.1 -Dintx=1"
( JX="$J1" TAG=uW-b2 CPUS=10-11 ./run.sh 58e00054b1 25 SYNCHRONOUS 151 650 25 1 | sed "s/^/uW SYNC: /" ) &
( JX="$J2" TAG=uKLW-b2 CPUS=12-13 ./run.sh 58e00054b1 25 ASYNCHRONOUS 151 650 25 1 | sed "s/^/uKLW ASYNC: /" ) &
wait; echo BATCH2-DONE
