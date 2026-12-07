#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE6-DONE' $S/logs/queue6.log; do sleep 5; done
$S/run_stale_only.sh master 21
$S/run_stale_only.sh master 25
echo QUEUE7-DONE $(date -Is)
