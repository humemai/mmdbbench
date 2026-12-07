#!/usr/bin/env bash
# prep_int8_cell.sh CELL: UNTIMED stage 1 of the jvector INT8 arm for one cell (README "jvector INT8 arm"): run_ab_java.sh prep for jv-FP32 (same jvector build: harness check and timed baseline) and jv-INT8 in the
# int8 variant (L1JVECTOR=int8: outputs in layer1-out-int8, nothing of the 4.0.1 results is touched). Reports recall@10 / recall@1 over the grid, index bytes, build peak RSS; build seconds are information, no speed claim.
# Run by tools/measure_queue.sh (MEASURE-QUEUE.txt, MEASURE 0), which wraps it in quiet_build: do not call quiet_build in here. On success it writes int8-prep-CELL.OK and releases the matching timed queue line when the
# dry run is also OK (release_int8.sh). Exit 1 = the prep failed (the timed line stays behind its skip marker).
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1JVECTOR=int8; CELL=${1:?cell}; . "$H/env.sh"
case $CELL in sift128-*) HEAP=${HEAP:-2g};; *) HEAP=${HEAP:-4g};; esac; export HEAP
log=$H/prep-int8-$CELL.out
bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc=$?
P=$OUT/$CELL
if [ $rc -eq 0 ] && grep -q "^ALLDONE prep $CELL" "$log" && ! grep -q '^FAILED' "$log" && grep -q '"phase":"calib"' "$P/jv-INT8.query.log" && ! grep -q '^SKIP' "$P/jv-INT8.query.log"; then
  date -Is > "$H/int8-prep-$CELL.OK"; echo "$(date -Is) prep $CELL ok"; bash "$H/release_int8.sh"; exit 0
fi
echo "$(date -Is) prep $CELL FAILED rc=$rc (see $log)" >&2; exit 1
