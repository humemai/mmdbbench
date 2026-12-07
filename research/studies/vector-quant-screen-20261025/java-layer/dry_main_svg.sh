#!/usr/bin/env bash
# dry_main_svg.sh: dry run of the TIMED script of the storeVectorsInGraph arm (README "storeVectorsInGraph arm") at small N on a plumbing path: prep of sift128-10000 (200 queries; arms jv-FP32 ad-NONE ad-NONE-SVG) into a private tree, then run_ab_java.sh time with
# NIGHT_DRY=1 (no gates, no claims), a private lock, cores 14,15 (never 6,7), 1 round, short JMH, ABDIR ab-svg like the timed line. Checks that every arm is timed, ab.txt is written, the pair figures ad-NONE-vs-ad-NONE-SVG and jv-FP32-vs-ad-NONE-SVG exist
# (and jv-FP32-vs-ad-NONE, the control), the index of ad-NONE-SVG has storeVectorsInGraph true, and ALLDONE is printed; writes main-svg-dry-<sha10>.OK and calls release_main_svg.sh. No number of it is kept or cited.
# Run through quiet_build: NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/dry_main_svg.sh   REMOVE WHEN: the main-svg timed line is DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1MAIN=${L1MAIN:-f8ae3a8e7f} L1SVG=1; D=${DRY_DIR:-$HOME/build-scratch/main-svg-dry}; [ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D" || exit 1; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g ARMS="jv-FP32 ad-NONE ad-NONE-SVG"
. "$H/env.sh"
bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1 || { echo "dry: prep failed (see $D/prep.out)" >&2; exit 1; }
! grep -q '^FAILED' "$D/prep.out" || { echo "dry: an arm failed in prep (see $D/prep.out)" >&2; exit 1; }
FORCE_UNMATCHED=1 NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 ABDIR=ab-svg METRICS="lat qps1 qpsN" JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" \
  bash "$H/run_ab_java.sh" time "$CELL" > "$D/time.out" 2>&1; rc=$?
A=$OUT/$CELL/ab-svg; ok=1
for arm in $ARMS; do ls "$A/$arm".lat.*.json "$A/$arm".qps1.*.json "$A/$arm".qpsN.*.json > /dev/null 2>&1 || { ok=0; echo "dry: arm $arm not timed" >&2; }; done
for fig in lat50-ad-NONE-vs-ad-NONE-SVG lat50-jv-FP32-vs-ad-NONE-SVG lat50-jv-FP32-vs-ad-NONE qpsN-ad-NONE-vs-ad-NONE-SVG; do [ -s "$A/fig-$fig.jsonl" ] || { ok=0; echo "dry: figure $fig missing" >&2; }; done
grep -q 'storeVectorsInGraph\\":true' "$OUT/$CELL/ad-NONE-SVG.query.log" || { ok=0; echo "dry: ad-NONE-SVG index has no storeVectorsInGraph true" >&2; }
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && tail -1 "$D/time.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ]; then
  date -Is > "$H/main-svg-dry-$L1MAIN.OK"; echo "$(date -Is) main-svg dry run ok ($D/time.out)"; bash "$H/release_main_svg.sh"; exit 0
fi
echo "dry run FAILED rc=$rc (see $D/time.out)" >&2; tail -5 "$D/time.out" >&2; exit 1
