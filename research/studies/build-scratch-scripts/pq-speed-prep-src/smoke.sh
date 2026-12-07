#!/usr/bin/env bash
# smoke.sh STAGE: laptop, UNTIMED, tiny subset (20k vectors, 200 timed queries, 400 warm-up queries): proves the scripts run end to end with the synced-engine wheel.
# Stages: prep | calib-in | captune | calib-out | lanes | score | all. Heavy stages run through tools/quiet_build.sh. Output is appended to smoke.log (the numbers mean nothing: 20k vectors, no gate, no cool-down).
H=$(cd "$(dirname "$0")" && pwd); export N=20000 NQ=200 WARM=400 SC=${SC:-$HOME/build-scratch/pq-speed-smoke} LADDER=${LADDER:-"1536 2048"} HELPERS= NEED_GB=2 ROUNDS=${ROUNDS:-1}
QB=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh; LOGF=$BUILD_SCRATCH/pq-speed-prep-src/smoke.log; CP=12,13
run() { if [ "${SMOKE_RAW:-}" = 1 ]; then { echo "### $(date -Is) $*"; "$@"; echo "### rc=$?"; } 2>&1 | tee -a "$LOGF" | cut -c1-400; else { echo "### $(date -Is) $*"; "$QB" timeout 2400 "$@"; echo "### rc=$?"; } 2>&1 | tee -a "$LOGF" | cut -c1-400; fi; }
case ${1:-all} in
  prep) run "$H/prep.sh" 12,13 14,15 10,11;;
  calib-in) run "$H/calib.sh" IN $CP;;
  captune) run "$H/captune.sh" $CP;;
  calib-out) run "$H/calib.sh" OUT $CP;;
  lanes) run "$H/lane.sh" IN $CP "0.95 0.99" "$ROUNDS" L1; run "$H/lane.sh" OUT $CP "0.95" "$ROUNDS" L2;;
  score) python3 -I "$H/score.py" "$SC/out" --ab "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py" 2>&1 | tee -a "$LOGF";;
  seq) for s in calib-in captune calib-out lanes score; do "$0" $s; done;;   # stages after prep, called raw (SMOKE_RAW=1) inside ONE quiet_build slot
  allraw) for s in prep calib-in captune calib-out lanes score; do "$0" $s; done;;
  all) run env SMOKE_RAW=1 "$0" allraw;;
esac
