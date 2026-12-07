#!/usr/bin/env bash
O=$BUILD_SCRATCH/integ; QB=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export BENCH_HOST=laptop BENCH_DATA=~/bench-data BENCH_CPUSET=8-11 BENCH_SPARSE_SOURCE=bigann BENCH_SPARSE_DATA=/data/bigann
until grep -q ALL-DONE $O/progress.txt 2>/dev/null; do sleep 20; done
for tree in old new; do
  cd $BUILD_SCRATCH/pgsmoke/$tree/benchmarks/experiments
  for t in $(seq 1 90); do
    NEED_GB=8 bash $QB python3 -u runner.py --lanes l3s --backends pgvector_sparse --scale tiny --reps 1 --mem 6g --timeout 1500 --results-file smoke-l3s-pgvector_sparse.jsonl > $O/pgs-$tree.log 2>&1; rc=$?
    grep -q "another runner already holds" $O/pgs-$tree.log && { sleep 30; continue; }; break
  done
  echo "$(date +%T) pgs-$tree rc=$rc" >> $O/progress2.txt
done
echo ALL-DONE >> $O/progress2.txt
