#!/usr/bin/env bash
# REMOVE WHEN: the native-opt-ab-laptop study is finished. dry-real.sh (2026-10-31): dry.sh WITHOUT DRY_SHIPPED_ONLY: the same untimed toy dry run, but every arm loads
# ITS OWN image (img/<ARM>, needs img/READY), so a broken -O3 or x86-64-v3 build fails here and not in the timed run. Called by release-real.sh. Output in dry-real/.
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, each arm on its own image (img/<ARM>): proves every image loads and runs the workloads with CHECK ok and lib_ok=True, nothing about speed,
# toy shapes, output in dry/. First waits until nothing is busy on the timed cores 6,7 (quiet_build stops NEW timed runs; a run in flight must not overlap this job).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/opt-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry-real}
export WARM_N=${WARM_N:-100000} WARM_NV=${WARM_NV:-10000} WARM_NE=${WARM_NE:-50000} WARM_LOOK=${WARM_LOOK:-2000} WARM_STARTS=${WARM_STARTS:-200} WARM_PASSES=${WARM_PASSES:-3} WARM_WARMUPS=${WARM_WARMUPS:-1} WARM_MIX_OPS=${WARM_MIX_OPS:-3000}
export DOCS_N=${DOCS_N:-200000} GRAPH_NV=${GRAPH_NV:-40000} GRAPH_NE=${GRAPH_NE:-100000}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
