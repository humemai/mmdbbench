#!/usr/bin/env bash
# REMOVE WHEN: the vecparam-107-ab-laptop study is finished. dry.sh: the UNTIMED dry run (no timed claims):
#   NEED_GB=8 JOB_MEM_GB=10 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1
# Needs build_dbs.sh done (the four databases, data.sha256, db.pins). Runs prep.sh, then cores 14,15, NIGHT_DRY=1 (no gates, no cool-down), a throwaway lock, rounds 0..1 (both arm orders), SCALE=8 (200 timed calls per run), equal explicit 5 GiB heaps, output in dry/,
# all 18 units x 2 arms x 2 rounds = 72 runs on the REAL databases and wheels. Waits first until nothing is busy on the timed cores 6,7. Then dry_report.py writes dry-report.md.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; bash "$H/pin_sums.sh" > /dev/null
export CPUS=14,15 NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/vecparam-107-dry.lock NIGHT_DEADLINE=$(( $(date +%s) + 9000 )) NROUNDS=${NROUNDS:-1} OUT=${DRY_OUT:-$H/dry} SCALE=${SCALE:-8} EXTRA_JVM=${EXTRA_JVM:--Xmx5g} EXTRA_NATIVE=${EXTRA_NATIVE:--Xmx5g}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
bash "$H/run_ab.sh"; rc=$?
echo "$(date +%T) run_ab.sh rc=$rc"; python3 -I "$H/dry_report.py" "$OUT" "${DRY_REPORT:-dry-report.md}" > "$H/${DRY_REPORT:-dry-report.md}.out" 2>&1; tail -3 "$H/${DRY_REPORT:-dry-report.md}.out"; exit $rc
