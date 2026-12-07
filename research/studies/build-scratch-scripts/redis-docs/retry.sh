#!/usr/bin/env bash
cd ~/build-scratch/redis-docs
for i in $(seq 1 200); do
  BENCH_DENSE_DATA=/data/dense1m NEED_GB=4 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/redis-docs/smoke.sh l3d redis_dense small --mem 8g > smoke5.log 2>&1
  if grep -q 'another runner already holds' smoke5.log; then sleep 30; continue; fi
  break
done
echo EXIT >> smoke5.log
