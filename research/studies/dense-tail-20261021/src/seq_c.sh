#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# Sequence C: the page-cache budget sweep on the 1M databases (fp32 and INT8), the default budget at 4g and 24g heap, JFR of the pressure case, JFR text dumps.
. /src/seqlib.sh
for m in 400 640 1024; do
  step f32-pg$m f32 1 "-Dpasses=3 -Darcadedb.maxPageRAM=$m" -- DenseTail query /work/f32 /data/sift_test.npy f32-pg$m
done
for m in 64 400; do
  step int8-pg$m int8 1 "-Dpasses=3 -Darcadedb.maxPageRAM=$m" -- DenseTail query /work/int8 /data/sift_test.npy int8-pg$m
done
step f32-heap24 f32 1 "-Xmx24g -Dpasses=1" -- DenseTail query /work/f32 /data/sift_test.npy f32-heap24
step f32-pg256-jfr f32 1 "-Dpasses=1 -Darcadedb.maxPageRAM=256 -Djfr=$O/f32-pg256.jfr -Djfrpass=1" -- DenseTail query /work/f32 /data/sift_test.npy f32-pg256-jfr
for f in f32-reopen f32-pg256 build400k; do jfr print --events jdk.ExecutionSample --stack-depth 64 $O/$f.jfr > /work/$f.jfr.txt; done
jfr summary $O/f32-pg256.jfr > $O/f32-pg256.jfr.summary.txt
say finished-c; touch $O/done-c
