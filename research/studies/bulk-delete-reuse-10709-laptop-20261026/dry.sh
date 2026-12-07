#!/usr/bin/env bash
# REMOVE WHEN: the bulk-delete-reuse-10709-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh      (the JVM sees the scope's memory limit: its default heap is 50% of that; native gets NATIVE_XMX_MB = half of JOB_MEM_GB; no claim)
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, 200,000 documents (N/2 = 100,000 per cycle), 5 cycles, output in dry/. First waits until nothing is busy on the timed cores 6,7 (a run in flight when the
# quiet flag went up): quiet_build stops NEW timed runs, and this job must not overlap the run that is still going.
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/bulk-delete-reuse-10709-dry.lock DOCS_N=${DOCS_N:-200000} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
export NATIVE_XMX_MB=${NATIVE_XMX_MB:-$(( ${JOB_MEM_GB:-8} * 1024 / 2 ))}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
