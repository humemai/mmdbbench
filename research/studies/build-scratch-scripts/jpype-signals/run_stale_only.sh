#!/bin/bash
b=$1; jdk=$2
S=$BUILD_SCRATCH/jpype-signals
export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
ulimit -c 0
py=$S/venv-$b/bin/python
R=$S/results
tag=$b-jdk$jdk
n=500; [ $b = master ] && n=100
: > $R/stale-$tag.txt
for load in idle loaded; do
  pids=""
  if [ $load = loaded ]; then
    taskset -c 8-9 $py -c "while 1: pass" & pids="$pids $!"
    taskset -c 8-9 $py -c "while 1: pass" & pids="$pids $!"
  fi
  for i in 1 2 3 4 5 6; do
    printf '%s run%s: ' $load $i >> $R/stale-$tag.txt
    taskset -c 8-9 timeout 200 $py $S/repro_stale.py $n >> $R/stale-$tag.txt 2>&1
    echo " rc=$?" >> $R/stale-$tag.txt
  done
  for p in $pids; do kill $p; done
  wait 2>/dev/null
done
echo STALE-DONE $b $jdk
