#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# Sequence D: eviction counters under page-cache pressure (1M fp32, budget 640 MB ~ the mini 10M ratio 6144 MB / 7230 MB data) and the freePageRAM control (default 50).
. /src/seqlib.sh
for r in 1 2; do
  for f in 50 10 2; do
    step d-pg640-free$f-r$r f32 1 "-Dpasses=3 -Darcadedb.maxPageRAM=640 -Darcadedb.freePageRAM=$f" -- DenseTail query /work/f32 /data/sift_test.npy d-pg640-free$f-r$r
  done
done
step d-pg1024 f32 1 "-Dpasses=3 -Darcadedb.maxPageRAM=1024" -- DenseTail query /work/f32 /data/sift_test.npy d-pg1024
say finished-d; touch $O/done-d
