#!/usr/bin/env bash
# dry_pr10975.sh: dry run of the TIMED script of the PR #10975 cell (README "BINARY search, PR 10975") at small N on a plumbing path: prep of sift128-10000 (200 queries, arms ad-NONE ad-BINARY jv-FP32 jv-BQ, L1BINRR=1) into a private tree, then
# run_ab_java.sh time with NIGHT_DRY=1 (no gates, no claims), a private lock, cores 14,15 (never 6,7), 1 round, short JMH, FORCE_UNMATCHED=1. Needs L1MAIN=<merge sha10> (called by pr10975_cell.sh; no default: it must name the build it checks).
# Checks every arm is timed, the pair figures incl. jv-BQ vs ad-BINARY exist, ALLDONE, and that the ad-BINARY rerank grid reached the engine; writes pr10975-dry-<sha10>.OK and calls release_pr10975.sh. No number of it is kept or cited.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1MAIN=${L1MAIN:?L1MAIN=<merge sha10>} L1BINRR=1; D=${DRY_DIR:-$HOME/build-scratch/pr10975-dry-$L1MAIN}; [ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D" || exit 1; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g ARMS="ad-NONE ad-BINARY jv-FP32 jv-BQ"
. "$H/env.sh"
bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1 || { echo "dry: prep failed (see $D/prep.out)" >&2; exit 1; }
! grep -q '^FAILED' "$D/prep.out" || { echo "dry: an arm failed in prep (see $D/prep.out)" >&2; exit 1; }
grep -q '"binary_rerank_passed":true' "$OUT/$CELL/ad-BINARY.query.log" || { echo "dry: the ad-BINARY rerank grid did not reach the engine (no binary_rerank_passed)" >&2; exit 1; }
FORCE_UNMATCHED=1 NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 METRICS="lat qps1 qpsN" JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" \
  bash "$H/run_ab_java.sh" time "$CELL" > "$D/time.out" 2>&1; rc=$?
A=$OUT/$CELL/ab; ok=1
for arm in $ARMS; do ls "$A/$arm".lat.*.json "$A/$arm".qps1.*.json "$A/$arm".qpsN.*.json > /dev/null 2>&1 || { ok=0; echo "dry: arm $arm not timed" >&2; }; done
for fig in lat50-jv-BQ-vs-ad-BINARY lat50-jv-FP32-vs-jv-BQ lat50-ad-NONE-vs-ad-BINARY lat50-jv-FP32-vs-ad-NONE qpsN-jv-BQ-vs-ad-BINARY; do [ -s "$A/fig-$fig.jsonl" ] || { ok=0; echo "dry: figure $fig missing" >&2; }; done
if [ $rc -eq 0 ] && [ $ok -eq 1 ] && tail -1 "$D/time.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ]; then
  date -Is > "$H/pr10975-dry-$L1MAIN.OK"; echo "$(date -Is) pr10975 dry run ok ($D/time.out)"; bash "$H/release_pr10975.sh"; exit 0
fi
echo "dry run FAILED rc=$rc (see $D/time.out)" >&2; tail -5 "$D/time.out" >&2; exit 1
