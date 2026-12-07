#!/usr/bin/env bash
# dry_ext.sh: dry run of the reopen / update / filter studies at small N on a plumbing path: layer-1 prep of sift128-10000 (200 queries; ad-NONE, ad-INT8, ad-PQ16, jv-FP32, jv-PQ16, lu-FP32, lu-BBQ1) into a PRIVATE tree, then run_ab_ext.sh prep for
# the three studies (update with 2 churn rounds), then run_ab_ext.sh time for STUDY=reopen with NIGHT_DRY=1 (no gates, no claims), a private lock, cores 14,15 (never 6,7), NROUNDS 1, plus DROPCACHE=1 once. Checks that every arm runs and the figures are
# written; writes ext-dry-reopen.OK (the timed reopen script) and calls release_ext.sh. No number of it is kept or cited.
# Run through quiet_build: NEED_GB=8 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/dry_ext.sh   REMOVE WHEN: the reopen queue lines are DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); D=${DRY_DIR:-$HOME/build-scratch/ext-dry}; [ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D" || exit 1; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g
. "$H/env-ext.sh"
SUB="ad-NONE ad-INT8 ad-PQ16 jv-FP32 jv-PQ16 lu-FP32 lu-BBQ1"
ARMS="$SUB" STUDY=lucene bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep-l1.out" 2>&1 || { echo "dry: layer-1 prep failed (see $D/prep-l1.out)" >&2; exit 1; }
! grep -q '^FAILED' "$D/prep-l1.out" || { echo "dry: an arm failed in layer-1 prep (see $D/prep-l1.out)" >&2; exit 1; }
fail=0
for st in reopen update filter; do
  env STUDY=$st ROUNDS=2 FRAC=0.05 bash "$H/run_ab_ext.sh" prep "$CELL" > "$D/prep-$st.out" 2>&1; rc=$?
  if [ $rc -eq 0 ] && ! grep -q '^FAILED' "$D/prep-$st.out" && grep -q "^ALLDONE prep $st" "$D/prep-$st.out"; then echo "$(date -Is) ext prep $st ok ($D/prep-$st.out)"; else echo "ext prep $st FAILED rc=$rc (see $D/prep-$st.out)" >&2; fail=1; fi
done
common() { env NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 "$@"; }
A=$OUT/$CELL/ab-reopen
common STUDY=reopen bash "$H/run_ab_ext.sh" time "$CELL" > "$D/time-reopen.out" 2>&1; rc=$?
if [ $rc -eq 0 ] && tail -1 "$D/time-reopen.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ] && ls "$A"/lu-BBQ1.reopen.1.json "$A"/jv-PQ16.reopen.0.json "$A"/ad-INT8.reopen.1.log > /dev/null 2>&1 \
   && ls "$A"/fig-cold-jv-PQ16-vs-lu-BBQ1.jsonl "$A"/fig-first-ad-NONE-vs-ad-PQ16.jsonl "$A"/fig-open-lu-FP32-vs-lu-BBQ1.jsonl > /dev/null 2>&1; then
  date -Is > "$H/ext-dry-reopen.OK"; echo "$(date -Is) reopen dry run ok ($D/time-reopen.out)"
else echo "reopen dry run FAILED rc=$rc (see $D/time-reopen.out)" >&2; tail -5 "$D/time-reopen.out" >&2; fail=1; fi
common STUDY=reopen DROPCACHE=1 bash "$H/run_ab_ext.sh" time "$CELL" > "$D/time-reopen-cold.out" 2>&1; rc=$?
if [ $rc -eq 0 ] && tail -1 "$D/time-reopen-cold.out" | grep -q '^ALLDONE' && [ -s "$OUT/$CELL/ab-reopen-cold/ab.txt" ]; then echo "$(date -Is) reopen cold-cache dry run ok"; else echo "reopen cold-cache dry run FAILED rc=$rc (see $D/time-reopen-cold.out)" >&2; fail=1; fi
bash "$H/release_ext.sh"; exit $fail
