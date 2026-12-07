#!/usr/bin/env bash
# REMOVE WHEN: the jvm-reader-crossings-ab-laptop-20261104 study is finished. Untimed dry run of run_ab.sh (no gates, throwaway lock, cores 14,15, no timing claim): rounds 0 and 1 of A B Z (both arm orders) on the four units at BV_SCALE 0.1 (100 / 100 / 10 / 1,000 rows), 2 timed passes,
# into dry-r3/ (log dry.log; dry/ is the dry run of the first study, kept): 24 runs on the REAL wheel trees, BV_CONTROL=conv (ab-r3, README; override with BV_CONTROL=json for the old control). After run_ab.sh, score.py runs on the dry output and the dry run FAILS when it cannot read the runs (rc 5 or a crash; WEAK rc 3 is expected at 1 round pair) or ab-score.md lacks the 4 conv_ctl_us control rows. dry_report.py then writes dry-report.md. The MEASURE-QUEUE line (README, "Queue lines") runs `./dry.sh > dry.log 2>&1 && ./release.sh`. Needs pinned.env (PIN=1 bash prep.sh).
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
export NIGHT_DRY=1 NIGHT_LOCK=$HOME/build-scratch/dry-readers-20261104.lock CPUS=${CPUS:-14,15} NROUNDS=${NROUNDS:-1} MAXR=${MAXR:-1} OUT=${OUT:-dry-r3}
export BV_SCALE=${BV_SCALE:-0.1} BV_REPS=${BV_REPS:-2} BV_CONTROL=${BV_CONTROL:-conv}
case $OUT in /*) OD=$OUT;; *) OD=$H/$OUT;; esac
for i in $(seq 1 300); do python3 -I "$H/../../tools/timed_idle.py" --own $$ > /dev/null 2>&1; [ $? = 1 ] || break; sleep 3; done
echo "$(date +%T) dry run starts (idle wait $((i * 3)) s at most)"
s=$(date +%s); ./run_ab.sh; rc=$?; echo "run_ab rc=$rc wall_s $(( $(date +%s) - s ))"
python3 -I "$H/score.py" "$OD" > "$OD/score-dry.out" 2>&1; sc=$?; echo "score.py rc=$sc: $(head -c 300 "$OD/score-dry.out" | tr "\n" " ")"
if [ "$sc" != 0 ] && [ "$sc" != 3 ] && [ "$sc" != 4 ]; then echo "SCORE FAILED rc=$sc: score.py cannot read the dry runs"; [ "$rc" = 0 ] && rc=$sc; fi
if [ "$BV_CONTROL" = conv ]; then c=$(grep -c "| conv_ctl_us | control |" "$OD/ab-score.md" 2> /dev/null); if [ "$c" != 4 ]; then echo "SCORE FAILED: ab-score.md has ${c:-0} of 4 conv_ctl_us control rows"; [ "$rc" = 0 ] && rc=6; fi; fi
python3 -I "$H/dry_report.py" "$OD" > "$H/dry-report.md.out" 2>&1; rr=$?; tail -3 "$H/dry-report.md.out"
[ $rc = 0 ] && rc=$rr
echo "dry.sh finished rc=$rc"; exit $rc
