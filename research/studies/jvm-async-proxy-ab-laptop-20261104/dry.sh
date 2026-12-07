#!/usr/bin/env bash
# REMOVE WHEN: the jvm-async-proxy-ab-laptop-20261104 study is finished. Untimed dry run of run_ab.sh (no gates, throwaway lock, cores 14,15, no timing claim): rounds 0 and 1 of A B Z (both arm orders) on the two units at AP_SCALE 0.05 (1,000 and 500 records), 2 timed passes,
# into dry/ (log dry.log): 12 runs (ab-r4, AP_CONTROL=sync_proc: 18, a third unit `sync`) on the REAL wheel trees. dry_report.py then writes dry-report.md. The MEASURE-QUEUE line (README, "Queue lines") runs `./dry.sh > dry.log 2>&1 && ./release.sh`. Needs pinned.env (PIN=1 bash prep.sh).
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/dry-asyncproxy-20261104.lock CPUS=${CPUS:-14,15} NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${OUT:-dry}
export AP_SCALE=${AP_SCALE:-0.05} AP_REPS=${AP_REPS:-2}
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
s=$(date +%s); ./run_ab.sh; rc=$?; echo "run_ab rc=$rc wall_s $(( $(date +%s) - s ))"
case $OUT in /*) OD=$OUT ;; *) OD=$H/$OUT ;; esac   # 2026-11-04: report on THIS run's OUT (dry_report.py defaults to dry/)
python3 -I "$H/dry_report.py" "$OD" > "$H/dry-report.md.out" 2>&1; rr=$?; tail -3 "$H/dry-report.md.out"
[ $rc = 0 ] && rc=$rr
# 2026-11-05 (ab-r3): the scorer runs on the dry output too. Two dry rounds can only give WEAK (3), INVALID (5) or a verdict (0); rc 2 = zero readable runs or a deciding figure without rows, anything else = a crash. The control it reports must be the one asked for.
python3 -I "$H/score.py" "$OD" > "$OD/score-dry.out" 2>&1; sc=$?; echo "score.py on the dry output rc=$sc: $(head -c 300 "$OD/score-dry.out")"
case $sc in 0|3|5) ;; *) echo "DRY FAILED: score.py rc=$sc"; [ $rc = 0 ] && rc=$sc;; esac
# 2026-11-05 (ab-r4): with AP_CONTROL=sync_proc the line must be `control figure: sync_us (own process)`; the dry run then has 18 runs (3 units x 3 arms x 2 rounds)
case ${AP_CONTROL:-nocb} in sync_proc) WANT_LINE="control figure: sync_us (own process)";; *) WANT_LINE="control figure: ${AP_CONTROL:-nocb}_us";; esac
grep -qxF "$WANT_LINE" "$OD/ab-score.md" 2> /dev/null || { echo "DRY FAILED: ab-score.md does not have the line '$WANT_LINE'"; [ $rc = 0 ] && rc=1; }
echo "dry.sh finished rc=$rc"; exit $rc
