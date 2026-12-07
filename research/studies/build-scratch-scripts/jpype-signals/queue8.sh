#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'QUEUE7-DONE' $S/logs/queue7.log; do sleep 5; done
for jdk in 21 25; do
  f=$S/results/race-master-jdk$jdk.txt
  echo "# SignalInterruptRaceTest (file from signals-combined) against the master build, JDK $jdk, 10 runs" > $f
  for i in 1 2 3 4 5 6 7 8 9 10; do
    $S/rt.sh master $S/wt-combined $jdk jpypetest/test_signals.py -k SignalInterruptRaceTest 2>&1 | tail -1 >> $f
  done
done
echo QUEUE8-DONE $(date -Is)
