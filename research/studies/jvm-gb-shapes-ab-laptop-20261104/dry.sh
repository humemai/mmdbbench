#!/usr/bin/env bash
# REMOVE WHEN: the jvm-gb-shapes-ab-laptop-20261104 study is finished. Untimed dry run of run_ab.sh (no gates, throwaway lock, cores 14,15, no timing claim): rounds 0 and 1 of A B Z (both arm orders) on the five units at BV_SCALE 0.05 (1,000 vertices for a shape, 5,000 for scalar), 2 timed passes,
# into dry/ (log dry.log): 30 runs on the REAL wheel trees. dry_report.py then writes dry-report.md. The MEASURE-QUEUE line (README, "Queue lines") runs `./dry.sh > dry.log 2>&1 && ./release.sh`. Needs pinned.env (PIN=1 bash prep.sh).
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/dry-gbshapes-20261104.lock CPUS=${CPUS:-14,15} NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${OUT:-dry}
export BV_SCALE=${BV_SCALE:-0.05} BV_REPS=${BV_REPS:-2}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
s=$(date +%s); ./run_ab.sh; rc=$?; echo "run_ab rc=$rc wall_s $(( $(date +%s) - s ))"
python3 -I "$H/dry_report.py" > "$H/dry-report.md.out" 2>&1; rr=$?; tail -3 "$H/dry-report.md.out"
[ $rc = 0 ] && rc=$rr
echo "dry.sh finished rc=$rc"; exit $rc
