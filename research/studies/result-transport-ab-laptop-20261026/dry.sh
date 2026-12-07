#!/usr/bin/env bash
# REMOVE WHEN: the result-transport-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh      (the JVM sees the scope's memory limit: its default heap is 50% of that; no claim)
# Cores 14,15 (native heap -Xmx5g = 50% of the scope, the JVM sees the scope limit itself), NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, ONE TENTH of the full shape (templates of 100,000 rows; counts 1k / 10k / 100k stand for 1k / 100k / 1M), output in dry/. The templates of the dry run are built by prep.sh
# (in $BASE/template-dry). First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/result-transport-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 14400 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
export RT_ISOLATE_ARGS=-Xmx5g
export RT_ROWS=${RT_ROWS:-100000} RT_COUNTS=${RT_COUNTS:-1000,10000,100000} RT_TMPL=${RT_TMPL:-$HOME/build-scratch/result-transport-ab/template-dry} BUILD_CPUS=14,15
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
