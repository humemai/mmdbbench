#!/usr/bin/env bash
# matrix.sh LIB JDK OUTFILE: the VecHunt matrix, sequential
L=$1; J=$2; O=$3; cd "$(dirname "$0")"; : > "$O"
run() { echo "=== $*" >> "$O"; timeout 1800 ./run.sh src/VecHunt.java $L $J "$@" >> "$O" 2>&1; }
for s in COSINE EUCLIDEAN DOT_PRODUCT; do
  for d in 8 64 128; do for n in 2000 20000; do run $s $d $n 100 mut=true; done; done
  run $s 64 50000 100 mut=true
  run $s 64 20000 100 mut=true before=true
  run $s 64 20000 100 mut=true buckets=4
done
for s in COSINE EUCLIDEAN DOT_PRODUCT; do for qz in INT8 BINARY; do run $s 64 20000 100 mut=true quant=$qz; done; done
echo "=== DONE" >> "$O"
