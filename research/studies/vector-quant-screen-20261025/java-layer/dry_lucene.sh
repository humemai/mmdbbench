#!/usr/bin/env bash
# dry_lucene.sh: dry run of the TIMED scripts of the Lucene study and the build time study at small N on a plumbing path: prep of sift128-10000 (200 queries) into a private tree (a subset of the arms: jv-FP32, jv-PQ16, jv-PQ32,
# ad-NONE, ad-PQ16 and the four lu arms), then run_ab_java.sh time with NIGHT_DRY=1 (no gates, no claims), a private lock, cores 14,15 (never 6,7), NROUNDS 1, short JMH: (a) STUDY=lucene lat qps1 qpsN, (b) STUDY=build build ingest.
# Checks that every arm is timed, ab.txt is written and ALLDONE is printed; writes lu-dry.OK (a) and lu-build-dry.OK (b), calls release_lucene.sh. No number of it is kept or cited.
# Run through quiet_build: NEED_GB=8 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../../tools/quiet_build.sh bash $PWD/dry_lucene.sh   REMOVE WHEN: the lucene and build timed lines are DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1LUCENE=1; D=${DRY_DIR:-$HOME/build-scratch/lu-dry}; [ -n "$D" ] && rm -rf "${D:?}" && mkdir -p "$D" || exit 1; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g
. "$H/env.sh"
SUB="jv-FP32 jv-PQ16 jv-PQ32 ad-NONE ad-PQ16 lu-FP32 lu-BBQ1 lu-BBQ2 lu-SQ8"
ARMS="$SUB" bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1 || { echo "dry: prep failed (see $D/prep.out)" >&2; exit 1; }
! grep -q '^FAILED' "$D/prep.out" || { echo "dry: an arm failed in prep (see $D/prep.out)" >&2; exit 1; }
common() { env NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" "$@"; }
fail=0
common STUDY=lucene METRICS="lat qps1 qpsN" bash "$H/run_ab_java.sh" time "$CELL" > "$D/time-lucene.out" 2>&1; rc=$?
A=$OUT/$CELL/ab-lucene
if [ $rc -eq 0 ] && tail -1 "$D/time-lucene.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ] && ls "$A"/lu-BBQ1.lat.*.json "$A"/lu-BBQ2.qpsN.*.json "$A"/lu-FP32.qps1.*.json "$A"/lu-SQ8.lat.*.json "$A"/jv-PQ16.lat.*.json > /dev/null 2>&1 \
   && ls "$A"/fig-lat50-jv-PQ16-vs-lu-BBQ1.jsonl "$A"/fig-lat50-jv-PQ32-vs-lu-BBQ2.jsonl "$A"/fig-lat50-jv-FP32-vs-lu-FP32.jsonl "$A"/fig-rss-lu-FP32-vs-lu-BBQ1.jsonl > /dev/null 2>&1; then
  date -Is > "$H/lu-dry.OK"; echo "$(date -Is) lucene dry run ok ($D/time-lucene.out)"
else echo "lucene dry run FAILED rc=$rc (see $D/time-lucene.out)" >&2; tail -5 "$D/time-lucene.out" >&2; fail=1; fi
common STUDY=build ARMS="jv-FP32 jv-PQ16 jv-PQ32 ad-NONE ad-PQ16 lu-FP32 lu-BBQ1 lu-BBQ2 lu-SQ8" bash "$H/run_ab_java.sh" time "$CELL" > "$D/time-build.out" 2>&1; rc=$?
B=$OUT/$CELL/ab-build
if [ $rc -eq 0 ] && tail -1 "$D/time-build.out" | grep -q '^ALLDONE' && [ -s "$B/ab.txt" ] && ls "$B"/lu-BBQ1.build.*.json "$B"/ad-NONE.ingest.*.json "$B"/jv-PQ16.build.*.json > /dev/null 2>&1 \
   && ls "$B"/fig-build-jv-PQ16-vs-lu-BBQ1.jsonl "$B"/fig-buildtotal-jv-FP32-vs-ad-NONE.jsonl "$B"/fig-buildpeakrss-jv-PQ32-vs-lu-BBQ2.jsonl "$B"/fig-buildcpu-lu-FP32-vs-lu-BBQ1.jsonl > /dev/null 2>&1; then
  date -Is > "$H/lu-build-dry.OK"; echo "$(date -Is) build dry run ok ($D/time-build.out)"
else echo "build dry run FAILED rc=$rc (see $D/time-build.out)" >&2; tail -5 "$D/time-build.out" >&2; fail=1; fi
bash "$H/release_lucene.sh"; exit $fail
