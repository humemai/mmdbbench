#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
ulimit -c 0
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  py=$S/venv-1499/bin/python
  : > $S/results/exc-1499-jdk$jdk.txt
  for i in 1 2; do taskset -c 8-9 timeout 60 $py $S/repro_exc.py 15 >> $S/results/exc-1499-jdk$jdk.txt 2>&1; echo " rc=$?" >> $S/results/exc-1499-jdk$jdk.txt; done
  : > $S/results/blocking-1499-jdk$jdk.txt
  for kind in sleep wait park queuetake; do taskset -c 8-9 timeout 300 $py $S/repro_blocking.py $kind 20 >> $S/results/blocking-1499-jdk$jdk.txt 2>&1; done
done
echo QUEUE2-DONE $(date -Is) >> $S/logs/queue2.log
