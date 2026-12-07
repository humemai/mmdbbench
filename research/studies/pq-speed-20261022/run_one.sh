#!/usr/bin/env bash
# run_one.sh REGIME CPUS ARM TARGET PREFIX: ONE timed run = fresh copy of the arm's database (dropped from the OS cache), fresh container (memory cap of the regime), fresh JVM.
# Writes PREFIX.txt (RESULT/INFO/WINDOW lines) and PREFIX.meta (t0 t1 pkg_c throttle_ms ... as ab.py expects). Skips when both exist (resumable).
# Env: LANEID (scratch + container name), GATE=1 (cool-down gate GATE_C, cap GATE_CAP_S), CAP (override the regime cap: captune.sh), SETTINGS_FROM (regime whose calibration to use, default REGIME).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
REGIME=$1; CPUS=$2; ARM=$3; TGT=$4; F=$5; LANEID=${LANEID:-x}
[ -s "$F.txt" ] && [ -s "$F.meta" ] && exit 0
mkdir -p "$(dirname "$F")"
read -r EF RR < <(python3 -I "$H/choose.py" get "$RES/calib/settings-${SETTINGS_FROM:-$REGIME}.json" "$TGT" "$ARM")
if [ "$EF" = none ]; then echo "SKIP no setting of $ARM reaches recall $TGT" > "$F.txt"; echo '{"skipped": true}' > "$F.meta"; exit 0; fi
if [ "$ARM" = FUSED ] && [ "${FUSED_GATE:-}" != PASS ]; then echo "SKIP fusedPQ gate is ${FUSED_GATE:-not run} (README: fusedPQ gate)" > "$F.txt"; echo '{"skipped": true}' > "$F.meta"; exit 0; fi
case $ARM in PQTUNED) DBARM=PRODUCT;; *) DBARM=$ARM;; esac
if [ "$REGIME" = IN ]; then CAP=${CAP:-$IN_CAP}; HEAP=$IN_HEAP; else CAP=${CAP:-${OUT_CAP:?no OUT_CAP: run captune.sh first}}; HEAP=$OUT_HEAP; fi
pq_pre; W=$RUNS/run-$LANEID; rm -rf "$W"; mkdir -p "$W"
${HELPERS:+taskset -c $HELPERS} python3 -I "$H/copydb.py" "$SC/db/$DBARM/db" "$W/db" || { echo "copy failed" > "$F.txt"; exit 1; }
[ -n "${QG:-}" ] && { python3 -I "$QG" 30 900 || true; }
g0=$SECONDS; if [ "${GATE:-0}" = 1 ]; then while [ "$(temp)" -gt "${GATE_C:-70}" ] && [ $((SECONDS - g0)) -lt "${GATE_CAP_S:-600}" ]; do sleep 5; done; fi; gw=$((SECONDS - g0))
t0=$(date +%s.%N); p0=$(temp); m0=$(thr "$CPUS")
CAP=$CAP HEAP=$HEAP CPUS=$CPUS NAME=$NMP-$LANEID-$$ DBDIR=$W/db QDIR=$QDIR "$H/pyc.sh" run_search.py timed --db /db --q /q --arm "$ARM" --n "$N" --ef "$EF" --rerank "$RR" 2>&1 \
  | grep -a -E '^(RESULT|CHECK ok|INFO|WINDOW)|Traceback|Error|Exception|Deleted vectors detected|rebuilding it from scratch' > "$F.txt"; rc=${PIPESTATUS[0]}
t1=$(date +%s.%N)
echo "{\"t0\": $t0, \"t1\": $t1, \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr "$CPUS") - m0 )), \"cpus\": \"$CPUS\", \"regime\": \"$REGIME\", \"cap\": \"$CAP\", \"heap\": \"$HEAP\", \"arm\": \"$ARM\", \"target\": $TGT, \"ef\": $EF, \"rerank\": \"$RR\", \"rc\": $rc, \"gate\": ${GATE:-0}, \"gate_wait_s\": $gw}" > "$F.meta"
rm -rf "$W"
case $LANEID in L[0-9]*) pq_post "$F" "$CPUS";; esac   # lane mode: a run something pinned itself onto the lane during is tainted (both files renamed .tainted)
echo "$(date +%T) $REGIME $ARM t$TGT rc=$rc $(grep -a -m1 'RESULT p50_ms' "$F.txt")"
