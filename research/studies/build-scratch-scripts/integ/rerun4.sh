#!/usr/bin/env bash
O=$BUILD_SCRATCH/integ; QB=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export BENCH_HOST=laptop BENCH_DATA=~/bench-data BENCH_CPUSET=12-15 BENCH_SPARSE_SOURCE=bigann BENCH_SPARSE_DATA=/data/bigann
until grep -q ALL-DONE $O/progress3.txt 2>/dev/null; do sleep 20; done
for t in $(seq 1 90); do
  NEED_GB=8 bash $QB python3 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/sdd-smoke/wrap.py $BUILD_SCRATCH/merge-482/benchmarks/experiments -nmq --lanes l3s --backends qdrant_sparse,qdrant_sparse_uint8 --scale tiny --reps 1 --results-file nmq-l3s-client.jsonl > $O/nmq-l3s-client.log 2>&1; rc=$?
  grep -q "another runner already holds" $O/nmq-l3s-client.log && { sleep 30; continue; }; break
done
echo "$(date +%T) nmq-client rc=$rc" >> $O/progress4.txt; echo ALL-DONE >> $O/progress4.txt
