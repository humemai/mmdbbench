#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE8-DONE' $S/logs/queue8.log; do sleep 5; done
ulimit -c 0
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  f=$S/results/excnoraise-master-jdk$jdk.txt
  : > $f
  for i in 1 2 3; do taskset -c 8-9 timeout 60 $S/venv-master/bin/python $S/repro_exc.py 15 noraise >> $f 2>&1; echo " rc=$?" >> $f; done
done
echo QUEUE9-DONE $(date -Is)
