#!/usr/bin/env bash
# REMOVE WHEN: the vector-wheels-ab-laptop study is finished. dry.sh: the UNTIMED dry run (plumbing only; its numbers are never reported), started through quiet_build from this folder:
#   NEED_GB=8 JOB_MEM_GB=12 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1
# Phase 1 (dry/, unless PHASE1=0): every unit at SCALE=20 (N and the query counts divided by 20; the dimensions stay), rounds 0..1 (24 runs): proves every arm of every unit gives its CHECK ok.
# Phase 2 (dry-full/ or $OUT2, unless FULL=0): every unit at the FULL shape, round 0 only (12 runs): the per-run seconds of the full shape, which dry_report.py turns into the estimate.
# Cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock. The heap is an equal explicit 5 GiB for both runtimes (EXTRA_JVM / EXTRA_NATIVE; dry runs only: under quiet_build's scope the 50% defaults would follow the scope's limit).
# First: data.sha256 (sha256 of the two SIFT files, written once; prep.sh refuses to run without it), then wait until nothing is busy on the timed cores 6,7 (quiet_build stops NEW timed runs; a run in flight must not overlap).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/vector-wheels-dry.lock EXTRA_JVM="-Xmx5g" EXTRA_NATIVE="-Xmx5g"
[ -s "$H/data.sha256" ] || { ( cd "$SIFT_DIR" && nice -n 19 sha256sum sift_train.npy sift_test.npy ) > "$H/data.sha256.tmp" && mv "$H/data.sha256.tmp" "$H/data.sha256"; echo "$(date +%T) data.sha256 written"; }
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
if [ "${PHASE1:-1}" = 1 ]; then echo "$(date +%T) phase 1 starts"; NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) SCALE=${SCALE:-20} NROUNDS=1 OUT=$H/dry bash "$H/run_ab.sh"; echo "$(date +%T) phase 1 rc=$?"; fi
if [ "${FULL:-1}" = 1 ]; then echo "$(date +%T) phase 2 starts"; NIGHT_DEADLINE=$(( $(date +%s) + 14400 )) SCALE=1 NROUNDS=0 OUT=${OUT2:-$H/dry-full} bash "$H/run_ab.sh"; echo "$(date +%T) phase 2 rc=$?"; fi
echo "dry.sh finished"
