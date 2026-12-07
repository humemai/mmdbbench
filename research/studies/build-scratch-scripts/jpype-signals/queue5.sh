#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE4-DONE' $S/logs/queue4.log; do sleep 5; done
ulimit -c 0
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  JP_INTERRUPT=1 taskset -c 8-9 $S/venv-master/bin/python $S/termmatrix.py control-interrupt-true none,after pysleep,javasleep,busy SIGTERM 10 $S/results/ctl-master-jdk$jdk.jsonl
done
echo QUEUE5-DONE $(date -Is)
