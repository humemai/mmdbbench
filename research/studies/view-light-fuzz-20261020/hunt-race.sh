#!/usr/bin/env bash
# REMOVE WHEN: see GavLightFuzz.java. Loops the batch-2 SYNCHRONOUS mix (seeds 151-650, -Dreport=1 -Dnomin=1) on cores 10-11 to catch the
# intermittent SYNCHRONOUS divergence with its details; run under timeout so it stops before the 01:00 timed chain. out/...-race-<i>.txt
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; i=0
while :; do i=$((i+1)); JX="-Dunidir=W -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.3 -Dintx=1 -Dreport=1 -Dnomin=1" TAG=race-$i CPUS=10-11 ./run.sh 58e00054b1 25 SYNCHRONOUS 151 650 25 1 > /dev/null 2>&1
  echo "$(date +%H:%M) round $i: $(grep -c 'RESULT FOUND' out/58e00054b1-25-SYNCHRONOUS-151-650-race-$i.txt) found"; done
