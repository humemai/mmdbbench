#!/usr/bin/env bash
# REMOVE WHEN: the insert-many-temporal-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./repros/insert-many-temporal-ab-laptop-20261025/dry.sh
# First pins the tree hashes if env.sh has none yet (pin.sh), then prep.sh (trees, the stored-value differential), then cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, small shapes (DOCS_N 60,000 in slices of 20,000), output in dry/.
# Waits first until nothing is busy on the timed cores 6,7 (quiet_build stops NEW timed runs; this job must not overlap one in flight).
H=$(cd "$(dirname "$0")" && pwd)
grep -q '^WANT_TREE_JVM_A=$' "$H/env.sh" && { bash "$H/pin.sh" || exit 1; }
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/temporal-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry} DOCS_N=${DOCS_N:-60000} DOCS_SLICE=${DOCS_SLICE:-20000}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
