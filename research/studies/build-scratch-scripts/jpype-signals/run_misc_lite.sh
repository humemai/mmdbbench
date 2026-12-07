#!/bin/bash
# usage: run_misc_lite.sh <build> <jdk>   reduced misc repros (stale 3+3 runs, exc 2x15 s, 4 blocking kinds)
set -u
b=$1; jdk=$2
S=$BUILD_SCRATCH/jpype-signals
export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
ulimit -c 0
py=$S/venv-$b/bin/python
R=$S/results
tag=$b-jdk$jdk
: > $R/stale-$tag.txt
for load in idle loaded; do
  pids=""
  if [ $load = loaded ]; then
    taskset -c 8-9 $py -c "while 1: pass" & pids="$pids $!"
    taskset -c 8-9 $py -c "while 1: pass" & pids="$pids $!"
  fi
  for i in 1 2 3; do
    printf '%s run%s: ' $load $i >> $R/stale-$tag.txt
    taskset -c 8-9 timeout 200 $py $S/repro_stale.py 500 >> $R/stale-$tag.txt 2>&1
    echo " rc=$?" >> $R/stale-$tag.txt
  done
  for p in $pids; do kill $p; done
  wait 2>/dev/null
done
: > $R/exc-$tag.txt
for i in 1 2; do
  taskset -c 8-9 timeout 60 $py $S/repro_exc.py 15 >> $R/exc-$tag.txt 2>&1
  echo " rc=$?" >> $R/exc-$tag.txt
done
: > $R/blocking-$tag.txt
for kind in sleep wait park queuetake; do
  taskset -c 8-9 timeout 300 $py $S/repro_blocking.py $kind 20 >> $R/blocking-$tag.txt 2>&1
done
echo MISC-DONE $b $jdk $(date -Is)
