#!/usr/bin/env bash
# REMOVE WHEN: the cypher-vs-sql-ab-laptop study is finished. dry.sh: the UNTIMED dry run (plumbing only, its numbers are never reported), started through quiet_build:
#   NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, small shapes (5,000 vertices, 20,000 documents, query counts x 0.1), a 3 GiB heap cap for both wheels (the scope's memory is not the machine's), output in dry/.
# First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up): quiet_build stops NEW timed runs, and this job must not overlap the run that is still going.
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=${CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/cypher-vs-sql-dry.lock CV_NV=${CV_NV:-5000} CV_ND=${CV_ND:-20000} CV_SCALE=${CV_SCALE:-0.1} CV_BATCH_ROWS=${CV_BATCH_ROWS:-200} DRY_HEAP_MB=${DRY_HEAP_MB:-3072} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
