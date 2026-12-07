#!/usr/bin/env bash
# dry_jvgap.sh: dry run of the TIMED script of the jvgap study (README "ArcadeDB vs raw jvector after #11006 and #11103") at small N on a plumbing path: prep of sift128-10000 (200 queries; arms ad-NONE ad-BINARY jv-FP32 jv-BQ, L1BINRR=1;
# the jv arms are prepared fresh in the private tree, not linked) then run_ab_jvgap.sh time with NIGHT_DRY=1 (no gates, no claims), a private lock, cores 14,15 (never 6,7), 1 round, short JMH, FORCE_UNMATCHED=1 (BQ and BINARY never reach
# 0.95 on SIFT, so without it the pair jv-BQ vs ad-BINARY would not be exercised). It exercises what the real cells use: the A/A arm ad-NONE-AA, the jar identity check against MANIFEST-jvgap, the object-header check.
# Checks that every arm incl. the A/A arm is timed, the pair figures exist (incl. the A/A pair), arms.txt carries the identity and header lines, ALLDONE; writes jvgap-dry-<sha10>.OK and calls release_jvgap.sh. No number of it is kept or cited.
# Needs the classes of the MEASURE build line (L1MAIN=614090f38f bash build-main-layer.sh). Through quiet_build: NEED_GB=4 JOB_MEM_GB=5 HEAVY_CPUS=14,15. REMOVE WHEN: the jvgap timed lines are DONE in ../../../DECISIONS.md.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1MAIN=614090f38f L1BINRR=1; D=${DRY_DIR:-$HOME/build-scratch/jvgap-dry-$L1MAIN}; [ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D" || exit 1; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g
. "$H/env.sh"
[ -e "$CLS/vq/Layer1Main.class" ] || { echo "dry: no classes in $CLS (run the MEASURE build line first)" >&2; exit 1; }
ARMS="ad-NONE ad-BINARY jv-FP32 jv-BQ" bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1 || { echo "dry: prep failed (see $D/prep.out)" >&2; exit 1; }
! grep -q '^FAILED' "$D/prep.out" || { echo "dry: an arm failed in prep (see $D/prep.out)" >&2; exit 1; }
grep -q '"binary_rerank_passed":true' "$OUT/$CELL/ad-BINARY.query.log" || { echo "dry: the ad-BINARY rerank grid did not reach the engine (no binary_rerank_passed)" >&2; exit 1; }
ARMS="jv-FP32 ad-NONE jv-BQ ad-BINARY ad-NONE-AA" FORCE_UNMATCHED=1 NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 METRICS="lat qps1 qpsN" JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" \
  bash "$H/run_ab_jvgap.sh" time "$CELL" > "$D/time.out" 2>&1; rc=$?
A=$OUT/$CELL/ab; ok=1
for arm in ad-NONE ad-BINARY jv-FP32 jv-BQ ad-NONE-AA; do ls "$A/$arm".lat.*.json "$A/$arm".qps1.*.json "$A/$arm".qpsN.*.json > /dev/null 2>&1 || { ok=0; echo "dry: arm $arm not timed" >&2; }; done
for fig in lat50-jv-BQ-vs-ad-BINARY lat50-jv-FP32-vs-ad-NONE lat50-ad-NONE-vs-ad-NONE-AA qpsN-jv-FP32-vs-ad-NONE qps1-ad-NONE-vs-ad-NONE-AA; do [ -s "$A/fig-$fig.jsonl" ] || { ok=0; echo "dry: figure $fig missing" >&2; }; done
grep -q '^identity: jars sha256 verified against MANIFEST-jvgap-' "$A/arms.txt" || { ok=0; echo "dry: no identity line in arms.txt" >&2; }
grep -Eq '^jvm default object headers: .*UseCompactObjectHeaders[[:space:]]+=[[:space:]]+false' "$A/arms.txt" || { ok=0; echo "dry: no default-object-headers line in arms.txt" >&2; }
grep -q 'calib ad-NONE-AA .*A/A' "$A/arms.txt" || { ok=0; echo "dry: A/A calib line missing in arms.txt" >&2; }
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && tail -1 "$D/time.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ]; then
  date -Is > "$H/jvgap-dry-$L1MAIN.OK"; echo "$(date -Is) jvgap dry run ok ($D/time.out)"; bash "$H/release_jvgap.sh"; exit 0
fi
echo "dry run FAILED rc=$rc (see $D/time.out)" >&2; tail -5 "$D/time.out" >&2; exit 1
