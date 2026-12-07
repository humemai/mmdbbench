#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE2-DONE' $S/logs/queue2.log; do sleep 5; done
for jdk in 21 25; do
  $S/run_suites.sh master $S/wt-master $jdk
  $S/run_suites.sh combined $S/wt-combined $jdk
  $S/run_suites.sh optA $S/wt-optA $jdk
  $S/run_suites.sh optB $S/wt-optB $jdk
done
echo QUEUE3-DONE $(date -Is)
