#!/usr/bin/env bash
# REMOVE WHEN: the wrapper-vs-dsl-load-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, small shapes (40,000 documents; graph 20,000 V + 50,000 E; 300 lookups), a 2 GiB heap cap for both wheels (DRY_HEAP_MB: the scope's memory is not the machine's), output in dry/. First waits until nothing is busy on
# the timed cores 6,7 (a run in flight when the quiet flag went up): quiet_build stops NEW timed runs, and this job must not overlap the run that is still going.
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=${CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/wrapper-vs-dsl-load-dry.lock DOC_N=${DOC_N:-40000} GRAPH_NV=${GRAPH_NV:-20000} GRAPH_NE=${GRAPH_NE:-50000} LOOK_N=${LOOK_N:-300} DRY_HEAP_MB=${DRY_HEAP_MB:-2048} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
