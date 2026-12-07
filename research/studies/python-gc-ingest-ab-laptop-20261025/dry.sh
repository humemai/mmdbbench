#!/usr/bin/env bash
# REMOVE WHEN: the python-gc-ingest-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   cd bench && NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 tools/quiet_build.sh ./repros/python-gc-ingest-ab-laptop-20261025/dry.sh
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 (MAXR 1), small shapes (40,000 rows in slices of 10,000), output in dry-repin-20261103/ (2026-11-03 re-pin: a fresh folder, because run_ab.sh skips units already finished in an old OUT; JVM only). First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet
# flag went up): quiet_build stops NEW timed runs, and this job must not overlap the run that is still going.
H=$(cd "$(dirname "$0")" && pwd)
export WORK=${WORK:-$HOME/build-scratch/python-gc-ingest-ab-413f54ffe1/work-dry} CPUS=${CPUS:-14,15} NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/gcingest-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${DRY_OUT:-$H/dry-repin-20261103} DOCS_N=${DOCS_N:-40000} SLICE=${SLICE:-10000}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
