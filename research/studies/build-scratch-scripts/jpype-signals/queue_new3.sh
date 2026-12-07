#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'NEW2-DONE' $S/logs/queue_new2.log; do sleep 5; done
for jdk in 21 25; do $S/run_suites.sh proto2 $S/wt-proto2 $jdk; done
echo NEW3-DONE $(date -Is)
