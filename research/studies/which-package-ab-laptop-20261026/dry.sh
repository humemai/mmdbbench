#!/usr/bin/env bash
# REMOVE WHEN: the which-package-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh      (both runtimes see the scope's memory limit: their default heaps are 50% of that; no claim)
# Phase 1 (dry/, unless PHASE1=0): every unit, SCALE=20 (every size divided by 20), rounds 0..1. Phase 2 (dry-full/ or $OUT2): the units in P2_UNITS (default: the four heaviest) at FULL shape, round 0 only, to calibrate the estimate (per-run seconds at full size).
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock. First waits until nothing is busy on the timed cores 6,7 (quiet_build stops NEW timed runs; a run in flight must not overlap).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/which-package-dry.lock
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
if [ "${PHASE1:-1}" = 1 ]; then NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) SCALE=${SCALE:-20} NROUNDS=1 OUT=$H/dry bash "$H/run_ab.sh"; echo "$(date +%T) phase 1 rc=$?"; fi
if [ "${FULL:-1}" = 1 ]; then
  NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) SCALE=1 NROUNDS=0 UNITS=${P2_UNITS:-ingest_docs,oltp_l,sqlg_l,long_m} OUT=${OUT2:-$H/dry-full} bash "$H/run_ab.sh"; echo "$(date +%T) phase 2 rc=$?"
fi
