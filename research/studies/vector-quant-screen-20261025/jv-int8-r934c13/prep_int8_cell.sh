#!/usr/bin/env bash
# prep_int8_cell.sh CELL: UNTIMED stage 1 of the jvector INT8 re-run (head 934c13a151) for one cell: run_ab_java.sh prep for jv-FP32 (same jvector build: harness check and timed baseline) and jv-INT8, outputs in layer1-out-int8-r934c13.
# Recalibrates (ef, R) of both arms ON THE NEW BUILD (a calibration belongs to the graph it was made on; the 575dcee1b settings are not reused). Reports recall@10 / recall@1 over the grid, index bytes, build peak RSS; build seconds are information, no speed claim.
# Copy of ../java-layer/prep_int8_cell.sh. Run by tools/measure_queue.sh (MEASURE 0): do not call quiet_build in here. Success writes prep-CELL.OK and calls release_int8.sh. Exit 1 = failed (the timed line stays behind its skip marker).
set -u; H=$(cd "$(dirname "$0")" && pwd); CELL=${1:?cell}; . "$H/env.sh"
[ -e "$H/build-r934c13.OK" ] || { echo "no build-r934c13.OK: the jar and layer build did not pass" >&2; exit 1; }
case $CELL in sift128-*) HEAP=${HEAP:-2g};; *) HEAP=${HEAP:-4g};; esac; export HEAP
log=$H/prep-$CELL.out
bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc=$?
P=$OUT/$CELL
if [ $rc -eq 0 ] && grep -q "^ALLDONE prep $CELL" "$log" && ! grep -q '^FAILED' "$log" && grep -q '"phase":"calib"' "$P/jv-INT8.query.log" && ! grep -q '^SKIP' "$P/jv-INT8.query.log"; then
  date -Is > "$H/prep-$CELL.OK"; echo "$(date -Is) prep $CELL ok"; bash "$H/release_int8.sh"; exit 0
fi
echo "$(date -Is) prep $CELL FAILED rc=$rc (see $log)" >&2; exit 1
