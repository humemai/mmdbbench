#!/usr/bin/env bash
# REMOVE WHEN: the oracle-graalvm-eval-laptop study is finished. dry-x.sh LINE (vec | wb): the untimed toy dry run of a follow-up line in which EVERY ARM LOADS ITS OWN IMAGE (needs img/READY): cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1,
# SCALE=20 (every size divided by 20: vec 5,000 vectors, wb tiers 500 to 50,000 documents), every unit of the line, output in dry-x-LINE/ (DRY_OUT overrides). Hang guard RUN_TIMEOUT_S=900 per run (a Vector API image can be very slow). Proves that every image loads and runs the line's units with CHECK ok and lib_ok=True; says nothing about speed.
# Called by release-x.sh, started through quiet_build:  NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash dry-x.sh vec     First waits until nothing is busy on the timed cores 6,7. Env: ARMS_OVERRIDE, UNITS, NROUNDS (release-x.sh drops a failed Q through img/Q/SKIP).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; L=${1:?usage: dry-x.sh vec|wb}
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/ogv-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry-x-$L} SCALE=${SCALE:-20} RUN_TIMEOUT_S=${RUN_TIMEOUT_S:-900}
for i in $(seq 1 300); do $PYI "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run of line $L starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab_$L.sh"
