#!/usr/bin/env bash
# REMOVE WHEN: the concurrency-oltp-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=6 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh      (the JVM sees the scope's memory limit: its default heap is 50% of that; the native arm gets the explicit 50% of MemTotal; no claim)
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, small shapes, output in dry/. First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/concurrency-oltp-dry.lock CO_NV=${CO_NV:-20000} CO_NE=${CO_NE:-40000} CO_OLTP_N=${CO_OLTP_N:-2000} CO_WARM=${CO_WARM:-2} CO_WINDOW=${CO_WINDOW:-6} CO_WWINDOW=${CO_WWINDOW:-5} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
