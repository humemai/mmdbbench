#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# Sequence B: storeVectorsInGraph=true and INT8 at 1M (build + same-JVM passes, then reopen).
. /src/seqlib.sh
step sig f32 0 "-Dpasses=3" -- DenseTail build /work/sig /data/sift_train.npy 1000000 NONE true sig /data/sift_test.npy
step sig-reopen sig 1 "-Dpasses=3" -- DenseTail query /work/sig /data/sift_test.npy sig-reopen
step int8 f32 0 "-Dpasses=3" -- DenseTail build /work/int8 /data/sift_train.npy 1000000 INT8 false int8 /data/sift_test.npy
step int8-reopen int8 1 "-Dpasses=3" -- DenseTail query /work/int8 /data/sift_test.npy int8-reopen
say finished-b; touch $O/done-b
