#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
ulimit -c 0
for jdk in 21 25; do
  export JAVA_HOME=~/wt-sigint-env/jdks/temurin$jdk
  KEEP_HS_ERR=$S/results/crash-optA-jdk$jdk taskset -c 8-9 $S/venv-optA/bin/python $S/termmatrix.py optA none javasleep SIGTERM 60 $S/results/hunt-optA-jdk$jdk.jsonl
  JP_INTERRUPT=1 KEEP_HS_ERR=$S/results/crash-master-intTrue-jdk$jdk taskset -c 8-9 $S/venv-master/bin/python $S/termmatrix.py master-interrupt-true none javasleep SIGTERM 60 $S/results/hunt-master-intTrue-jdk$jdk.jsonl
done
echo HUNT-DONE $(date -Is) >> $S/logs/term-run1.log
$S/run_term.sh optA 25 >> $S/logs/term-run1.log
$S/run_term.sh optB 21 >> $S/logs/term-run1.log
$S/run_term.sh optB 25 >> $S/logs/term-run1.log
echo ALL-DONE optA25 optB $(date -Is) >> $S/logs/term-run1.log
