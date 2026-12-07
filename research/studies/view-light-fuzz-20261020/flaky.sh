#!/usr/bin/env bash
# REMOVE WHEN: see GavLightFuzz.java. Repeats seeds 151-160 (the batch-2 SYNCHRONOUS mix) with -Dreport=1 to catch the intermittent divergence
# as it happens; cores 10-11; N rounds (default 6); out/...-flaky-<i>.txt.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; N=${N:-6}; S=${SHA:-58e00054b1}
for i in $(seq 1 $N); do JX="-Dunidir=W -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.3 -Dintx=1 -Dreport=1" TAG=flaky-$i CPUS=10-11 ./run.sh $S 25 SYNCHRONOUS 151 160 25 1 > /dev/null 2>&1
  echo "round $i: $(grep -c 'RESULT FOUND' out/$S-25-SYNCHRONOUS-151-160-flaky-$i.txt) found"; done; echo FLAKY-DONE
