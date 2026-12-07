#!/usr/bin/env bash
# REMOVE WHEN: the native-point-read-ab-laptop study (README in this folder) is finished and its verdict is posted on ArcadeData/arcadedb-python PR #147 and folded into DECISIONS. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   cd ~/repos/humemai/arcadedb-embedded-python/.notes/bench && NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 tools/quiet_build.sh ./repros/native-point-read-ab-laptop-20261030/dry.sh
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 (NROUNDS=1 MAXR=1), full databases, op counts as in the study unless NL/NR/NC are given, output in dry/. First waits until nothing is busy on the timed cores 6,7.
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/pointread-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
