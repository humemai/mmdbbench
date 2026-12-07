#!/bin/bash
# usage: run_stale2.sh <build> <jdk> <mode pyloop|javaloop> <trials>   2 idle + 2 loaded runs
b=$1; jdk=$2; mode=$3; n=$4
S=$BUILD_SCRATCH/jpype-signals
export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
ulimit -c 0
py=$S/venv-$b/bin/python
f=$S/results/stale2-$mode-$b-jdk$jdk.txt
: > $f
for load in idle loaded; do
  pids=""
  if [ $load = loaded ]; then
    taskset -c 8-9 $py -c "while 1: pass" & pids="$pids $!"
    taskset -c 8-9 $py -c "while 1: pass" & pids="$pids $!"
  fi
  for i in 1 2; do
    printf '%s run%s: ' $load $i >> $f
    taskset -c 8-9 timeout 150 $py $S/repro_stale.py $n $mode >> $f 2>&1
    echo " rc=$?" >> $f
  done
  for p in $pids; do kill $p; done
  wait 2>/dev/null
done
echo STALE2-DONE $b $jdk $mode
