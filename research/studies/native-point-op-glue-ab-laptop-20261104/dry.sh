#!/usr/bin/env bash
# REMOVE WHEN: the native-point-op-glue-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 230.
# dry.sh: the UNTIMED dry run (no timed claims), started by release.sh through its MEASURE-QUEUE line (quiet_build): cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 (NROUNDS=1 MAXR=1), output in $DRYN/ (env.sh: dry).
# The shape is the study's (10,000 Person vertices, 30,000 Knows edges, the repetitions of pa_ab.py) unless PA_N / PA_REPS_SCALE are given (a smaller dry: PA_N=2000 PA_REPS_SCALE=0.1). First waits until nothing is busy on the timed cores 6,7.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/pointglue-temporal-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${DRY_OUT:-$H/$DRYN}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
