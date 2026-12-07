#!/bin/bash
# usage: run_term.sh <build> <jdk>   (build = master|combined|optA|optB)   cores 8-9, one child at a time
set -u
b=$1; jdk=$2
S=$BUILD_SCRATCH/jpype-signals
export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
ulimit -c 0
out=$S/results/term-$b-jdk$jdk.jsonl
rm -f $out
py=$S/venv-$b/bin/python
taskset -c 8-9 $py $S/termmatrix.py $b none,before,after pysleep,javasleep,busy SIGTERM 10 $out
taskset -c 8-9 $py $S/termmatrix.py $b ign_before,ign_after pysleep SIGTERM 5 $out
out2=$S/results/int-$b-jdk$jdk.jsonl
rm -f $out2
taskset -c 8-9 $py $S/termmatrix.py $b none,dfl_before pysleep,javasleep SIGINT 5 $out2
echo DONE $b $jdk $(date -Is)
