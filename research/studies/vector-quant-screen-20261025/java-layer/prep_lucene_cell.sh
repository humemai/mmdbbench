#!/usr/bin/env bash
# prep_lucene_cell.sh CELL: UNTIMED prep of the Lucene arms of one cell (README "Lucene arms and build time study"): run_ab_java.sh prep in the lucene variant (L1LUCENE=1, STUDY=lucene): lu-FP32, lu-BBQ1, lu-BBQ2, lu-SQ8 build and
# query (recall@10 / @1 over the E x R grid, memory, disk, the matched-recall (E, R)); the jvector arms of the study are already prepared by the existing prep (a done step is skipped). Output: the default layer1-out/<cell>/.
# Run through quiet_build (never directly): NEED_GB=8 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/prep_lucene_cell.sh CELL
# On success writes lu-prep-CELL.OK and calls release_lucene.sh. Exit 1 = failed (the timed lines stay behind their skip markers).
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1LUCENE=1 STUDY=lucene; CELL=${1:?cell}; . "$H/env.sh"
case $CELL in sift128-*) HEAP=${HEAP:-2g};; *1536*) HEAP=${HEAP:-5g};; *) HEAP=${HEAP:-4g};; esac; export HEAP
log=$H/prep-lucene-$CELL.out
bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc=$?
P=$OUT/$CELL; ok=1
for arm in lu-FP32 lu-BBQ1 lu-BBQ2 lu-SQ8; do [ -e "$P/$arm.done" ] && grep -q '"phase":"calib"' "$P/$arm.query.log" && ! grep -q '^SKIP' "$P/$arm.query.log" || ok=0; done
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && grep -q "^ALLDONE prep $CELL" "$log" && ! grep -q '^FAILED' "$log"; then
  date -Is > "$H/lu-prep-$CELL.OK"; echo "$(date -Is) lucene prep $CELL ok"; bash "$H/release_lucene.sh"; exit 0
fi
echo "$(date -Is) lucene prep $CELL FAILED rc=$rc (see $log)" >&2; exit 1
