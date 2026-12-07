#!/usr/bin/env bash
# REMOVE WHEN: the native-gc-ingest-ab-laptop-20261104 study is finished and its verdict is posted on ArcadeData/arcadedb-python PR 240.
# dry.sh: the UNTIMED dry run (no timed claims), started by release.sh through its MEASURE-QUEUE line (quiet_build): cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 (NROUNDS=1 MAXR=1), output in $DRYN/ (env.sh: dry),
# a smaller shape on the REAL trees (200,000 rows in slices of 50,000, control 100,000) unless DOCS_N / SLICE / CTL_N are given. First waits until nothing is busy on the timed cores 6,7.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1
export WORK=${WORK:-$BASE/work-dry} CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/nativegc-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${DRY_OUT:-$H/$DRYN} DOCS_N=${DOCS_N:-200000} SLICE=${SLICE:-50000} CTL_N=${CTL_N:-100000}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
