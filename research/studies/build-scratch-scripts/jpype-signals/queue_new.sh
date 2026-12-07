#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
ulimit -c 0
# 1. the new unit test against four builds
for jdk in 21 25; do
  f=$S/results/staletest-jdk$jdk.txt
  echo "# SignalStaleInterruptTest (file from signals-proto2 fe9fa90c) against four builds, JDK $jdk, 3 runs each" > $f
  for b in master 1499 combined proto2; do
    for i in 1 2 3; do
      printf '%s run%s: ' $b $i >> $f
      $S/rt.sh $b $S/wt-proto2 $jdk jpypetest/test_signals.py -k SignalStaleInterruptTest 2>&1 | tail -1 >> $f
    done
  done
done
# 2. the stale loops on the step 2 prototype
for jdk in 21 25; do
  $S/run_stale2.sh proto2 $jdk javaloop 500
  $S/run_stale2.sh proto2 $jdk pyloop 500
done
# 3. JDK 25 baselines for the javaloop pattern
$S/run_stale2.sh master 25 javaloop 500
$S/run_stale2.sh combined 25 javaloop 500
$S/run_stale2.sh 1499 25 javaloop 500
# 4. suites for the prototype
for jdk in 21 25; do $S/run_suites.sh proto2 $S/wt-proto2 $jdk; done
# 5. race test against master, noraise control, interrupt=True control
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
  JP_INTERRUPT=1 taskset -c 8-9 $S/venv-master/bin/python $S/termmatrix.py control-interrupt-true none,after pysleep,javasleep,busy SIGTERM 10 $S/results/ctl-master-jdk$jdk.jsonl
done
echo NEW-DONE $(date -Is)
