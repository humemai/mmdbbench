#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE3-DONE' $S/logs/queue3.log; do sleep 5; done
ulimit -c 0
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  for b in combined optA optB; do
    taskset -c 8-9 $S/venv-$b/bin/python $S/termmatrix.py $b none,before gilhold SIGTERM 5 $S/results/gil-$b-jdk$jdk.jsonl
  done
done
echo QUEUE4-DONE $(date -Is)
