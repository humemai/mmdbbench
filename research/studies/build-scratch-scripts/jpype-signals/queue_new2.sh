#!/bin/bash
S=$BUILD_SCRATCH/jpype-signals
until grep -q 'NEW-DONE' $S/logs/queue_new.log; do sleep 5; done
for jdk in 21 25; do
  f=$S/results/staletest300-jdk$jdk.txt
  echo "# SignalStaleInterruptTest, 300 trials (file from signals-proto2 66186b1e), JDK $jdk, 5 runs each" > $f
  for b in master 1499 combined proto2; do
    for i in 1 2 3 4 5; do
      printf '%s run%s: ' $b $i >> $f
      $S/rt.sh $b $S/wt-proto2 $jdk jpypetest/test_signals.py -k SignalStaleInterruptTest 2>&1 | tail -1 >> $f
    done
  done
done
echo NEW2-DONE $(date -Is)
