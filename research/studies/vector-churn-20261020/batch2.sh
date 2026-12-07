#!/usr/bin/env bash
# REMOVE WHEN: see VecRecall.java. Narrowing runs (N, dim, buckets, tx size) on cores 2-5.
cd "$(dirname "$0")"; S=03635fd1fb
for d in 32 64 128; do ./runv.sh $S 20000 $d bulk 16 64 1 1000; done
./runv.sh $S 20000 64 bulk 32 64 1 1000
for d in 32 128; do ./runv.sh $S 100000 $d bulk 16 64 1 1000; done
./runv.sh $S 100000 64 bulk 16 64 8 1000
./runv.sh $S 100000 64 bulk 16 64 1 100000
./runv.sh $S 20000 64 rebuildcmd 16 64 1 1000
for nd in "20000 32" "20000 128" "100000 32" "100000 128" "20000 64"; do set -- $nd; nice -n 10 taskset -c 2-5 uv run --no-project --with hnswlib --with numpy python vrecall_hnsw.py ~/build-scratch/vrecall-data $1 $2 > out/vr-hnswlib-$1-$2.txt 2>&1; done
echo ALLDONE > out/batch2.done
