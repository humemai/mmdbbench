#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'NEW3-DONE' $S/logs/queue_new3.log; do sleep 5; done
ulimit -c 0
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  f=$S/results/excnosignal-master-jdk$jdk.txt
  : > $f
  for i in 1 2; do taskset -c 8-9 timeout 60 $S/venv-master/bin/python $S/repro_exc.py 15 nosignal >> $f 2>&1; echo " rc=$?" >> $f; done
done
echo NEW4-DONE $(date -Is)
