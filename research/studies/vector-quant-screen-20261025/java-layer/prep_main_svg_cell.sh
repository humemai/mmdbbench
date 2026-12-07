#!/usr/bin/env bash
# prep_main_svg_cell.sh CELL: UNTIMED prep of the storeVectorsInGraph arm (README "storeVectorsInGraph arm"): run_ab_java.sh prep of the arms jv-FP32 ad-NONE ad-NONE-SVG on the main variant's out / work dirs (L1MAIN, L1SVG=1: classes of target-main-<sha10>-svg).
# A done arm is skipped, so with the finished main prep of jv-FP32 and ad-NONE only ad-NONE-SVG is built (fresh database, graph with inline vectors) and queried (recall@10 / @1 grid, memory, disk, matched-recall (ef, rerank)). Checks that ad-NONE-SVG has its
# done marker and calib line, no SKIP, and that its query.log metadata dump shows storeVectorsInGraph true ("written is not in force"). On success writes main-svg-prep-<sha10>-CELL.OK and calls release_main_svg.sh. Exit 1 = failed.
# Run through quiet_build (a MEASURE-QUEUE line, MEASURE 0): do not call quiet_build in here. NOTE: run_ab_java.sh prep regenerates results.jsonl of the out dir from the arms' logs (same lines, plus the new arm).
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1MAIN=${L1MAIN:-f8ae3a8e7f} L1SVG=1; CELL=${1:?cell}; . "$H/env.sh"
case $CELL in sift128-*) HEAP=${HEAP:-2g};; *) echo "prep_main_svg_cell.sh: only sift128-* is pre-registered" >&2; exit 4;; esac; export HEAP ARMS="jv-FP32 ad-NONE ad-NONE-SVG"
log=$H/prep-main-svg-$L1MAIN-$CELL.out
bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc=$?
P=$OUT/$CELL; ok=1
for arm in $ARMS; do [ -e "$P/$arm.done" ] && grep -q '"phase":"calib"' "$P/$arm.query.log" && ! grep -q '^SKIP' "$P/$arm.query.log" || { ok=0; echo "arm $arm not ok" >&2; }; done
grep -q 'storeVectorsInGraph\\":true' "$P/ad-NONE-SVG.query.log" && grep -q 'storeVectorsInGraph\\":false' "$P/ad-NONE.query.log" || { ok=0; echo "storeVectorsInGraph not in force as expected (ad-NONE-SVG true, ad-NONE false) in the query logs" >&2; }
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && grep -q "^ALLDONE prep $CELL" "$log" && ! grep -q '^FAILED' "$log"; then
  date -Is > "$H/main-svg-prep-$L1MAIN-$CELL.OK"; echo "$(date -Is) main-svg prep $CELL ok"; bash "$H/release_main_svg.sh"; exit 0
fi
echo "$(date -Is) main-svg prep $CELL FAILED rc=$rc (see $log)" >&2; exit 1
