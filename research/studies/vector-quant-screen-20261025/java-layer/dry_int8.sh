#!/usr/bin/env bash
# dry_int8.sh: dry run of the TIMED script for the INT8 variant at small N on a plumbing path: prep of sift128-10000 (200 queries) into a private tree, then run_ab_java.sh time with NIGHT_DRY=1 (no gates, no claims), a private lock,
# cores 14,15 (never 6,7), 1 round, short JMH. Checks that both arms are timed, ab.txt is written and ALLDONE is printed; writes int8-dry.OK and calls release_int8.sh. No number of it is kept or cited.
# Run by tools/measure_queue.sh (MEASURE-QUEUE.txt, HEAVY_CPUS=14,15), which wraps it in quiet_build. REMOVE WHEN: the INT8 timed lines are DONE.
set -u; H=$(cd "$(dirname "$0")" && pwd); export L1JVECTOR=int8; D=${DRY_DIR:-$HOME/build-scratch/int8-dry}; rm -rf "$D"; mkdir -p "$D"; CELL=sift128-10000
export L1OUT=$D/out L1WORK=$D/work NQ=200 HEAP=2g
. "$H/env.sh"
bash "$H/run_ab_java.sh" prep "$CELL" > "$D/prep.out" 2>&1 || { echo "dry: prep failed (see $D/prep.out)" >&2; exit 1; }
NIGHT_DRY=1 NIGHT_LOCK=$D/lock NIGHT_DEADLINE=$(( $(date +%s) + 7200 )) CPUS=14,15 NROUNDS=1 MAXR=1 METRICS="lat qps1 qpsN" JMH_EXTRA="-f 1 -wi 1 -w 1s -i 2 -r 1s" \
  bash "$H/run_ab_java.sh" time "$CELL" > "$D/time.out" 2>&1; rc=$?
A=$OUT/$CELL/ab
if [ $rc -eq 0 ] && tail -1 "$D/time.out" | grep -q '^ALLDONE' && [ -s "$A/ab.txt" ] && grep -q 'calib jv-INT8' "$A/arms.txt" && grep -q 'calib jv-FP32' "$A/arms.txt" && ls "$A"/jv-INT8.lat.*.json > /dev/null 2>&1 && ls "$A"/jv-FP32.qpsN.*.json > /dev/null 2>&1; then
  date -Is > "$H/int8-dry.OK"; echo "$(date -Is) dry run ok ($D/time.out)"; bash "$H/release_int8.sh"; exit 0
fi
echo "dry run FAILED rc=$rc (see $D/time.out)" >&2; tail -5 "$D/time.out" >&2; exit 1
