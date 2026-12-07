#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE4-DONE' $S/logs/queue4.log; do sleep 5; done
ulimit -c 0
for jdk in 21 25; do
  $S/run_stale2.sh master $jdk javaloop 500
  $S/run_stale2.sh combined $jdk javaloop 500
  $S/run_stale2.sh proto $jdk pyloop 500
  $S/run_stale2.sh proto $jdk javaloop 500
  $S/run_stale2.sh 1499 $jdk javaloop 500
  $S/run_stale2.sh 1499 $jdk pyloop 40
done
for jdk in 21 25; do
  f=$S/results/race-master-jdk$jdk.txt
  echo "# SignalInterruptRaceTest (file from signals-combined) against the master build, JDK $jdk, 10 runs" > $f
  for i in 1 2 3 4 5 6 7 8 9 10; do
    $S/rt.sh master $S/wt-combined $jdk jpypetest/test_signals.py -k SignalInterruptRaceTest 2>&1 | tail -1 >> $f
  done
done
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  f=$S/results/excnoraise-master-jdk$jdk.txt
  : > $f
  for i in 1 2 3; do taskset -c 8-9 timeout 60 $S/venv-master/bin/python $S/repro_exc.py 15 noraise >> $f 2>&1; echo " rc=$?" >> $f; done
done
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  KEEP_HS_ERR=$S/results/crash-optB-jdk$jdk taskset -c 8-9 $S/venv-optB/bin/python $S/termmatrix.py optB none javasleep SIGTERM 60 $S/results/hunt-optB-jdk$jdk.jsonl
done
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  JP_INTERRUPT=1 taskset -c 8-9 $S/venv-master/bin/python $S/termmatrix.py control-interrupt-true none,after pysleep,javasleep,busy SIGTERM 10 $S/results/ctl-master-jdk$jdk.jsonl
done
echo FINAL-DONE $(date -Is)
