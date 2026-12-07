#!/usr/bin/env bash
# REMOVE WHEN: the index-types-read-ab-laptop study is finished. dry.sh: the UNTIMED dry run (plumbing only, no timed claims), started through quiet_build:
#   NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, N = 20,000 documents per template (the 12 templates are built first, into $BASE/tpl-n20000), READ_QUICK=1 (1/20 of the repetitions, short windows), a 2 GiB heap cap for both
# wheels (DRY_HEAP_MB: the scope's memory is not the machine's), output in dry/. First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up): quiet_build stops NEW timed runs, and this job must not overlap the run that is still going.
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=${CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/index-types-read-dry.lock READ_N=${READ_N:-20000} READ_QUICK=1 DRY_HEAP_MB=${DRY_HEAP_MB:-2048} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
