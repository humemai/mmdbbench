#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. dry-real.sh: the untimed toy dry run in which EVERY ARM LOADS ITS OWN IMAGE (img/<ARM>, needs img/READY): cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock,
# rounds 0..1, toy shapes (100k docs + 10k V / 50k E for warm, 200k docs + 40k V / 100k E for ingest), output in dry-real/. Proves that every image (CE reference, Oracle Serial, the A/A copy; 2026-11-02: P and G dropped, README 'Result 2026-11-02 09:3x') loads and runs the workloads
# with CHECK ok and lib_ok=True; says nothing about speed. Called by release-real.sh, started through quiet_build:  NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash dry-real.sh
# First waits until nothing is busy on the timed cores 6,7 (quiet_build stops NEW timed runs; a run in flight must not overlap this job).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/ogv-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry-real}
export WARM_N=${WARM_N:-100000} WARM_NV=${WARM_NV:-10000} WARM_NE=${WARM_NE:-50000} WARM_LOOK=${WARM_LOOK:-2000} WARM_STARTS=${WARM_STARTS:-200} WARM_PASSES=${WARM_PASSES:-3} WARM_WARMUPS=${WARM_WARMUPS:-1} WARM_MIX_OPS=${WARM_MIX_OPS:-3000}
export DOCS_N=${DOCS_N:-200000} GRAPH_NV=${GRAPH_NV:-40000} GRAPH_NE=${GRAPH_NE:-100000}
for i in $(seq 1 300); do $PYI "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
