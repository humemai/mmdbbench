#!/usr/bin/env bash
O=$BUILD_SCRATCH/integ; QB=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh
export BENCH_HOST=laptop BENCH_DATA=~/bench-data BENCH_CPUSET=8-11
until grep -q ALL-DONE $O/progress2.txt 2>/dev/null; do sleep 20; done
cd $BUILD_SCRATCH/wt-cratedb/benchmarks/experiments
for t in $(seq 1 90); do
  NEED_GB=8 bash $QB python3 -u runner.py --lanes l1tpc --backends duckdb --scale tpch1 --workloads olap --reps 1 --mem 6g --timeout 1500 --results-file smoke-duckdb-tpch1.jsonl > $O/duck-tpch1.log 2>&1; rc=$?
  grep -q "another runner already holds" $O/duck-tpch1.log && { sleep 30; continue; }; break
done
echo "$(date +%T) duck-tpch1 rc=$rc" >> $O/progress3.txt; echo ALL-DONE >> $O/progress3.txt
