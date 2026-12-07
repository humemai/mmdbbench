#!/usr/bin/env bash
# dry_main.sh: dry run of the TIMED script for the main variant at small N on a plumbing path (README "Main variant"): prep of sift128-10000 (200 queries, every arm of the variant) into a private tree, then run_ab_java.sh time with
# NIGHT_DRY=1 (no gates, no claims), a private lock, cores 14,15 (never 6,7), 1 round, short JMH, FORCE_UNMATCHED=1 (on sift128 jv-BQ and ad-BINARY never reach 0.95, so without it the pair jv-BQ vs ad-BINARY would not be exercised).
# Checks that every arm is timed, ab.txt is written, the pair figure jv-BQ-vs-ad-BINARY exists and ALLDONE is printed; writes main-dry-<sha10>.OK and calls release_main.sh. No number of it is kept or cited.
# Run through quiet_build: NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/dry_main.sh   REMOVE WHEN: the main timed lines are DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1MAIN=${L1MAIN:-f8ae3a8e7f}; D=${DRY_DIR:-$HOME/build-scratch/main-dry}; [ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D" || exit 1; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g
. "$H/env.sh"
bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1 || { echo "dry: prep failed (see $D/prep.out)" >&2; exit 1; }
! grep -q '^FAILED' "$D/prep.out" || { echo "dry: an arm failed in prep (see $D/prep.out)" >&2; exit 1; }
FORCE_UNMATCHED=1 NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 METRICS="lat qps1 qpsN" JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" \
  bash "$H/run_ab_java.sh" time "$CELL" > "$D/time.out" 2>&1; rc=$?
A=$OUT/$CELL/ab; ok=1
for arm in ad-NONE ad-INT8 ad-BINARY ad-PQ16 jv-FP32 jv-BQ jv-PQ16; do ls "$A/$arm".lat.*.json "$A/$arm".qps1.*.json "$A/$arm".qpsN.*.json > /dev/null 2>&1 || { ok=0; echo "dry: arm $arm not timed" >&2; }; done
for fig in lat50-jv-BQ-vs-ad-BINARY lat50-jv-FP32-vs-jv-BQ lat50-ad-NONE-vs-ad-BINARY lat50-jv-FP32-vs-ad-NONE lat50-jv-PQ16-vs-ad-PQ16 qpsN-jv-BQ-vs-ad-BINARY; do [ -s "$A/fig-$fig.jsonl" ] || { ok=0; echo "dry: figure $fig missing" >&2; }; done
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && tail -1 "$D/time.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ]; then
  date -Is > "$H/main-dry-$L1MAIN.OK"; echo "$(date -Is) main dry run ok ($D/time.out)"; bash "$H/release_main.sh"; exit 0
fi
echo "dry run FAILED rc=$rc (see $D/time.out)" >&2; tail -5 "$D/time.out" >&2; exit 1
