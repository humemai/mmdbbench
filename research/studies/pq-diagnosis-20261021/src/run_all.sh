#!/bin/bash
# REMOVE WHEN: the PQ diagnosis (pq-diagnosis-20261021) is written up upstream or dropped.
D=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/pq-diagnosis-20261021
W=$BUILD_SCRATCH/pq-diag-work
run() { # name quant m trainLimit
  echo "== $1 $(date +%T) $(free -m | awk '/Mem/{print $7}') MB available" >> $D/out/run_all.log
  rm -rf $W/run_$1; cp -r $W/base_default $W/run_$1
  $D/src/run_in_docker.sh pqdiag-$1 ArcadeRun /work/run_$1 $1 $2 $3 $4 /data/sift_train.npy /data/sift_test.npy /data/sift_neighbors.npy /out/arcade.jsonl > $D/out/arcade_$1.log 2>&1
  rm -rf $W/run_$1
}
run none NONE 0 0
run int8 INT8 0 0
run pq32 PRODUCT 32 128000
run pq16 PRODUCT 16 128000
run pq64 PRODUCT 64 128000
run pq32_tl500k PRODUCT 32 500000
echo finished >> $D/out/run_all.log; touch $D/out/run_all.done
