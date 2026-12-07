#!/usr/bin/env bash
# REMOVE WHEN: the native-save-echo-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 246.
# dry.sh: the UNTIMED dry run (no timed claims), started by release.sh through its MEASURE-QUEUE line (quiet_build): cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 (NROUNDS=1 MAXR=1), output in $DRYN/ (env.sh: dry),
# a smaller shape on the REAL trees (K 200, SAVE_N 2,000, MED_N 400, INS_N 400, FIRST_N 2,000) unless K / SAVE_N / MED_N / INS_N / FIRST_N are given. First waits until nothing is busy on the timed cores 6,7.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
export WORK=${WORK:-$BASE/work-dry} CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/nativesave-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${DRY_OUT:-$H/$DRYN} K=${K:-200} SAVE_N=${SAVE_N:-2000} MED_N=${MED_N:-400} INS_N=${INS_N:-400} FIRST_N=${FIRST_N:-2000}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
