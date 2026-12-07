#!/usr/bin/env bash
# prep_main_cell.sh CELL: UNTIMED prep of the main variant for one cell (README "Main variant"): run_ab_java.sh prep with L1MAIN set: ad-NONE ad-INT8 ad-BINARY ad-PQ<dim/8> jv-FP32 jv-BQ jv-PQ<dim/8> build (fresh database / graph on the
# jars of upstream main) and query (recall@10 / @1 over the efSearch x rerank grid, memory, disk, the matched-recall (ef, rerank)). Outputs: layer1-out-main-<sha10>/<cell>/, layer1-work-main-<sha10>/<cell>/. The build and query seconds are
# information only (no speed claim). Run through quiet_build (a MEASURE-QUEUE line, MEASURE 0): do not call quiet_build in here. On success writes main-prep-<sha10>-CELL.OK and calls release_main.sh. Exit 1 = failed.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1MAIN=${L1MAIN:-f8ae3a8e7f}; CELL=${1:?cell}; . "$H/env.sh"
case $CELL in sift128-*) HEAP=${HEAP:-2g};; *1536*) HEAP=${HEAP:-5g};; *) HEAP=${HEAP:-4g};; esac; export HEAP
DIM=$(sed -E 's/.*"dim": *([0-9]+).*/\1/' "$DATA/$CELL/meta.json"); log=$H/prep-main-$L1MAIN-$CELL.out
bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc=$?
P=$OUT/$CELL; ok=1
for arm in ad-NONE ad-INT8 ad-BINARY ad-PQ$((DIM / 8)) jv-FP32 jv-BQ jv-PQ$((DIM / 8)); do [ -e "$P/$arm.done" ] && grep -q '"phase":"calib"' "$P/$arm.query.log" && ! grep -q '^SKIP' "$P/$arm.query.log" || { ok=0; echo "arm $arm not ok" >&2; }; done
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && grep -q "^ALLDONE prep $CELL" "$log" && ! grep -q '^FAILED' "$log"; then
  date -Is > "$H/main-prep-$L1MAIN-$CELL.OK"; echo "$(date -Is) main prep $CELL ok"; bash "$H/release_main.sh"; exit 0
fi
echo "$(date -Is) main prep $CELL FAILED rc=$rc (see $log)" >&2; exit 1
