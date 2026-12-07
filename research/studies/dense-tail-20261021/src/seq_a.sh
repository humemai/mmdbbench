#!/bin/bash
# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# Sequence A (one container, one hold of the heavy lock): reopen controls on the 1M f32 database, raw jvector build, build profile.
. /src/seqlib.sh
Qa() { echo DenseTail query /work/f32 /data/sift_test.npy $1; }
step f32-reopen f32 1 "-Dpasses=3" -- DenseTail query /work/f32 /data/sift_test.npy f32-reopen
step f32-reopen-jfr f32 1 "-Dpasses=2 -Djfr=$O/f32-reopen.jfr -Djfrpass=1" -- DenseTail query /work/f32 /data/sift_test.npy f32-reopen-jfr
step f32-pretouch f32 1 "-Dpasses=3 -Dwarm=pretouch" -- DenseTail query /work/f32 /data/sift_test.npy f32-pretouch
step f32-warmup f32 1 "-Dpasses=3 -Dwarm=warmUp" -- DenseTail query /work/f32 /data/sift_test.npy f32-warmup
step f32-nocache f32 1 "-Dpasses=3 -Darcadedb.vectorIndex.searchCacheSize=-1" -- DenseTail query /work/f32 /data/sift_test.npy f32-nocache
step f32-oshot f32 0 "-Dpasses=3" -- DenseTail query /work/f32 /data/sift_test.npy f32-oshot
step f32-pg64 f32 1 "-Dpasses=3 -Darcadedb.maxPageRAM=64" -- DenseTail query /work/f32 /data/sift_test.npy f32-pg64
step f32-pg256 f32 1 "-Dpasses=3 -Darcadedb.maxPageRAM=256" -- DenseTail query /work/f32 /data/sift_test.npy f32-pg256
step jv1m f32 0 "" -- JvBuild /data/sift_train.npy 1000000 3 jv1m
step buildjfr400k b400k 0 "-Dpasses=0 -Djfr=$O/build400k.jfr -Djfrpass=0" -- DenseTail build /work/b400k /data/sift_train.npy 400000 NONE false buildjfr400k
step jv400k f32 0 "" -- JvBuild /data/sift_train.npy 400000 3 jv400k
say finished-a; touch $O/done-a
