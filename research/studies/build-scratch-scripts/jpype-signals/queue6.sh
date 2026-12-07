#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE5-DONE' $S/logs/queue5.log; do sleep 5; done
ulimit -c 0
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  KEEP_HS_ERR=$S/results/crash-optB-jdk$jdk taskset -c 8-9 $S/venv-optB/bin/python $S/termmatrix.py optB none javasleep SIGTERM 60 $S/results/hunt-optB-jdk$jdk.jsonl
done
echo QUEUE6-DONE $(date -Is)
