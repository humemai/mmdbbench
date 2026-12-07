#!/usr/bin/env bash
# the inner chain, run once inside quiet_build; runner lock retried per step
cd ~/build-scratch/wt-redis2/benchmarks/experiments || exit 1
source ./campaign_env.sh
export BENCH_HOST=laptop BENCH_DATA=$HOME/bench-data BENCH_CPUSET=8-15
step() { # LOG ENV... -- runner args
  log=$1; shift; envs=(); while [ "$1" != "--" ]; do envs+=("$1"); shift; done; shift
  for i in $(seq 1 300); do
    env "${envs[@]}" python3 -u runner.py "$@" --reps 1 --tier paper --workers 1 --results-file runs_smoke_redis2.jsonl > "$log" 2>&1
    grep -q 'another runner already holds' "$log" && { sleep 20; continue; }
    break
  done
  echo "STEP-DONE $log" >> ~/build-scratch/redis-docs/chain.status
}
D=~/build-scratch/redis-docs
step $D/c1.log BENCH_TPC_SF=0.01 -- --lanes l1tpc --backends redis_tpc,sqlite,mongodb --scale tpch1 --workloads oltp
step $D/c2.log BENCH_TPC_SF=0.01 -- --lanes l1tpc --backends redis_tpc --scale tpch1 --workloads oltp --durability strict
step $D/c3.log BENCH_TS_LIMIT=500000 BENCH_QITER=5 -- --lanes l4 --backends redis_ts,duckdb,mongodb,timescaledb --scale ts100
step $D/c4.log BENCH_TS_LIMIT=500000 BENCH_QITER=5 -- --lanes l4 --backends redis_ts --scale ts100 --durability strict
step $D/c5.log BENCH_TPC_SF=0.1 BENCH_OLAP_ITER=3 -- --lanes l1tpc --backends redis_tpc --scale tpch1 --workloads olap
echo CHAIN-DONE >> ~/build-scratch/redis-docs/chain.status
