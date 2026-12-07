#!/usr/bin/env bash
# REMOVE WHEN: the engine-alloc-prs-ab-laptop-20261026 study is finished. dry.sh: the UNTIMED dry run (no timed claims), started through quiet_build:
#   NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1, small shapes, output in dry/. The containers have their own -m caps (5g/4g), outside quiet_build's scope; NEED_GB covers them.
# First waits until nothing is busy on the timed cores 6,7 (a run in flight when the quiet flag went up).
H=$(cd "$(dirname "$0")" && pwd)
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/engine-alloc-prs-dry.lock BASE_N=${BASE_N:-300000} W1_N=${W1_N:-60000} CHUNK=${CHUNK:-20000} SCANS=${SCANS:-1} LOOK=${LOOK:-30000} NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
mkdir -p "$HOME/build-scratch/engine-alloc-prs"; sed '/^while \[ -e "\$Q" \]/d' "$H/../regression-sweep-66e6cadca0-20261021/run1.sh" > "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/engine-alloc-prs/run1_dry.sh"; chmod +x "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/engine-alloc-prs/run1_dry.sh"; export RUN1_DRY=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/build-scratch-scripts/engine-alloc-prs/run1_dry.sh
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
exec bash "$H/run_ab.sh"
