#!/usr/bin/env bash
# REMOVE WHEN: see GavLightFuzz.java. Batch 1 (2026-10-20): main 58e00054b1 and the #10432 head d576456843, 150 seeds each, W half of the
# new edges, twins 0.4, self-loops 0.1, in-transaction model checks; unidirectional W (SYNC, ASYNC) and K+L+W (SYNC). Correctness only.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"
J1="-Dunidir=W -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.1 -Dintx=1"; J2="-Dunidir=KLW -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.1 -Dintx=1"
( for S in 58e00054b1 d576456843; do JX="$J1" TAG=uW CPUS=10-11 ./run.sh $S 25 SYNCHRONOUS 1 150 25 1 | sed "s/^/$S uW SYNC: /"; done ) &
( for S in 58e00054b1 d576456843; do JX="$J1" TAG=uW CPUS=12-13 ./run.sh $S 25 ASYNCHRONOUS 1 150 25 1 | sed "s/^/$S uW ASYNC: /";
    JX="$J2" TAG=uKLW CPUS=12-13 ./run.sh $S 25 SYNCHRONOUS 1 150 25 1 | sed "s/^/$S uKLW SYNC: /"; done ) &
wait; echo BATCH1-DONE
