#!/usr/bin/env bash
# REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study is finished. Untimed dry run of run_ab.sh (no gates, throwaway lock, cores 14,15, no timing claim): rounds 0 and 1 (NROUNDS=1 MAXR=1) of A B Z, small shapes (graph 2,000 vertices and 4,000 edges, 1 s warm-up and 3 s windows), into dry/ (log dry.log): 6 runs on the REAL trees.
# release.sh runs it (through the release MEASURE line, README "Queue lines"); dry_report.py then writes dry-report.md. Needs the study's pins (pinned.env, SHA256SUMS).
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/dry-crossings-20261104.lock CPUS=${CPUS:-14,15} NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${OUT:-dry}
export CX_NV=${CX_NV:-2000} CX_NE=${CX_NE:-4000} CX_S=${CX_S:-3} CX_WARM_S=${CX_WARM_S:-1}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
s=$(date +%s); ./run_ab.sh; rc=$?; echo "run_ab rc=$rc wall_s $(( $(date +%s) - s ))"
exit $rc
