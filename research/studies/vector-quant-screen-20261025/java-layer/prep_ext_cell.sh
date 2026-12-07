#!/usr/bin/env bash
# prep_ext_cell.sh CELL: UNTIMED prep of the TIMED reopen study of one cell (README "Reopen, update and filter studies"): run_ab_ext.sh prep with STUDY=reopen: every arm of the study is reopened once in a fresh JVM at its calibrated (ef, rerank)
# (needs the layer-1 prep of the default and Lucene trees: the prepared files are symlinked in read-only). Output: layer1-out-ext/<cell>/reopen-<arm>.log.
# Run through quiet_build (never directly): NEED_GB=8 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/prep_ext_cell.sh CELL
# On success writes ext-prep-reopen-CELL.OK and calls release_ext.sh. Exit 1 = failed (the timed line stays behind its skip marker).
set -u; H=$(cd "$(dirname "$0")" && pwd); export STUDY=reopen; CELL=${1:?cell}; . "$H/env-ext.sh"
case $CELL in *1536*) HEAP=${HEAP:-5g};; *) HEAP=${HEAP:-4g};; esac; export HEAP
log=$H/prep-ext-reopen-$CELL.out
bash "$H/run_ab_ext.sh" prep "$CELL" > "$log" 2>&1; rc=$?; P=$OUT/$CELL; ok=1; n=0
for arm in $(l1_java vq.ExtMain list --dim "$(sed -E 's/.*"dim": *([0-9]+).*/\1/' "$DATA/$CELL/meta.json")" | awk '$1 == "reopen" {print $2}'); do n=$((n + 1)); [ -e "$P/reopen-$arm.done" ] && grep -q '"phase":"reopen"' "$P/reopen-$arm.log" || ok=0; done
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && [ $n -eq 8 ] && grep -q "^ALLDONE prep reopen $CELL" "$log" && ! grep -q '^FAILED' "$log"; then
  date -Is > "$H/ext-prep-reopen-$CELL.OK"; echo "$(date -Is) ext reopen prep $CELL ok"; bash "$H/release_ext.sh"; exit 0
fi
echo "$(date -Is) ext reopen prep $CELL FAILED rc=$rc (see $log)" >&2; exit 1
