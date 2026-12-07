#!/usr/bin/env bash
# REMOVE WHEN: the native-save-token-ab-laptop study (README, section "Second run, OUT=ab2") is finished and its verdict is posted on ArcadeData/arcadedb-python PR 194 and folded into DECISIONS.
# dry2.sh: the UNTIMED dry run of the second run (no timed claims), started by release2.sh through its MEASURE-QUEUE line (quiet_build):
# cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 (NROUNDS=1 MAXR=1), the full databases and the study's op counts unless NP/NT/NS/NJ/NV are given, output in $DRYN/ (env2.sh: dry3 for the third run, dry2 was the second). First waits until nothing is busy on the timed cores 6,7.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env2.sh" || exit 1
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/savetoken2-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${DRY_OUT:-$H/$DRYN}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab2.sh"
