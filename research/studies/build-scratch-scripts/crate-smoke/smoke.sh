#!/usr/bin/env bash
set -u
export BENCH_HOST=laptop BENCH_DATA=~/bench-data BENCH_CPUSET=8-11 BENCH_OLAP_ITER=5 BENCH_TPC_SF=0.01
OUT=$BUILD_SCRATCH/crate-smoke/out
cd $BUILD_SCRATCH/wt-cratedb/benchmarks/experiments || exit 1
cell() { # lane backend scale extra...
  local lane=$1 be=$2 scale=$3; shift 3
  echo "$(date +%T) $lane $be $scale $* START" >> $OUT/progress.txt
  while :; do
    python3 -u runner.py --lanes "$lane" --backends "$be" --scale "$scale" --reps 1 --mem 6g --timeout 1500 --results-file "smoke-$be.jsonl" "$@" > "$OUT/$be-$lane-$scale.log" 2>&1
    rc=$?; grep -q "another runner already holds" "$OUT/$be-$lane-$scale.log" || break; sleep 5
  done
  echo "$(date +%T) $lane $be $scale rc=$rc" >> $OUT/progress.txt
}
cell l3d cratedb_dense micro
cell l1tpc cratedb_tpc tpch1 --workloads olap
cell l4 cratedb_ts ts100
echo ALL-DONE >> $OUT/progress.txt
