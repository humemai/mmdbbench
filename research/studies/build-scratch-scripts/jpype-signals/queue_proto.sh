#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'FINAL-DONE' $S/logs/queue_final.log; do sleep 5; done
for jdk in 21 25; do $S/run_suites.sh proto $S/wt-proto $jdk; done
echo PROTO-DONE $(date -Is)
