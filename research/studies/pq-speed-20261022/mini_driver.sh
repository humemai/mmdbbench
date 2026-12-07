#!/usr/bin/env bash
# REMOVE WHEN: the pq-speed study is fetched and scored. mini_driver.sh (PQ_JOB=in|out; started through mini_driver_in.sh / mini_driver_out.sh by ~/ab-2610/lanes/lane_queue.sh): ONE lane job of the PQ speed study (README 'Lane port').
# in  = lane 3 (E cores 12,13): calib IN (+ fusedPQ gate, reopen phase) -> timed IN rounds.   out = lane 2 (P cores 6,8): calib IN -> captune (OUT cap) -> calib OUT -> timed OUT rounds (only if the cap is BINDING, README rule 4).
# Phases: wait for the databases from the laptop (STATUS line of pq_laptop_prep.sh) -> lane_begin (calibration verdict for this lane AND lane 1, free lane, no stage at its alone gate; else NOSTART) -> uv warm-up (network, helper cores) + one container check
# -> untimed phases on the lane's own CPUs -> rounds 0..ROUNDS(12) (+3 once if a p50 pair has < 7 clean pairs, TOPUP_TO=15) through run_one.sh (lane hooks: yield, taint) -> score.py (tools/ab.py --noise).
# Markers in ~/ab-2610/out/pq-speed-{in,out}-20261022/: NOSTART | DONE (rc=N date note); driver.log, pq.log, phase/*, calib/, captune*, IN|OUT/L?/*.txt|.meta, score-on-mini.txt. Cancel: touch ~/ab-2610/conf/skip-pq-in|pq-out (before or during) or touch $OUT/abort.
set -u
H=$(cd "$(dirname "$0")" && pwd); : "${PQ_JOB:?PQ_JOB=in|out (use mini_driver_in.sh / mini_driver_out.sh)}"
. "$H/env.sh"                                         # lane mode: mini_job.sh -> lane_lib.sh; RES=$OUT
mkdir -p "$OUT/phase" "$RUNS"; echo $$ > "$OUT/driver.pid"
inputs_ready() { grep -q 'pq-speed: databases and queries synced .* sha256 rc=0' "$S" && [ -s "$SC/data-$N/gt.npy" ] && [ -s "$SC/db/ladder.txt" ] && for a in $DBARMS; do [ -e "$SC/db/$a/.built" ] || return 1; done; }
w=0; until inputs_ready; do   # no CPU; the laptop prep chain (mini-ab-prep/lanes/pq_laptop_prep.sh) writes the STATUS line when databases, queries and wheel are on mini and verified
  if [ -e "$AB/conf/skip-$TAG" ] || [ -e "$OUT/abort" ] || deadline_passed; then echo "stopped (skip file, abort or deadline) while waiting for the databases from the laptop" > "$OUT/NOSTART"; say "$TAG NOSTART: stopped while waiting for the databases"; exit 0; fi
  [ $((w % 120)) = 0 ] && say "$TAG: waiting for the databases from the laptop (sha256 STATUS line, $SC/db)"; w=$((w + 1)); sleep 15; done
lane_begin                                            # waits; may exit (NOSTART)
LID=L$LANE; LOGP=$OUT/pq.log
pq_cleanup() { docker ps --format '{{.Names}}' | grep "^$NMP-" | xargs -r docker stop > /dev/null 2>&1; rm -rf "$RUNS"; }   # only this job's containers (mab-pqs-in-* / mab-pqs-out-*)
trap 'rc=$?; pq_cleanup; (exit $rc); lane_finish' EXIT
cp -f "$SC/sizes.txt" "$OUT/sizes.txt" 2>/dev/null
{ echo "job $PQ_JOB lane $LANE CPUs $CPUS siblings ${SIBS:-none} helpers $AB_HELPERS regime $REGIME"; echo "wheel $WHEEL N $N NQ $NQ WARM $WARM ARMS $ARMS ROUNDS $ROUNDS TOPUP_TO ${TOPUP_TO:-15} IN $IN_CAP/$IN_HEAP OUT heap $OUT_HEAP"
  uname -r; grep -m1 'model name' /proc/cpuinfo; docker --version; echo "databases built on the laptop (pq_laptop_prep.sh), rsynced and sha256-verified"; head -c 600 "$SC/db/PRODUCT/build.log" | grep -a 'INFO build'; } > "$OUT/env.txt" 2>&1
