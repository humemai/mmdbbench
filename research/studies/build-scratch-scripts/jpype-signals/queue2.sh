#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'ALL-DONE' $S/logs/term-run1.log; do sleep 5; done
$S/run_term_all.sh combined
export JAVA_HOME=~/wt-sigint-env/jdks/temurin21
ulimit -c 0
taskset -c 8-9 $S/venv-master/bin/python $S/termmatrix.py master none,dfl_before pysleep,javasleep SIGINT 5 $S/results/int-master-jdk21.jsonl
for b in master 1499 combined; do for jdk in 21 25; do $S/run_misc.sh $b $jdk; done; done
echo QUEUE2-DONE $(date -Is)
