#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'FINAL-DONE' $S/logs/queue_final.log; do sleep 5; done
for jdk in 21 25; do
  $S/run_stale2.sh proto2 $jdk javaloop 500
  $S/run_stale2.sh proto2 $jdk pyloop 500
done
for jdk in 21 25; do $S/run_suites.sh proto2 $S/wt-proto2 $jdk; done
echo P2-DONE $(date -Is)