phase() { local n=$1; shift; [ -e "$OUT/phase/$n" ] && return 0; say "$TAG: phase $n start"; "$@" >> "$LOGP" 2>&1; local rc=$?
  if [ $rc != 0 ]; then stop_requested && { END_NOTE="stopped by abort/skip/deadline in phase $n"; exit 0; }; END_NOTE="phase $n failed (rc=$rc), see $LOGP"; say "$TAG ABORT: $END_NOTE"; exit 1; fi
  stop_requested && { END_NOTE="stopped by abort/skip/deadline after phase $n (marker not written)"; exit 0; }
  touch "$OUT/phase/$n"; say "$TAG: phase $n end"; }
warm() { # network once (uv cache, managed python 3.12), then the container recipe offline: fails fast when the cache is incomplete
  taskset -c "$AB_HELPERS" nice -n 10 "$H/py.sh" -c 'import numpy, arcadedb_embedded; print("warm ok numpy", numpy.__version__)' || return 1
  export UV_OFFLINE=1; mkdir -p "$RUNS/warm"; pq_pre   # from here on offline (host runs in this phase are the only online ones; the containers always run offline)
  CAP=2g HEAP=512m CPUS=$CPUS NAME=$NMP-warm-$$ DBDIR=$RUNS/warm QDIR=$QDIR "$H/pyc.sh" -c 'import numpy, arcadedb_embedded; print("container warm ok")' 2>&1 | grep -a 'container warm ok'; }
phase warmup warm
phase calib-IN "$H/calib.sh" IN "$CPUS"
if [ "$PQ_JOB" = out ]; then phase captune "$H/captune.sh" "$CPUS"; phase calib-OUT "$H/calib.sh" OUT "$CPUS"; fi
[ -s "$OUT/caps.env" ] && . "$OUT/caps.env"; [ -s "$OUT/fused-gate.env" ] && . "$OUT/fused-gate.env"
say "$TAG: untimed phases done (fusedPQ gate ${FUSED_GATE:-?}, OUT status ${OUT_STATUS:-n/a}, OUT cap ${OUT_CAP:-n/a}); timed rounds next"
if [ "$PQ_JOB" = out ] && [ "${OUT_STATUS:-}" != BINDING ] && [ ! -e "$OUT/force-timed" ]; then
  END_NOTE="OUT regime ${OUT_STATUS:-unknown} at cap ${OUT_CAP:-?} (README rule 4: no claim): timed rounds skipped; touch $OUT/force-timed and restart the driver to run them anyway"; exit 0; fi
timed() { "$H/lane.sh" "$REGIME" "$CPUS" "0.95 0.99" "$1" "$LID"; }
phase lanes timed "$ROUNDS"; last=$ROUNDS
if ! stop_requested; then
  noise_slice; lane_analyse
  mc=$(grep -a -E ' p50_ms +clean pairs +[0-9]+' "$OUT/score-on-mini.txt" | sed -E 's/.*clean pairs +([0-9]+).*/\1/' | sort -n | head -1); mc=${mc:-0}
  if [ "$mc" -lt 7 ] && [ "${TOPUP_TO:-15}" -gt "$ROUNDS" ]; then say "$TAG: min clean p50 pairs $mc < 7: top-up to round ${TOPUP_TO:-15}"; phase lanes-topup timed "${TOPUP_TO:-15}"; last=${TOPUP_TO:-15}; fi
fi
stop_requested && END_NOTE="stopped by abort/skip/deadline during the timed rounds" || END_NOTE="completed rounds 0..$last ($REGIME on lane $LANE), see score-on-mini.txt"
exit 0
