#!/usr/bin/env bash
# calib.sh REGIME CPUS: untimed matched-recall calibration of the five arms in the regime's container (IN: the one the settings come from), then choose.py -> calib/settings-REGIME.json.
# Recall does not depend on memory, so the OUT regime reuses the IN settings (SETTINGS_FROM=IN in run_one.sh). Resumable per arm. PQ30 = the PRODUCT database at rerank 30.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
REGIME=$1; CPUS=$2; C=$RES/calib/$REGIME; mkdir -p "$C"; CAP=$IN_CAP; HEAP=$IN_HEAP
for arm in $ARMS_T12; do
  grep -q '^CHECK ok' "$C/$arm.txt" 2>/dev/null && continue
  pq_pre; W=$RUNS/run-calib-$REGIME; rm -rf "$W"; mkdir -p "$W"
  ${HELPERS:+taskset -c $HELPERS} python3 -I "$H/copydb.py" "$SC/db/$(dbarm "$arm")/db" "$W/db"
  rr=; [ "$arm" = PQ30 ] && rr="--rerank 30"
  CAP=$CAP HEAP=$HEAP CPUS=$CPUS NAME=$NMP-calib-$REGIME-$$ DBDIR=$W/db QDIR=$QDIR "$H/pyc.sh" run_search.py calib --db /db --q /q --arm "$arm" --n "$N" $rr 2>&1 \
    | grep -a -E '^(GRID|CHECK ok|INFO)|Traceback|Error|Exception|Deleted vectors detected|rebuilding it from scratch' > "$C/$arm.txt"
  rm -rf "$W"; echo "$(date +%T) calib $REGIME $arm: $(grep -c '^GRID' "$C/$arm.txt") points, $(grep -a -m1 -o 'oom_kill=[0-9]*' "$C/$arm.txt")"
done
python3 -I "$H/choose.py" build "$C" "$RES/calib/settings-$REGIME.json"
