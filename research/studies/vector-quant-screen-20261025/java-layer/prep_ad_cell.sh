#!/usr/bin/env bash
# prep_ad_cell.sh CELL: UNTIMED prep of the reopen study on the AD variant for one cell (README "Re-pin 2026-10-29"), through quiet_build as a MEASURE-QUEUE line (MEASURE 0; do not call quiet_build in here):
#   (1) layer-1 prep of the four ArcadeDB arms (ad-NONE ad-INT8 ad-BINARY ad-PQ<dim/8>) AND jv-FP32 jv-PQ<dim/8> (their graph files must be built by jvector 4.0.2, the jar both families run on) on the jars of upstream main L1AD (default a3a5d12457) into layer1-out-ext-ad<sha10>/<cell>/ and layer1-work-ext-ad<sha10>/<cell>/: fresh databases
#       (the float storage format changed in #10904) and the matched-recall (ef, rerank) of each arm ON THAT ENGINE (build and query seconds are information only);
#   (2) run_ab_ext.sh prep with STUDY=reopen: one fresh-JVM reopen + 3 queries of each of the 8 arms (lu arms through the read-only links of the existing prep: lucene-core is unchanged).
# On success writes ad-prep-<sha10>-CELL.OK and calls release_ad.sh. Exit 1 = failed (the timed line stays behind its skip marker). Resumable (a done step is skipped).
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1AD=${L1AD:-a3a5d12457}; CELL=${1:?cell}; export STUDY=reopen; . "$H/env-ext.sh"
case $CELL in *1536*) HEAP=${HEAP:-5g};; *) HEAP=${HEAP:-4g};; esac; export HEAP
DIM=$(sed -E 's/.*"dim": *([0-9]+).*/\1/' "$DATA/$CELL/meta.json"); log=$H/prep-ad-$L1AD-$CELL.out; P=$OUT/$CELL; ok=1
ADARMS="ad-NONE ad-INT8 ad-BINARY ad-PQ$((DIM / 8)) jv-FP32 jv-PQ$((DIM / 8))"
ARMS="$ADARMS" STUDY= bash "$H/run_ab_java.sh" prep "$CELL" > "$log" 2>&1; rc1=$?
for arm in $ADARMS; do [ -e "$P/$arm.done" ] && grep -q '"phase":"calib"' "$P/$arm.query.log" && ! grep -q '^SKIP' "$P/$arm.query.log" || { ok=0; echo "arm $arm not ok" >&2; }; done
bash "$H/run_ab_ext.sh" prep "$CELL" >> "$log" 2>&1; rc2=$?; n=0
for arm in $(l1_java vq.ExtMain list --dim "$DIM" | awk '$1 == "reopen" {print $2}'); do n=$((n + 1)); [ -e "$P/reopen-$arm.done" ] && grep -q '"phase":"reopen"' "$P/reopen-$arm.log" || { ok=0; echo "reopen $arm not ok" >&2; }; done
if [ $rc1 -eq 0 ] && [ $rc2 -eq 0 ] && [ $ok -eq 1 ] && [ $n -eq 8 ] && grep -q "^ALLDONE prep $CELL" "$log" && grep -q "^ALLDONE prep reopen $CELL" "$log" && ! grep -q '^FAILED' "$log"; then
  date -Is > "$H/ad-prep-$L1AD-$CELL.OK"; echo "$(date -Is) ad prep $CELL ok"; bash "$H/release_ad.sh"; exit 0
fi
echo "$(date -Is) ad prep $CELL FAILED rc=$rc1/$rc2 (see $log)" >&2; exit 1
