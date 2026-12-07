#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'MISC-DONE master 25' $S/logs/queue2.log; do sleep 5; done
for b in combined 1499; do for jdk in 21 25; do $S/run_misc_lite.sh $b $jdk >> $S/logs/queue2.log 2>&1; done; done
echo QUEUE2-DONE $(date -Is) >> $S/logs/queue2.log
