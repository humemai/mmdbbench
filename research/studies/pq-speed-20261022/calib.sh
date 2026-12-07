#!/usr/bin/env bash
# calib.sh REGIME CPUS: untimed matched-recall calibration of the three databases in the regime's container (same cap as the timed runs), then choose.py -> calib/settings-REGIME.json.
# PRODUCT also gets the rerank sweep (--tuned). Resumable per arm.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
REGIME=$1; CPUS=$2; C=$RES/calib/$REGIME; mkdir -p "$C"
if [ "$REGIME" = IN ]; then CAP=$IN_CAP; HEAP=$IN_HEAP; else CAP=${OUT_CAP:?no OUT_CAP: run captune.sh first}; HEAP=$OUT_HEAP; fi
for arm in $DBARMS; do
  grep -q '^CHECK ok' "$C/$arm.txt" 2>/dev/null && continue
  pq_pre; W=$RUNS/run-calib-$REGIME; rm -rf "$W"; mkdir -p "$W"
  ${HELPERS:+taskset -c $HELPERS} python3 -I "$H/copydb.py" "$SC/db/$arm/db" "$W/db"
  tuned=; [ "$arm" = PRODUCT ] && tuned=--tuned
  CAP=$CAP HEAP=$HEAP CPUS=$CPUS NAME=$NMP-calib-$REGIME-$$ DBDIR=$W/db QDIR=$QDIR "$H/pyc.sh" run_search.py calib --db /db --q /q --arm "$arm" --n "$N" $tuned 2>&1 \
    | grep -a -E '^(GRID|CHECK ok|INFO)|Traceback|Error|Exception|Deleted vectors detected|rebuilding it from scratch' > "$C/$arm.txt"
  rm -rf "$W"; echo "$(date +%T) calib $REGIME $arm: $(grep -c '^GRID' "$C/$arm.txt") points, $(grep -a -m1 -o 'oom_kill=[0-9]*' "$C/$arm.txt")"
done
if [ "$REGIME" = IN ]; then   # fusedPQ gate, phase reopen (fresh process); recall and result shape do not depend on memory, so once, in the IN container
  for arm in PRODUCT FUSED; do
    grep -q '^CHECK ok' "$C/gate-$arm.txt" 2>/dev/null && continue
    pq_pre; W=$RUNS/run-calib-$REGIME; rm -rf "$W"; mkdir -p "$W"; ${HELPERS:+taskset -c $HELPERS} python3 -I "$H/copydb.py" "$SC/db/$arm/db" "$W/db"
    CAP=$CAP HEAP=$HEAP CPUS=$CPUS NAME=$NMP-gate-$$ DBDIR=$W/db QDIR=$QDIR "$H/pyc.sh" run_search.py gate --db /db --q /q --arm "$arm" --n "$N" 2>&1 | grep -a -E '^(GATE|CHECK ok|INFO)|Traceback|Error|Exception|Deleted vectors detected|rebuilding it from scratch' > "$C/gate-$arm.txt"; rm -rf "$W"
  done
  python3 -I "$H/fused_gate.py" "$SC/db" "$C" "$RES/fused-gate.txt" "$RES/fused-gate.env"
fi
python3 -I "$H/choose.py" build "$C" "$RES/calib/settings-$REGIME.json"
